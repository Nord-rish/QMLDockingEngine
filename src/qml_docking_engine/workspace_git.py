"""Read-only Git working-tree status model for the Source Control view."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QAbstractListModel, QModelIndex, Property, Qt, QUrl, Signal, Slot


class WorkspaceGitStatusModel(QAbstractListModel):
    """Expose bounded porcelain status rows for a local workspace repository."""

    MAX_RESULTS = 1000
    COMMAND_TIMEOUT_SECONDS = 5

    RelativePathRole = int(Qt.ItemDataRole.UserRole) + 1
    StatusCodeRole = RelativePathRole + 1
    SummaryRole = StatusCodeRole + 1
    FileUrlRole = SummaryRole + 1
    CanOpenRole = FileUrlRole + 1

    rootPathChanged = Signal()
    statusChanged = Signal()

    def __init__(self, workspace_path: Optional[str] = None, parent=None) -> None:
        super().__init__(parent)
        self._workspace: Optional[Path] = None
        self._root_path = ""
        self._error_message = ""
        self._status = "No workspace selected."
        self._entries: List[Dict[str, object]] = []
        self.setWorkspace(workspace_path or "")

    def roleNames(self) -> Dict[int, bytes]:
        return {
            self.RelativePathRole: b"relativePath",
            self.StatusCodeRole: b"statusCode",
            self.SummaryRole: b"summary",
            self.FileUrlRole: b"fileUrl",
            self.CanOpenRole: b"canOpen",
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0 or not 0 <= index.row() < len(self._entries):
            return None
        entry = self._entries[index.row()]
        values = {
            self.RelativePathRole: entry["relative_path"],
            self.StatusCodeRole: entry["status_code"],
            self.SummaryRole: entry["summary"],
            self.FileUrlRole: entry["file_url"],
            self.CanOpenRole: entry["can_open"],
            Qt.ItemDataRole.DisplayRole: "{}  {}".format(
                entry["status_code"], entry["relative_path"]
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
        return len(self._entries)

    @Slot(str)
    def setWorkspace(self, workspace_path: str) -> None:
        requested = str(workspace_path).strip()
        workspace = None
        error = ""
        if requested:
            try:
                candidate = Path(requested).expanduser().resolve(strict=True)
                if candidate.is_dir():
                    workspace = candidate
                else:
                    error = "The workspace path is not a directory."
            except (OSError, RuntimeError):
                error = "The workspace directory is unavailable."

        self._workspace = workspace
        self._error_message = error
        self._refresh_status()

    @Slot()
    def refresh(self) -> None:
        self._refresh_status()

    def _refresh_status(self) -> None:
        entries: List[Dict[str, object]] = []
        error = self._error_message
        status = error or "No workspace selected."
        root = None

        if self._workspace is not None and not error:
            try:
                root_result = subprocess.run(
                    ["git", "-C", str(self._workspace), "rev-parse", "--show-toplevel"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=self.COMMAND_TIMEOUT_SECONDS,
                    check=False,
                )
                if root_result.returncode != 0:
                    error = "This workspace is not inside a Git repository."
                else:
                    root = Path(os.fsdecode(root_result.stdout.strip())).resolve(strict=True)
                    result = subprocess.run(
                        [
                            "git", "-C", str(root), "status", "--porcelain=v1", "-z",
                            "--untracked-files=all",
                        ],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=self.COMMAND_TIMEOUT_SECONDS,
                        check=False,
                    )
                    if result.returncode != 0:
                        error = "Git could not read the workspace status."
                        root = None
                    else:
                        entries = self._parse_status(result.stdout, root)
                        status = "{} changed file{}".format(
                            len(entries), "" if len(entries) == 1 else "s"
                        )
            except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError):
                error = "Git status is unavailable or timed out."
                root = None

        self.beginResetModel()
        self._root_path = str(root) if root is not None else ""
        self._error_message = error
        self._entries = entries
        self.endResetModel()
        if error:
            status = error
        elif self._workspace is None:
            status = "No workspace selected."
        elif not entries:
            status = "No changes"
        self._set_status(status)
        self.rootPathChanged.emit()

    @classmethod
    def _parse_status(cls, raw_status: bytes, root: Path) -> List[Dict[str, object]]:
        records = raw_status.split(b"\0")
        entries: List[Dict[str, object]] = []
        position = 0
        while position < len(records) and len(entries) < cls.MAX_RESULTS:
            record = records[position]
            position += 1
            if not record:
                continue
            if len(record) < 4:
                continue
            index_code = chr(record[0])
            worktree_code = chr(record[1])
            relative_path = os.fsdecode(record[3:])
            if "R" in (index_code, worktree_code) or "C" in (index_code, worktree_code):
                position += 1  # The following NUL record contains the source path.

            status_code = (index_code + worktree_code).strip()
            if status_code == "??":
                summary = "Untracked"
            elif "U" in status_code:
                summary = "Conflict"
            elif "D" in status_code:
                summary = "Deleted"
            elif "A" in status_code:
                summary = "Added"
            elif "R" in status_code:
                summary = "Renamed"
            elif "C" in status_code:
                summary = "Copied"
            else:
                summary = "Modified"

            file_url = ""
            can_open = False
            try:
                path = root.joinpath(*relative_path.replace("\\", "/").split("/"))
                if not path.is_symlink() and path.is_file():
                    resolved = path.resolve(strict=True)
                    resolved.relative_to(root)
                    file_url = QUrl.fromLocalFile(str(resolved)).toString()
                    can_open = True
            except (OSError, RuntimeError, ValueError):
                pass

            entries.append({
                "relative_path": relative_path.replace("\\", "/"),
                "status_code": status_code or "M",
                "summary": summary,
                "file_url": file_url,
                "can_open": can_open,
            })
        return entries

    def _set_status(self, status: str) -> None:
        self._status = status
        self.statusChanged.emit()
