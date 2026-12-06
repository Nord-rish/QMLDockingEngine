"""Initial single-window workbench state exposed to Qt Quick."""

import json
import math
import uuid
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, QObject, Property, Qt, Signal, Slot

from .model import DockItem, DockLayout, GroupNode, SplitNode


WORKBENCH_SCHEMA_VERSION = 7
TAB_STRIP_HEIGHT = 38.0


def _reject_json_constant(value: str):
    raise ValueError("non-standard JSON constant: {}".format(value))


class DockTabListModel(QAbstractListModel):
    """Qt Quick list model exposing a region's current group tabs and roles."""

    ITEM_ID_ROLE = int(Qt.ItemDataRole.UserRole) + 1
    TITLE_ROLE = ITEM_ID_ROLE + 1
    SELECTED_ROLE = TITLE_ROLE + 1
    CLOSABLE_ROLE = SELECTED_ROLE + 1
    PINNED_ROLE = CLOSABLE_ROLE + 1
    PREVIEW_ROLE = PINNED_ROLE + 1

    def __init__(self, layout: DockLayout, group_id: str, parent: QObject = None) -> None:
        super().__init__(parent)
        self._layout = layout
        self._group_id = group_id

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._layout._find_group(self._group_id).items)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0:
            return None
        group = self._layout._find_group(self._group_id)
        if index.row() < 0 or index.row() >= len(group.items):
            return None
        item_id = group.items[index.row()]
        item = self._layout.items[item_id]
        values = {
            self.ITEM_ID_ROLE: item_id,
            self.TITLE_ROLE: item.title,
            self.SELECTED_ROLE: item_id == group.active_item,
            self.CLOSABLE_ROLE: len(self._layout.items) > 1,
            self.PINNED_ROLE: item.pinned,
            self.PREVIEW_ROLE: item.preview,
        }
        if role == Qt.ItemDataRole.DisplayRole:
            return item.title
        return values.get(role)

    def roleNames(self):
        return {
            self.ITEM_ID_ROLE: QByteArray(b"itemId"),
            self.TITLE_ROLE: QByteArray(b"title"),
            self.SELECTED_ROLE: QByteArray(b"selected"),
            self.CLOSABLE_ROLE: QByteArray(b"closable"),
            self.PINNED_ROLE: QByteArray(b"pinned"),
            self.PREVIEW_ROLE: QByteArray(b"preview"),
        }

    def rows(self) -> List[dict]:
        """Return plain Python rows for tests and non-QML consumers."""
        return [
            {
                "itemId": self.data(self.index(row, 0), self.ITEM_ID_ROLE),
                "title": self.data(self.index(row, 0), self.TITLE_ROLE),
                "selected": self.data(self.index(row, 0), self.SELECTED_ROLE),
                "closable": self.data(self.index(row, 0), self.CLOSABLE_ROLE),
                "pinned": self.data(self.index(row, 0), self.PINNED_ROLE),
                "preview": self.data(self.index(row, 0), self.PREVIEW_ROLE),
            }
            for row in range(self.rowCount())
        ]

    def refresh(self) -> None:
        self.beginResetModel()
        self.endResetModel()

    def set_layout(self, layout: DockLayout) -> None:
        self.beginResetModel()
        self._layout = layout
        self.endResetModel()

    def set_group_id(self, group_id: str) -> None:
        if self._group_id == group_id:
            self.refresh()
            return
        self.beginResetModel()
        self._group_id = group_id
        self.endResetModel()


class DockActivityListModel(QAbstractListModel):
    """Flat activity-bar listing of all items in a region's nested layout."""

    ITEM_ID_ROLE = int(Qt.ItemDataRole.UserRole) + 1
    TITLE_ROLE = ITEM_ID_ROLE + 1
    ACTIVE_ROLE = TITLE_ROLE + 1

    def __init__(self, layout: DockLayout, parent: QObject = None) -> None:
        super().__init__(parent)
        self._layout = layout

    def _entries(self):
        entries = []

        def visit(node):
            if isinstance(node, GroupNode):
                entries.extend((item_id, item_id == node.active_item) for item_id in node.items)
            else:
                for child in node.children:
                    visit(child)

        visit(self._layout.root)
        return entries

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries())

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        entries = self._entries()
        if not index.isValid() or index.column() != 0 or index.row() < 0 or index.row() >= len(entries):
            return None
        item_id, active = entries[index.row()]
        item = self._layout.items[item_id]
        values = {self.ITEM_ID_ROLE: item_id, self.TITLE_ROLE: item.title, self.ACTIVE_ROLE: active}
        if role == Qt.ItemDataRole.DisplayRole:
            return item.title
        return values.get(role)

    def roleNames(self):
        return {
            self.ITEM_ID_ROLE: QByteArray(b"itemId"),
            self.TITLE_ROLE: QByteArray(b"title"),
            self.ACTIVE_ROLE: QByteArray(b"active"),
        }

    def rows(self) -> List[dict]:
        return [
            {
                "itemId": self.data(self.index(row, 0), self.ITEM_ID_ROLE),
                "title": self.data(self.index(row, 0), self.TITLE_ROLE),
                "active": self.data(self.index(row, 0), self.ACTIVE_ROLE),
            }
            for row in range(self.rowCount())
        ]

    def refresh(self) -> None:
        self.beginResetModel()
        self.endResetModel()

    def set_layout(self, layout: DockLayout) -> None:
        self.beginResetModel()
        self._layout = layout
        self.endResetModel()


class WorkbenchModel(QObject):
    """Small Qt adapter that keeps workbench tabs backed by ``DockLayout``."""

    sidebarTabsChanged = Signal()
    sidebarActivitiesChanged = Signal()
    secondaryTabsChanged = Signal()
    editorTabsChanged = Signal()
    editorTreeChanged = Signal()
    panelTabsChanged = Signal()
    sidebarTreeChanged = Signal()
    secondaryTreeChanged = Signal()
    panelTreeChanged = Signal()
    sidebarVisibleChanged = Signal()
    secondaryVisibleChanged = Signal()
    panelVisibleChanged = Signal()
    panelPositionChanged = Signal()
    panelAlignmentChanged = Signal()
    panelMaximizedChanged = Signal()
    activityBarVisibleChanged = Signal()
    activityBarPositionChanged = Signal()
    sidebarPositionChanged = Signal()
    outerLayoutChanged = Signal()
    activeSidebarTitleChanged = Signal()
    activeEditorTitleChanged = Signal()
    activePanelTitleChanged = Signal()
    sidebarWidthChanged = Signal()
    secondaryWidthChanged = Signal()
    panelHeightChanged = Signal()
    panelWidthChanged = Signal()

    def __init__(self, parent: QObject = None) -> None:
        super().__init__(parent)
        self._layouts: Dict[str, DockLayout] = {
            "sidebar": DockLayout(),
            "secondary": DockLayout(),
            "editor": DockLayout(),
            "panel": DockLayout(),
        }
        self._group_ids = {"sidebar": "main", "secondary": "main", "editor": "main", "panel": "main"}
        self._visible = {"sidebar": True, "secondary": False, "panel": True}
        self._panel_position = "bottom"
        self._panel_alignment = "center"
        self._panel_maximized = False
        self._activity_bar_visible = True
        self._activity_bar_position = "left"
        self._sidebar_position = "left"
        self._sidebar_width = 250.0
        self._secondary_width = 250.0
        self._panel_height = 210.0
        self._panel_width = 320.0
        self._add_items("sidebar", [
            DockItem("explorer", "Explorer", min_width=180),
            DockItem("search", "Search", min_width=180),
            DockItem("source-control", "Source Control", min_width=180),
        ])
        self._add_items("editor", [
            DockItem("welcome", "Welcome", min_width=320, min_height=220),
            DockItem("readme", "README.md", min_width=280, min_height=180),
        ])
        self._add_items("panel", [
            DockItem("terminal", "Terminal", min_width=180, min_height=100),
            DockItem("output", "Output", min_width=180, min_height=100),
            DockItem("problems", "Problems", min_width=180, min_height=100),
        ])
        self._tab_models = {
            region: DockTabListModel(layout, self._group_ids[region], self)
            for region, layout in self._layouts.items()
        }
        self._sidebar_activities = DockActivityListModel(self._layouts["sidebar"], self)

    def _add_items(self, region: str, items: List[DockItem]) -> None:
        layout = self._layouts[region]
        for item in items:
            layout.add_item(item, self._group_ids[region])
        # Start each region at its first tab rather than the last seeded item.
        layout.select_item(self._group_ids[region], items[0].id)

    def _active_title(self, region: str) -> str:
        layout = self._layouts[region]
        group = layout._find_group(self._group_ids[region])
        if group.active_item is None:
            return ""
        return layout.items[group.active_item].title

    @Property(QObject, notify=sidebarTabsChanged)
    def sidebarTabs(self) -> QObject:
        return self._tab_models["sidebar"]

    @Property(QObject, notify=sidebarActivitiesChanged)
    def sidebarActivities(self) -> QObject:
        return self._sidebar_activities

    @Property(QObject, notify=secondaryTabsChanged)
    def secondaryTabs(self) -> QObject:
        return self._tab_models["secondary"]

    @Property(QObject, notify=editorTabsChanged)
    def editorTabs(self) -> QObject:
        return self._tab_models["editor"]

    @Property(str, notify=editorTreeChanged)
    def editorGroupId(self) -> str:
        return self._group_ids["editor"]

    @Property(str, notify=editorTreeChanged)
    def editorTreeJson(self) -> str:
        return json.dumps(self._region_node_data("editor", self._layouts["editor"].root), sort_keys=True)

    @Property(str, notify=sidebarTreeChanged)
    def sidebarTreeJson(self) -> str:
        return json.dumps(self._region_node_data("sidebar", self._layouts["sidebar"].root), sort_keys=True)

    @Property(str, notify=secondaryTreeChanged)
    def secondaryTreeJson(self) -> str:
        return json.dumps(self._region_node_data("secondary", self._layouts["secondary"].root), sort_keys=True)

    @Property(str, notify=panelTreeChanged)
    def panelTreeJson(self) -> str:
        return json.dumps(self._region_node_data("panel", self._layouts["panel"].root), sort_keys=True)

    def _region_node_data(self, region: str, node, layout: Optional[DockLayout] = None):
        layout = layout or self._layouts[region]
        if isinstance(node, GroupNode):
            content_width, content_height = layout.minimum_size(node.id)
            minimum_width = max(120.0, content_width)
            minimum_height = content_height + TAB_STRIP_HEIGHT
            tabs = [
                json.dumps(
                    {
                        "itemId": item_id,
                        "title": layout.items[item_id].title,
                        "selected": item_id == node.active_item,
                        "closable": len(node.items) > 1 or len(layout.items) > 1,
                        "pinned": layout.items[item_id].pinned,
                        "preview": layout.items[item_id].preview,
                        "pinned": layout.items[item_id].pinned,
                        "preview": layout.items[item_id].preview,
                    },
                    sort_keys=True,
                )
                for item_id in node.items
            ]
            data = {
                "type": "group",
                "id": node.id,
                "tabs": tabs,
                "activeTitle": layout.items[node.active_item].title if node.active_item else "",
            }
        else:
            children = [self._region_node_data(region, child, layout) for child in node.children]
            if node.orientation == "horizontal":
                minimum_width = sum(child["minimumWidth"] for child in children)
                minimum_height = max((child["minimumHeight"] for child in children), default=0)
            else:
                minimum_width = max((child["minimumWidth"] for child in children), default=0)
                minimum_height = sum(child["minimumHeight"] for child in children)
            data = {
                "type": "split",
                "id": node.id,
                "orientation": node.orientation,
                "sizes": list(node.sizes),
                "children": [json.dumps(child, sort_keys=True) for child in children],
            }
        data["minimumWidth"] = minimum_width
        data["minimumHeight"] = minimum_height
        return data

    def _region_minimum_size(self, region: str, layout: Optional[DockLayout] = None) -> Tuple[float, float]:
        layout = layout or self._layouts[region]
        data = self._region_node_data(region, layout.root, layout)
        return data["minimumWidth"], data["minimumHeight"]

    @Property(QObject, notify=panelTabsChanged)
    def panelTabs(self) -> QObject:
        return self._tab_models["panel"]

    @Property(float, notify=sidebarTabsChanged)
    def sidebarMinimumWidth(self) -> float:
        return self._region_minimum_size("sidebar")[0]

    @Property(float, notify=sidebarTabsChanged)
    def sidebarMinimumHeight(self) -> float:
        return self._region_minimum_size("sidebar")[1]

    @Property(float, notify=secondaryTabsChanged)
    def secondaryMinimumWidth(self) -> float:
        return self._region_minimum_size("secondary")[0]

    @Property(float, notify=secondaryTabsChanged)
    def secondaryMinimumHeight(self) -> float:
        return self._region_minimum_size("secondary")[1]

    @Property(float, notify=panelTabsChanged)
    def panelMinimumWidth(self) -> float:
        return self._region_minimum_size("panel")[0]

    @Property(float, notify=panelTabsChanged)
    def panelMinimumHeight(self) -> float:
        return self._region_minimum_size("panel")[1]

    def tabRows(self, region: str) -> List[dict]:
        if region not in self._tab_models:
            return []
        return self._tab_models[region].rows()

    def sidebarActivityRows(self) -> List[dict]:
        return self._sidebar_activities.rows()

    @Property(bool, notify=sidebarVisibleChanged)
    def sidebarVisible(self) -> bool:
        return self._visible["sidebar"]

    @Property(bool, notify=secondaryVisibleChanged)
    def secondaryVisible(self) -> bool:
        return self._visible["secondary"]

    @Property(bool, notify=panelVisibleChanged)
    def panelVisible(self) -> bool:
        return self._visible["panel"]

    @Property(float, notify=sidebarWidthChanged)
    def sidebarWidth(self) -> float:
        return self._sidebar_width

    @Property(float, notify=secondaryWidthChanged)
    def secondaryWidth(self) -> float:
        return self._secondary_width

    @Property(float, notify=panelHeightChanged)
    def panelHeight(self) -> float:
        return self._panel_height

    @Property(float, notify=panelWidthChanged)
    def panelWidth(self) -> float:
        return self._panel_width

    @Property(str, notify=panelPositionChanged)
    def panelPosition(self) -> str:
        return self._panel_position

    @Property(str, notify=panelAlignmentChanged)
    def panelAlignment(self) -> str:
        return self._panel_alignment

    @Property(bool, notify=panelMaximizedChanged)
    def panelMaximized(self) -> bool:
        return self._panel_maximized

    @Property(bool, notify=activityBarVisibleChanged)
    def activityBarVisible(self) -> bool:
        return self._activity_bar_visible

    @Property(str, notify=activityBarPositionChanged)
    def activityBarPosition(self) -> str:
        return self._activity_bar_position

    @Property(str, notify=sidebarPositionChanged)
    def sidebarPosition(self) -> str:
        return self._sidebar_position

    @Property("QStringList", notify=outerLayoutChanged)
    def outerRegions(self) -> List[str]:
        left_region = "sidebar" if self._sidebar_position == "left" else "secondary"
        right_region = "secondary" if self._sidebar_position == "left" else "sidebar"
        regions = []
        if self._activity_bar_visible and self._activity_bar_position == "left":
            regions.append("activity-left")
        regions.extend((left_region, "center", right_region))
        if self._activity_bar_visible and self._activity_bar_position == "right":
            regions.append("activity-right")
        return regions

    @Property("QStringList", notify=panelPositionChanged)
    def centerRegions(self) -> List[str]:
        if self._panel_position in ("left", "top"):
            return ["panel", "editor"]
        return ["editor", "panel"]

    @Property(str, notify=activeSidebarTitleChanged)
    def activeSidebarTitle(self) -> str:
        return self._active_title("sidebar")

    @Property(str, notify=activeEditorTitleChanged)
    def activeEditorTitle(self) -> str:
        return self._active_title("editor")

    @Property(str, notify=activePanelTitleChanged)
    def activePanelTitle(self) -> str:
        return self._active_title("panel")

    @Slot(str, str, result=bool)
    def selectItem(self, region: str, item_id: str) -> bool:
        """Select a tab in one of the three initial workbench regions."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_item_group(item_id)
            if group.active_item == item_id:
                return True
            layout.select_item(group.id, item_id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def closeItem(self, region: str, item_id: str) -> bool:
        """Close a tab, keeping one tab in each initial workbench region."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_item_group(item_id)
        except ValueError:
            return False
        if len(layout.items) <= 1:
            return False
        layout.remove_item(item_id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def selectGroupItem(self, group_id: str, item_id: str) -> bool:
        return self.selectRegionGroupItem("editor", group_id, item_id)

    @Slot(str, str, str, result=bool)
    def selectRegionGroupItem(self, region: str, group_id: str, item_id: str) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
            if item_id not in group.items:
                return False
            if group.active_item == item_id:
                return True
            layout.select_item(group_id, item_id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def closeGroupItem(self, group_id: str, item_id: str) -> bool:
        return self.closeRegionGroupItem("editor", group_id, item_id)

    @Slot(str, str, str, result=bool)
    def closeRegionGroupItem(self, region: str, group_id: str, item_id: str) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items or len(layout.items) <= 1:
            return False
        layout.remove_item(item_id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, bool, result=bool)
    def setItemPinned(self, region: str, group_id: str, item_id: str, pinned: bool) -> bool:
        if region != "editor":
            return False
        try:
            layout = self._layouts[region]
            if item_id not in layout._find_group(group_id).items:
                return False
            layout.set_pinned(item_id, pinned)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def promotePreview(self, region: str, group_id: str, item_id: str) -> bool:
        if region != "editor":
            return False
        try:
            group = self._layouts[region]._find_group(group_id)
            if item_id not in group.items:
                return False
            self._layouts[region].promote_preview(item_id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def openPreview(self, group_id: str, item_id: str, title: str) -> bool:
        layout = self._layouts["editor"]
        if not item_id:
            item_id = "preview-{}".format(uuid.uuid4())
        if any(item_id in region_layout.items for region_layout in self._layouts.values()):
            try:
                group = layout._find_item_group(item_id)
            except ValueError:
                return False
            return self.selectGroupItem(group.id, item_id)
        try:
            layout.replace_preview(
                group_id,
                DockItem(item_id, title, min_width=280, min_height=180, preview=True),
            )
        except ValueError:
            return False
        self._emit_region_changed("editor")
        return True

    @Slot(str, str, int, result=bool)
    def moveGroupItem(self, group_id: str, item_id: str, index: int) -> bool:
        return self.moveRegionGroupItem("editor", group_id, item_id, index)

    @Slot(str, str, str, int, result=bool)
    def moveRegionGroupItem(self, region: str, group_id: str, item_id: str, index: int) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items or isinstance(index, bool) or index < 0 or index >= len(group.items):
            return False
        if group.items.index(item_id) == index:
            return True
        layout.move_item(item_id, group_id, index)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def moveEditorItemToGroup(self, source_group_id: str, item_id: str, target_group_id: str) -> bool:
        return self.moveRegionItemToGroup("editor", source_group_id, item_id, target_group_id)

    @Slot(str, str, str, str, result=bool)
    def moveRegionItemToGroup(self, region: str, source_group_id: str, item_id: str, target_group_id: str) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        if source_group_id == target_group_id:
            return False
        try:
            source = layout._find_group(source_group_id)
            target = layout._find_group(target_group_id)
        except ValueError:
            return False
        if item_id not in source.items:
            return False
        layout.move_item(item_id, target.id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, str, bool, result=str)
    def splitEditorGroup(
        self,
        source_group_id: str,
        item_id: str,
        target_group_id: str,
        orientation: str,
        before: bool,
    ) -> str:
        """Split an editor group at an edge, placing the dragged tab in the new group."""
        return self.splitRegionGroup("editor", source_group_id, item_id, target_group_id, orientation, before)

    @Slot(str, str, str, str, str, bool, result=str)
    def splitRegionGroup(
        self,
        region: str,
        source_group_id: str,
        item_id: str,
        target_group_id: str,
        orientation: str,
        before: bool,
    ) -> str:
        if region not in self._layouts:
            return ""
        layout = self._layouts[region]
        if orientation not in ("horizontal", "vertical"):
            return ""
        try:
            source = layout._find_group(source_group_id)
            target = layout._find_group(target_group_id)
        except ValueError:
            return ""
        if item_id not in source.items or (source is target and len(source.items) < 2):
            return ""
        if source is not target:
            layout.move_item(item_id, target.id)
        new_group_id = "{}-{}".format(region, uuid.uuid4())
        try:
            split_id = layout.split_group(target.id, item_id, new_group_id, orientation, before)
        except ValueError:
            return ""
        self._emit_region_changed(region)
        return split_id

    @Slot(str, str)
    def setEditorSplitSizes(self, split_id: str, serialized_sizes: str) -> None:
        self.setRegionSplitSizes("editor", split_id, serialized_sizes)

    @Slot(str, str, str)
    def setRegionSplitSizes(self, region: str, split_id: str, serialized_sizes: str) -> None:
        if region not in self._layouts:
            return
        try:
            payload = json.loads(serialized_sizes)
            if isinstance(payload, dict):
                self._layouts[region].resize_split(split_id, payload["sizes"], payload.get("extent"))
            else:
                self._layouts[region].resize_split(split_id, payload)
        except (KeyError, TypeError, ValueError):
            return

    @Slot(str, str, str, str, bool, result=bool)
    @Slot(str, str, str, str, bool, float, float, result=bool)
    def dockItemToEditorGroup(
        self,
        source_region: str,
        item_id: str,
        target_group_id: str,
        orientation: str,
        before: bool,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        return self.dockItemToGroup(
            source_region,
            item_id,
            "editor",
            target_group_id,
            orientation,
            before,
            target_width,
            target_height,
        )

    @Slot(str, str, str, str, str, bool, result=bool)
    @Slot(str, str, str, str, str, bool, float, float, result=bool)
    def dockItemToGroup(
        self,
        source_region: str,
        item_id: str,
        target_region: str,
        target_group_id: str,
        orientation: str,
        before: bool,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        """Move a tab to any workbench group, optionally splitting at an edge."""
        if source_region not in self._layouts or target_region not in self._layouts:
            return False
        if orientation not in ("", "horizontal", "vertical"):
            return False
        source_layout = self._layouts[source_region]
        target_layout = self._layouts[target_region]
        try:
            source_group = source_layout._find_item_group(item_id)
            target_group = target_layout._find_group(target_group_id)
        except ValueError:
            return False

        if source_layout is target_layout and source_group is target_group:
            if not orientation:
                return True
            if not self._region_group_drop_fits(
                target_layout, target_group, source_group, source_layout.items[item_id],
                orientation, target_width, target_height,
            ):
                return False
            return bool(self.splitRegionGroup(target_region, source_group.id, item_id, target_group.id, orientation, before))

        item = source_layout.items[item_id]
        if not self._region_group_drop_fits(
            target_layout, target_group, source_group, item,
            orientation, target_width, target_height,
        ):
            return False

        if source_layout is target_layout:
            try:
                target_id = target_group.id
                source_layout.move_item(item_id, target_id)
                if orientation:
                    new_group_id = "{}-{}".format(target_region, uuid.uuid4())
                    target_layout.split_group(target_id, item_id, new_group_id, orientation, before)
            except ValueError:
                return False
            self._emit_region_changed(source_region)
            return True

        if len(source_layout.items) <= 1 or item_id in target_layout.items:
            return False

        source_snapshot = source_layout.to_dict()
        target_snapshot = target_layout.to_dict()
        try:
            target_layout.add_item(item, target_group_id)
            source_layout.remove_item(item_id)
            if orientation:
                new_group_id = "{}-{}".format(target_region, uuid.uuid4())
                target_layout.split_group(target_group_id, item_id, new_group_id, orientation, before)
        except ValueError:
            source_layout = DockLayout.from_dict(source_snapshot)
            target_layout = DockLayout.from_dict(target_snapshot)
            self._layouts[source_region] = source_layout
            self._layouts[target_region] = target_layout
            self._tab_models[source_region].set_layout(source_layout)
            self._tab_models[target_region].set_layout(target_layout)
            self._sync_region_base_group(source_region)
            self._sync_region_base_group(target_region)
            return False

        self._emit_region_changed(source_region)
        self._emit_region_changed(target_region)
        return True

    @Slot(str, str, int, result=bool)
    def moveItem(self, region: str, item_id: str, index: int) -> bool:
        """Reorder a tab within its workbench region."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        group_id = self._group_ids[region]
        group = layout._find_group(group_id)
        if item_id not in group.items or isinstance(index, bool) or index < 0 or index >= len(group.items):
            return False
        if group.items.index(item_id) == index:
            return True
        try:
            layout.move_item(item_id, group_id, index)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, bool, result=bool)
    def dropItem(self, region: str, item_id: str, target_id: str, after: bool) -> bool:
        """Place a dragged tab before or after another tab in the same region."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        group = layout._find_group(self._group_ids[region])
        if item_id not in group.items or target_id not in group.items:
            return False
        source_index = group.items.index(item_id)
        target_index = group.items.index(target_id)
        insertion_index = target_index + (1 if after else 0)
        if source_index < insertion_index:
            insertion_index -= 1
        insertion_index = max(0, min(insertion_index, len(group.items) - 1))
        return self.moveItem(region, item_id, insertion_index)

    @Slot(str, str, str, bool, result=bool)
    def dropGroupItem(self, group_id: str, item_id: str, target_id: str, after: bool) -> bool:
        return self.dropRegionGroupItem("editor", group_id, item_id, target_id, after)

    @Slot(str, str, str, str, bool, result=bool)
    def dropRegionGroupItem(self, region: str, group_id: str, item_id: str, target_id: str, after: bool) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items or target_id not in group.items:
            return False
        source_index = group.items.index(item_id)
        target_index = group.items.index(target_id)
        insertion_index = target_index + (1 if after else 0)
        if source_index < insertion_index:
            insertion_index -= 1
        insertion_index = max(0, min(insertion_index, len(group.items) - 1))
        if source_index == insertion_index:
            return True
        layout.move_item(item_id, group_id, insertion_index)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    @Slot(str, str, str, float, float, result=bool)
    def moveItemToRegion(
        self,
        source_region: str,
        item_id: str,
        target_region: str,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        """Move a tab to the end of another workbench region's tab group."""
        if source_region not in self._layouts or target_region not in self._layouts:
            return False
        if source_region == target_region:
            return False
        return self.dockItemToGroup(
            source_region,
            item_id,
            target_region,
            self._group_ids[target_region],
            "",
            False,
            target_width,
            target_height,
        )

    def _emit_region_changed(self, region: str) -> None:
        signals = {
            "sidebar": (self.sidebarTabsChanged, self.activeSidebarTitleChanged),
            "secondary": (self.secondaryTabsChanged,),
            "editor": (self.editorTabsChanged, self.activeEditorTitleChanged),
            "panel": (self.panelTabsChanged, self.activePanelTitleChanged),
        }
        tree_signals = {
            "sidebar": self.sidebarTreeChanged,
            "secondary": self.secondaryTreeChanged,
            "editor": self.editorTreeChanged,
            "panel": self.panelTreeChanged,
        }
        self._sync_region_base_group(region)
        self._tab_models[region].refresh()
        if region == "sidebar":
            self._sidebar_activities.refresh()
            self.sidebarActivitiesChanged.emit()
        for signal in signals[region]:
            signal.emit()
        tree_signals[region].emit()

    def _sync_region_base_group(self, region: str) -> None:
        layout = self._layouts[region]
        current = layout._find_node(self._group_ids[region])
        if isinstance(current, GroupNode):
            return

        def first_group(node):
            if isinstance(node, GroupNode):
                return node.id
            for child in node.children:
                result = first_group(child)
                if result is not None:
                    return result
            return None

        group_id = first_group(layout.root)
        if group_id is not None:
            self._group_ids[region] = group_id
            if hasattr(self, "_tab_models"):
                self._tab_models[region].set_group_id(group_id)

    def _region_group_drop_fits(
        self,
        target_layout: DockLayout,
        target_group: GroupNode,
        source_group: Optional[GroupNode],
        item: DockItem,
        orientation: str,
        target_width: float,
        target_height: float,
    ) -> bool:
        if orientation not in ("", "horizontal", "vertical"):
            return False
        existing_ids = list(target_group.items)
        if source_group is target_group and item.id in existing_ids:
            existing_ids.remove(item.id)
        existing_width = max(
            [120.0] + [target_layout.items[item_id].min_width for item_id in existing_ids]
        )
        existing_height = max(
            (target_layout.items[item_id].min_height for item_id in existing_ids),
            default=0,
        )
        item_width = max(120.0, item.min_width)
        if orientation:
            if not existing_ids:
                return False
            if orientation == "horizontal":
                minimum_width = existing_width + item_width
                minimum_height = max(existing_height, item.min_height) + TAB_STRIP_HEIGHT
            else:
                minimum_width = max(existing_width, item_width)
                minimum_height = existing_height + item.min_height + 2 * TAB_STRIP_HEIGHT
        else:
            minimum_width = max(existing_width, item_width)
            minimum_height = max(existing_height, item.min_height) + TAB_STRIP_HEIGHT
        return self._fits_dimensions(minimum_width, minimum_height, target_width, target_height)

    @staticmethod
    def _fits_dimensions(minimum_width: float, minimum_height: float, width: float, height: float) -> bool:
        def fits(minimum: float, available: float) -> bool:
            if isinstance(available, bool) or not isinstance(available, (int, float)) or not math.isfinite(available):
                return False
            return available == 0 or (available > 0 and minimum <= available + 1e-7)

        return fits(minimum_width, width) and fits(minimum_height, height)

    @Slot(str, bool)
    def setRegionVisible(self, region: str, visible: bool) -> None:
        if region not in self._visible or self._visible[region] == visible:
            return
        self._visible[region] = visible
        if region == "panel" and not visible and self._panel_maximized:
            self._panel_maximized = False
            self.panelMaximizedChanged.emit()
        signals = {
            "sidebar": self.sidebarVisibleChanged,
            "secondary": self.secondaryVisibleChanged,
            "panel": self.panelVisibleChanged,
        }
        signals[region].emit()

    @Slot(bool)
    def setActivityBarVisible(self, visible: bool) -> None:
        visible = bool(visible)
        if self._activity_bar_visible == visible:
            return
        self._activity_bar_visible = visible
        self.activityBarVisibleChanged.emit()
        self.outerLayoutChanged.emit()

    @Slot(str)
    def setActivityBarPosition(self, position: str) -> None:
        if position not in ("left", "right") or position == self._activity_bar_position:
            return
        self._activity_bar_position = position
        self.activityBarPositionChanged.emit()
        self.outerLayoutChanged.emit()

    @Slot(str)
    def setSidebarPosition(self, position: str) -> None:
        if position not in ("left", "right") or position == self._sidebar_position:
            return
        self._sidebar_position = position
        self.sidebarPositionChanged.emit()
        self.outerLayoutChanged.emit()

    @Slot(str, float)
    def setRegionSize(self, region: str, size: float) -> None:
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            return
        if region == "sidebar" and size >= max(120, self.sidebarMinimumWidth) and self._sidebar_width != size:
            self._sidebar_width = float(size)
            self.sidebarWidthChanged.emit()
        elif region == "secondary" and size >= max(120, self.secondaryMinimumWidth) and self._secondary_width != size:
            self._secondary_width = float(size)
            self.secondaryWidthChanged.emit()
        elif region == "panel" and size >= max(100, self.panelMinimumHeight) and self._panel_height != size:
            self._panel_height = float(size)
            self.panelHeightChanged.emit()

    @Slot(str)
    def setPanelPosition(self, position: str) -> None:
        if position not in ("bottom", "top", "left", "right") or position == self._panel_position:
            return
        self._panel_position = position
        if position in ("left", "right") and self._panel_width < max(120, self.panelMinimumWidth):
            self._panel_width = max(120, self.panelMinimumWidth)
            self.panelWidthChanged.emit()
        elif position in ("top", "bottom") and self._panel_height < max(100, self.panelMinimumHeight):
            self._panel_height = max(100, self.panelMinimumHeight)
            self.panelHeightChanged.emit()
        self.panelPositionChanged.emit()

    @Slot(str)
    def setPanelAlignment(self, alignment: str) -> None:
        if alignment not in ("center", "justify", "left", "right") or alignment == self._panel_alignment:
            return
        self._panel_alignment = alignment
        self.panelAlignmentChanged.emit()

    @Slot(bool)
    def setPanelMaximized(self, maximized: bool) -> None:
        maximized = bool(maximized)
        if maximized and not self._visible["panel"]:
            return
        if self._panel_maximized == maximized:
            return
        self._panel_maximized = maximized
        self.panelMaximizedChanged.emit()

    @Slot(str, float)
    def setPanelExtent(self, dimension: str, size: float) -> None:
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            return
        if dimension == "width" and size >= max(120, self.panelMinimumWidth) and self._panel_width != size:
            self._panel_width = float(size)
            self.panelWidthChanged.emit()
        elif dimension == "height" and size >= max(100, self.panelMinimumHeight) and self._panel_height != size:
            self._panel_height = float(size)
            self.panelHeightChanged.emit()

    @Slot(str)
    def toggleRegion(self, region: str) -> None:
        if region in self._visible:
            self.setRegionVisible(region, not self._visible[region])

    @Slot(result=str)
    def serializeLayout(self) -> str:
        """Serialize complete workbench-owned state using a versioned schema."""
        return json.dumps(
            {
                "version": WORKBENCH_SCHEMA_VERSION,
                "regions": {region: layout.to_dict() for region, layout in self._layouts.items()},
                "visibility": dict(self._visible),
                "panel_position": self._panel_position,
                "panel_alignment": self._panel_alignment,
                "panel_maximized": self._panel_maximized,
                "sidebar_position": self._sidebar_position,
                "activity_bar": {
                    "visible": self._activity_bar_visible,
                    "position": self._activity_bar_position,
                },
                "sizes": {
                    "sidebar_width": self._sidebar_width,
                    "secondary_width": self._secondary_width,
                    "panel_height": self._panel_height,
                    "panel_width": self._panel_width,
                },
            },
            allow_nan=False,
            sort_keys=True,
        )

    @Slot(str, result=bool)
    def restoreLayout(self, serialized: str) -> bool:
        """Restore all workbench regions atomically; reject corrupt/stale state."""
        try:
            data = json.loads(serialized, parse_constant=_reject_json_constant)
            if not isinstance(data, dict):
                return False
            json.dumps(data, allow_nan=False)
            regions = data["regions"]
            visibility = data["visibility"]
            sizes = data["sizes"]
            expected_regions = set(self._layouts)
            version = data.get("version")
            if version == 1:
                if not isinstance(regions, dict) or set(regions) != {"sidebar", "editor", "panel"}:
                    return False
                if not isinstance(visibility, dict) or set(visibility) != {"sidebar", "panel"}:
                    return False
                if not isinstance(sizes, dict) or set(sizes) != {"sidebar_width", "panel_height"}:
                    return False
                regions = dict(regions)
                regions["secondary"] = DockLayout().to_dict()
                visibility = dict(visibility)
                visibility["secondary"] = False
                sizes = dict(sizes)
                sizes["secondary_width"] = 250
                version = 2
            if version == 2:
                if not isinstance(sizes, dict):
                    return False
                sizes = dict(sizes)
                sizes["panel_width"] = 320
                data["panel_position"] = "bottom"
                version = 3
            if version == 3:
                data["panel_alignment"] = "center"
                version = 4
            if version == 4:
                data["panel_maximized"] = False
                version = 5
            if version == 5:
                data["activity_bar"] = {"visible": True, "position": "left"}
                version = 6
            if version == 6:
                data["sidebar_position"] = "left"
                version = WORKBENCH_SCHEMA_VERSION
            if version != WORKBENCH_SCHEMA_VERSION:
                return False
            if not isinstance(regions, dict) or set(regions) != expected_regions:
                return False
            if not isinstance(visibility, dict) or set(visibility) != {"sidebar", "secondary", "panel"}:
                return False
            if any(type(value) is not bool for value in visibility.values()):
                return False
            if not isinstance(sizes, dict) or set(sizes) != {
                "sidebar_width", "secondary_width", "panel_height", "panel_width"
            }:
                return False
            sidebar_width = sizes["sidebar_width"]
            secondary_width = sizes["secondary_width"]
            panel_height = sizes["panel_height"]
            panel_width = sizes["panel_width"]
            panel_position = data["panel_position"]
            panel_alignment = data["panel_alignment"]
            panel_maximized = data["panel_maximized"]
            sidebar_position = data["sidebar_position"]
            activity_bar = data["activity_bar"]
            if panel_position not in ("bottom", "top", "left", "right"):
                return False
            if panel_alignment not in ("center", "justify", "left", "right"):
                return False
            if type(panel_maximized) is not bool:
                return False
            if panel_maximized and not visibility["panel"]:
                return False
            if sidebar_position not in ("left", "right"):
                return False
            if not isinstance(activity_bar, dict) or set(activity_bar) != {"visible", "position"}:
                return False
            if type(activity_bar["visible"]) is not bool or activity_bar["position"] not in ("left", "right"):
                return False
            if (
                not self._valid_dimension(sidebar_width, 120)
                or not self._valid_dimension(secondary_width, 120)
                or not self._valid_dimension(panel_height, 100)
                or not self._valid_dimension(panel_width, 120)
            ):
                return False

            layouts = {region: DockLayout.from_dict(regions[region]) for region in expected_regions}
            all_item_ids = [item_id for layout in layouts.values() for item_id in layout.items]
            if len(all_item_ids) != len(set(all_item_ids)):
                return False
            for layout in layouts.values():
                layout.validate()
            if sidebar_width < max(120, self._region_minimum_size("sidebar", layouts["sidebar"])[0]):
                return False
            if secondary_width < max(120, self._region_minimum_size("secondary", layouts["secondary"])[0]):
                return False
            panel_minimum_width, panel_minimum_height = self._region_minimum_size("panel", layouts["panel"])
            if panel_position in ("top", "bottom") and panel_height < max(100, panel_minimum_height):
                return False
            if panel_position in ("left", "right") and panel_width < max(120, panel_minimum_width):
                return False
        except (KeyError, TypeError, ValueError, OverflowError):
            return False

        self._layouts = layouts
        for region, layout in layouts.items():
            self._tab_models[region].set_layout(layout)
        self._sidebar_activities.set_layout(layouts["sidebar"])
        for region in layouts:
            self._sync_region_base_group(region)
        self._visible = dict(visibility)
        self._panel_position = panel_position
        self._panel_alignment = panel_alignment
        self._panel_maximized = panel_maximized
        self._sidebar_position = sidebar_position
        self._activity_bar_visible = activity_bar["visible"]
        self._activity_bar_position = activity_bar["position"]
        self._sidebar_width = float(sidebar_width)
        self._secondary_width = float(secondary_width)
        self._panel_height = float(panel_height)
        self._panel_width = float(panel_width)
        self.sidebarTabsChanged.emit()
        self.secondaryTabsChanged.emit()
        self.editorTabsChanged.emit()
        self.panelTabsChanged.emit()
        self.sidebarTreeChanged.emit()
        self.secondaryTreeChanged.emit()
        self.panelTreeChanged.emit()
        self.sidebarVisibleChanged.emit()
        self.secondaryVisibleChanged.emit()
        self.panelVisibleChanged.emit()
        self.panelPositionChanged.emit()
        self.panelAlignmentChanged.emit()
        self.panelMaximizedChanged.emit()
        self.activityBarVisibleChanged.emit()
        self.activityBarPositionChanged.emit()
        self.sidebarPositionChanged.emit()
        self.outerLayoutChanged.emit()
        self.sidebarWidthChanged.emit()
        self.secondaryWidthChanged.emit()
        self.panelHeightChanged.emit()
        self.panelWidthChanged.emit()
        self.activeSidebarTitleChanged.emit()
        self.activeEditorTitleChanged.emit()
        self.activePanelTitleChanged.emit()
        return True

    @staticmethod
    def _valid_dimension(value, minimum: float) -> bool:
        return (
            not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(value)
            and value >= minimum
        )
