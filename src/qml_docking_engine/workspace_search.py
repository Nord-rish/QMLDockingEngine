"""Bounded literal-text search over files in an opened workspace."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QAbstractListModel, QModelIndex, Property, Qt, QUrl, Signal, Slot


class WorkspaceSearchModel(QAbstractListModel):
    """Search text files without following symlinks or scanning huge/binary files."""

    MAX_FILE_BYTES = 2 * 1024 * 1024
    MAX_SCANNED_BYTES = 64 * 1024 * 1024
    MAX_SCANNED_FILES = 10000
    MAX_RESULTS = 1000
    SKIPPED_DIRECTORIES = {
        ".git", ".hg", ".svn", ".venv", "venv", "node_modules",
        "__pycache__", ".mypy_cache", ".pytest_cache",
    }

    FileNameRole = int(Qt.ItemDataRole.UserRole) + 1
    RelativePathRole = FileNameRole + 1
    LineNumberRole = RelativePathRole + 1
    LineTextRole = LineNumberRole + 1
    FileUrlRole = LineTextRole + 1

    rootPathChanged = Signal()
    statusChanged = Signal()

    def __init__(self, workspace_path: Optional[str] = None, parent=None) -> None:
        super().__init__(parent)
        self._root: Optional[Path] = None
        self._root_path = ""
        self._error_message = ""
        self._status = "Enter a search term."
        self._query = ""
        self._results: List[Dict[str, object]] = []
        self.setWorkspace(workspace_path or "")

    def roleNames(self) -> Dict[int, bytes]:
        return {
            self.FileNameRole: b"fileName",
            self.RelativePathRole: b"relativePath",
            self.LineNumberRole: b"lineNumber",
            self.LineTextRole: b"lineText",
            self.FileUrlRole: b"fileUrl",
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._results)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0 or not 0 <= index.row() < len(self._results):
            return None
        result = self._results[index.row()]
        values = {
            self.FileNameRole: result["file_name"],
            self.RelativePathRole: result["relative_path"],
            self.LineNumberRole: result["line_number"],
            self.LineTextRole: result["line_text"],
            self.FileUrlRole: result["file_url"],
            Qt.ItemDataRole.DisplayRole: "{}:{}  {}".format(
                result["relative_path"], result["line_number"], result["line_text"]
            ),
        }
        return values.get(role)

    @Property(str, notify=rootPathChanged)
    def rootPath(self) -> str:
        return self._root_path

    @Property(str, notify=rootPathChanged)
    def errorMessage(self) -> str:
        return self._error_message

    @Property(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @Property(int, notify=statusChanged)
    def resultCount(self) -> int:
        return len(self._results)

    @Slot(str)
    def setWorkspace(self, workspace_path: str) -> None:
        requested = str(workspace_path).strip()
        root = None
        error = ""
        if requested:
            try:
                candidate = Path(requested).expanduser().resolve(strict=True)
                if candidate.is_dir():
                    root = candidate
                else:
                    error = "The workspace path is not a directory."
            except (OSError, RuntimeError):
                error = "The workspace directory is unavailable."

        self.beginResetModel()
        self._root = root
        self._root_path = str(root) if root is not None else ""
        self._error_message = error
        self._query = ""
        self._results = []
        self.endResetModel()
        self._set_status(error or "Enter a search term.")
        self.rootPathChanged.emit()

    @Slot(str, result=int)
    def search(self, query: str) -> int:
        self._query = str(query).strip()
        results: List[Dict[str, object]] = []
        truncated = False
        if not self._query:
            status = self._error_message or "Enter a search term."
        elif self._root is None:
            status = self._error_message or "Open a workspace to search files."
        else:
            needle = self._query.casefold()
            scanned_files = 0
            scanned_bytes = 0
            for directory, directory_names, file_names in os.walk(self._root, followlinks=False):
                base = Path(directory)
                directory_names[:] = sorted(
                    name for name in directory_names
                    if name.casefold() not in self.SKIPPED_DIRECTORIES
                    and not (base / name).is_symlink()
                )
                for file_name in sorted(file_names, key=str.casefold):
                    path = base / file_name
                    if path.is_symlink():
                        continue
                    try:
                        resolved = path.resolve(strict=True)
                        resolved.relative_to(self._root)
                        if not resolved.is_file():
                            continue
                        file_size = resolved.stat().st_size
                        if file_size > self.MAX_FILE_BYTES:
                            continue
                        if (scanned_files >= self.MAX_SCANNED_FILES or
                                scanned_bytes + file_size > self.MAX_SCANNED_BYTES):
                            truncated = True
                            break
                        scanned_files += 1
                        scanned_bytes += file_size
                        with resolved.open("rb") as stream:
                            sample = stream.read(8192)
                            if b"\0" in sample:
                                continue
                            stream.seek(0)
                            for line_number, raw_line in enumerate(stream, start=1):
                                if b"\0" in raw_line:
                                    break
                                line_text = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                                if needle not in line_text.casefold():
                                    continue
                                results.append({
                                    "file_name": file_name,
                                    "relative_path": resolved.relative_to(self._root).as_posix(),
                                    "line_number": line_number,
                                    "line_text": line_text[:500],
                                    "file_url": QUrl.fromLocalFile(str(resolved)).toString(),
                                })
                                if len(results) > self.MAX_RESULTS:
                                    results.pop()
                                    truncated = True
                                    break
                    except (OSError, RuntimeError, ValueError):
                        continue
                    if truncated:
                        break
                if truncated:
                    break
            status = "{} matches{}".format(
                len(results), " (limit reached)" if truncated else ""
            )

        self.beginResetModel()
        self._results = results
        self.endResetModel()
        self._set_status(status)
        return len(results)

    def _set_status(self, status: str) -> None:
        if self._status == status:
            self.statusChanged.emit()
            return
        self._status = status
        self.statusChanged.emit()
