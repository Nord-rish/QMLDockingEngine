"""Qt Quick adapter for the UI-independent :class:`DockLayout` model."""

import uuid
from typing import Optional

from PySide6.QtCore import QObject, Property, Signal, Slot

from .model import DockLayout


class DockLayoutAdapter(QObject):
    """Expose a ``DockLayout`` tree and its standard mutations to QML.

    The adapter intentionally has no window, region, or editor concepts. Hosts
    can place ``DockLayoutView.qml`` anywhere in their own Qt Quick layout and
    use this object as the view's model/operation bridge.
    """

    layoutChanged = Signal()

    def __init__(self, layout: Optional[DockLayout] = None, parent: QObject = None):
        super().__init__(parent)
        if layout is not None and not isinstance(layout, DockLayout):
            raise TypeError("layout must be a DockLayout instance")
        self._layout = layout if layout is not None else DockLayout()

    @Property(str, notify=layoutChanged)
    def layoutJson(self) -> str:
        return self._layout.to_json()

    @Slot(str, result="QVariantList")
    def minimumSize(self, node_id: str) -> list:
        try:
            return list(self._layout.minimum_size(node_id))
        except ValueError:
            return [0.0, 0.0]

    @Slot(str, str, result=bool)
    def selectItem(self, group_id: str, item_id: str) -> bool:
        try:
            self._layout.select_item(group_id, item_id)
        except ValueError:
            return False
        self.layoutChanged.emit()
        return True

    @Slot(str, str, result=bool)
    @Slot(str, str, int, result=bool)
    def moveItem(self, item_id: str, target_group_id: str, index: int = -1) -> bool:
        try:
            self._layout.move_item(
                item_id,
                target_group_id,
                None if index < 0 else index,
            )
        except (TypeError, ValueError):
            return False
        self.layoutChanged.emit()
        return True

    @Slot(str, str, str, bool, result=bool)
    def splitItem(
        self,
        item_id: str,
        target_group_id: str,
        orientation: str,
        before: bool,
    ) -> bool:
        try:
            self._layout.dock_item_to_split(
                item_id,
                target_group_id,
                "dock-group-" + uuid.uuid4().hex,
                orientation=orientation,
                before=before,
            )
        except (TypeError, ValueError):
            return False
        self.layoutChanged.emit()
        return True

    @Slot(str, "QVariantList", float, result=bool)
    def resizeSplit(self, split_id: str, sizes: list, extent: float) -> bool:
        try:
            self._layout.resize_split(split_id, sizes, extent)
        except (TypeError, ValueError):
            return False
        self.layoutChanged.emit()
        return True

    @Slot(str, result=bool)
    def restoreLayout(self, snapshot: str) -> bool:
        try:
            restored = DockLayout.from_json(snapshot)
        except (TypeError, ValueError):
            return False
        self._layout.root = restored.root
        self._layout.items = restored.items
        self.layoutChanged.emit()
        return True
