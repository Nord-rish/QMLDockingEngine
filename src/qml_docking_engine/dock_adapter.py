"""Qt Quick adapter for the UI-independent :class:`DockLayout` model."""

import uuid
from typing import Callable, Optional

from PySide6.QtCore import QObject, Property, Signal, Slot

from .model import DockItem, DockLayout, GroupNode, dock_minimum, fits_dock_extent


class DockLayoutAdapter(QObject):
    """Expose a ``DockLayout`` tree and its standard mutations to QML.

    The adapter intentionally has no window, region, or editor concepts. Hosts
    can place ``DockLayoutView.qml`` anywhere in their own Qt Quick layout and
    use this object as the view's model/operation bridge.
    """

    layoutChanged = Signal()

    def __init__(
        self, layout: Optional[DockLayout] = None, parent: QObject = None,
        *, can_close: Optional[Callable[[str], bool]] = None,
    ):
        super().__init__(parent)
        if layout is not None and not isinstance(layout, DockLayout):
            raise TypeError("layout must be a DockLayout instance")
        self._layout = layout if layout is not None else DockLayout()
        self._can_close = can_close

    @Property(str, notify=layoutChanged)
    def layoutJson(self) -> str:
        return self._layout.to_json()

    @Slot(str, result="QVariantList")
    def minimumSize(self, node_id: str) -> list:
        try:
            return list(self._layout.minimum_size(node_id))
        except ValueError:
            return [0.0, 0.0]

    @Slot(str, float, float, result="QVariantList")
    def viewMinimumSize(self, node_id: str, group_chrome: float, splitter: float) -> list:
        def minimum(node):
            if isinstance(node, GroupNode):
                items = [self._layout.items[item_id] for item_id in node.items]
                return (
                    max((item.min_width for item in items), default=0),
                    max((item.min_height for item in items), default=0) + group_chrome,
                )
            widths, heights = zip(*(minimum(child) for child in node.children))
            handles = (len(node.children) - 1) * splitter
            if node.orientation == "horizontal":
                return sum(widths) + handles, max(heights)
            return max(widths), sum(heights) + handles

        node = self._layout._find_node(node_id)
        return list(minimum(node)) if node is not None else [0.0, 0.0]

    def addItem(self, item: DockItem, group_id: str = "main") -> bool:
        """Add a host descriptor and notify the attached view."""
        try:
            self._layout.add_item(item, group_id)
        except (TypeError, ValueError, OverflowError):
            return False
        self.layoutChanged.emit()
        return True

    @Slot(str, result=bool)
    def closeItem(self, item_id: str) -> bool:
        item = self._layout.items.get(item_id)
        if item is None or item.close_behavior != "close":
            return False
        if self._can_close is not None and not self._can_close(item_id):
            return False
        self._layout.remove_item(item_id)
        self.layoutChanged.emit()
        return True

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
            group = self._layout._find_group(target_group_id)
            previous = (list(group.items), group.active_item)
            self._layout.move_item(
                item_id,
                target_group_id,
                None if index < 0 else index,
            )
        except (TypeError, ValueError):
            return False
        if (group.items, group.active_item) != previous:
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

    @Slot(str, str, result=bool)
    def canReorderItem(self, group_id: str, item_id: str) -> bool:
        try:
            group = self._layout._find_group(group_id)
        except ValueError:
            return False
        return item_id in group.items and self._layout.can_reorder_item(item_id, group.items)

    @Slot(str, str, str, float, float, float, float, result=bool)
    def canDockItem(self, item_id, group_id, orientation, width, height, group_chrome, splitter):
        if orientation not in ("", "horizontal", "vertical") or width <= 0 or height <= 0:
            return False
        try:
            source = self._layout._find_item_group(item_id)
            target = self._layout._find_group(group_id)
        except ValueError:
            return False
        if target.locked and source is not target:
            return False
        existing = [self._layout.items[key] for key in target.items if key != item_id]
        if orientation and not existing:
            return False
        item = self._layout.items[item_id]
        minimum = dock_minimum(
            (max((tab.min_width for tab in existing), default=0),
             max((tab.min_height for tab in existing), default=0) + group_chrome),
            (item.min_width, item.min_height + group_chrome), orientation, splitter,
        )
        return fits_dock_extent(minimum, width, height)

    @Slot(str, str, str, bool, int, float, float, float, float, result=bool)
    def dockItem(self, item_id, group_id, orientation, before, index, width, height, group_chrome, splitter):
        if not self.canDockItem(item_id, group_id, orientation, width, height, group_chrome, splitter):
            return False
        if orientation:
            return self.splitItem(item_id, group_id, orientation, before)
        return self.moveItem(item_id, group_id, index)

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
