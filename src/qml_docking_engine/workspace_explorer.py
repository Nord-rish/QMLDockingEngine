"""Read-only, workspace-scoped file tree model for the Explorer view."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Set

from PySide6.QtCore import QAbstractListModel, QModelIndex, Property, Qt, QUrl, Signal, Slot


class WorkspaceExplorerModel(QAbstractListModel):
    """A flattened tree containing only expanded descendants of the workspace."""

    NameRole = int(Qt.ItemDataRole.UserRole) + 1
    PathRole = NameRole + 1
    RelativePathRole = PathRole + 1
    DirectoryRole = RelativePathRole + 1
    DepthRole = DirectoryRole + 1
    ExpandedRole = DepthRole + 1
    FileUrlRole = ExpandedRole + 1

    rootPathChanged = Signal()

    def __init__(self, workspace_path: Optional[str] = None, parent=None) -> None:
        super().__init__(parent)
        self._root: Optional[Path] = None
        self._root_path = ""
        self._error_message = ""
        self._expanded: Set[str] = set()
        self._entries: List[Dict[str, object]] = []
        self.setWorkspace(workspace_path or "")

    def roleNames(self) -> Dict[int, bytes]:
        return {
            self.NameRole: b"entryName",
            self.PathRole: b"path",
            self.RelativePathRole: b"relativePath",
            self.DirectoryRole: b"isDirectory",
            self.DepthRole: b"depth",
            self.ExpandedRole: b"expanded",
            self.FileUrlRole: b"fileUrl",
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0 or not 0 <= index.row() < len(self._entries):
            return None
        entry = self._entries[index.row()]
        role_values = {
            self.NameRole: entry["name"],
            self.PathRole: entry["path"],
            self.RelativePathRole: entry["relative_path"],
            self.DirectoryRole: entry["is_directory"],
            self.DepthRole: entry["depth"],
            self.ExpandedRole: entry["expanded"],
            self.FileUrlRole: entry["file_url"],
            Qt.ItemDataRole.DisplayRole: entry["name"],
        }
        return role_values.get(role)

    @Property(str, notify=rootPathChanged)
    def rootPath(self) -> str:
        return self._root_path

    @Property(str, notify=rootPathChanged)
    def errorMessage(self) -> str:
        return self._error_message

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
        self._expanded.clear()
        self._entries = self._build_entries()
        self.endResetModel()
        self.rootPathChanged.emit()

    @Slot()
    def refresh(self) -> None:
        self.beginResetModel()
        self._entries = self._build_entries()
        self.endResetModel()

    @Slot(int, result=bool)
    def toggle(self, row: int) -> bool:
        if type(row) is not int or row < 0 or row >= len(self._entries):
            return False
        entry = self._entries[row]
        if not entry["is_directory"]:
            return False
        path = str(entry["path"])
        self.beginResetModel()
        if path in self._expanded:
            self._expanded.remove(path)
        else:
            self._expanded.add(path)
        self._entries = self._build_entries()
        self.endResetModel()
        return True

    def _build_entries(self) -> List[Dict[str, object]]:
        if self._root is None:
            return []

        entries: List[Dict[str, object]] = []

        def append_children(directory: Path, depth: int) -> None:
            try:
                children = list(directory.iterdir())
            except OSError:
                return
            safe_children = []
            for child in children:
                try:
                    if child.is_symlink():
                        continue
                    resolved = child.resolve(strict=True)
                    resolved.relative_to(self._root)
                    if not resolved.is_dir() and not resolved.is_file():
                        continue
                except (OSError, RuntimeError, ValueError):
                    continue
                safe_children.append((child, resolved))

            safe_children.sort(key=lambda pair: (not pair[1].is_dir(), pair[0].name.casefold()))
            for child, resolved in safe_children:
                is_directory = resolved.is_dir()
                key = str(resolved)
                is_expanded = is_directory and key in self._expanded
                relative_path = resolved.relative_to(self._root).as_posix()
                entries.append({
                    "name": child.name,
                    "path": str(resolved),
                    "relative_path": relative_path,
                    "is_directory": is_directory,
                    "depth": depth,
                    "expanded": is_expanded,
                    "file_url": QUrl.fromLocalFile(str(resolved)).toString(),
                })
                if is_expanded:
                    append_children(resolved, depth + 1)

        append_children(self._root, 0)
        return entries
