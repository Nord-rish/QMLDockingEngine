"""Bounded, timestamped output log for workbench activity."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, Slot


class WorkbenchOutputModel(QAbstractListModel):
    """Keep a capped list of diagnostic messages for the read-only Output view."""

    MAX_ENTRIES = 500
    TimestampRole = int(Qt.ItemDataRole.UserRole) + 1
    MessageRole = TimestampRole + 1

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._entries: List[Dict[str, str]] = []

    def roleNames(self) -> Dict[int, bytes]:
        return {self.TimestampRole: b"timestamp", self.MessageRole: b"message"}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0 or not 0 <= index.row() < len(self._entries):
            return None
        entry = self._entries[index.row()]
        if role == self.TimestampRole:
            return entry["timestamp"]
        if role == self.MessageRole:
            return entry["message"]
        if role == Qt.ItemDataRole.DisplayRole:
            return "{}  {}".format(entry["timestamp"], entry["message"])
        return None

    @Slot(str)
    def appendMessage(self, message: str) -> None:
        message = str(message).strip()
        if not message:
            return
        if len(self._entries) >= self.MAX_ENTRIES:
            self.beginRemoveRows(QModelIndex(), 0, 0)
            self._entries.pop(0)
            self.endRemoveRows()
        row = len(self._entries)
        self.beginInsertRows(QModelIndex(), row, row)
        self._entries.append({
            "timestamp": datetime.now().astimezone().strftime("%H:%M:%S"),
            "message": message[:2000],
        })
        self.endInsertRows()

    @Slot()
    def clear(self) -> None:
        if not self._entries:
            return
        self.beginResetModel()
        self._entries.clear()
        self.endResetModel()

    @Slot(str)
    def recordFileOpened(self, file_path: str) -> None:
        self.appendMessage("Opened file: {}".format(file_path))

    @Slot(str, int)
    def recordNavigation(self, file_path: str, line_number: int) -> None:
        self.appendMessage("Navigated to {}:{}".format(file_path, line_number))


def connect_output_sources(output: WorkbenchOutputModel, workbench) -> None:
    """Record file opens and Search navigation in the Output model."""
    output.appendMessage("Workbench ready.")
    workbench.fileOpened.connect(output.recordFileOpened)
    workbench.editorNavigationRequested.connect(output.recordNavigation)
