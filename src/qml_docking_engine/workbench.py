"""Initial single-window workbench state exposed to Qt Quick."""

import copy
import hashlib
import json
import math
import os
import uuid
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Property,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)

from .model import DOCK_TARGETS, DockItem, DockLayout, GroupNode, SplitNode, WorkbenchLayout


WORKBENCH_SCHEMA_VERSION = 13
TAB_STRIP_HEIGHT = 38.0
VIEW_CATALOG = {
    "outline": {
        "title": "Outline",
        "icon": "≡",
        "content": "Outline view content",
        "min_width": 180,
        "min_height": 120,
    },
    "timeline": {
        "title": "Timeline",
        "icon": "◷",
        "content": "Timeline view content",
        "min_width": 180,
        "min_height": 120,
    },
    "extensions": {
        "title": "Extensions",
        "icon": "◇",
        "content": "Extensions view content",
        "min_width": 180,
        "min_height": 120,
    },
}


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
    ICON_ROLE = PREVIEW_ROLE + 1
    CONTENT_ROLE = ICON_ROLE + 1
    CLOSE_BEHAVIOR_ROLE = CONTENT_ROLE + 1
    ALLOWED_TARGETS_ROLE = CLOSE_BEHAVIOR_ROLE + 1
    ACTIONS_ROLE = ALLOWED_TARGETS_ROLE + 1

    def __init__(
        self,
        layout: DockLayout,
        group_id: str,
        hidden_items: set,
        parent: QObject = None,
    ) -> None:
        super().__init__(parent)
        self._layout = layout
        self._group_id = group_id
        self._hidden_items = hidden_items

    def _visible_item_ids(self) -> List[str]:
        group = self._layout._find_group(self._group_id)
        return [item_id for item_id in group.items if item_id not in self._hidden_items]

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._visible_item_ids())

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.column() != 0:
            return None
        group = self._layout._find_group(self._group_id)
        item_ids = self._visible_item_ids()
        if index.row() < 0 or index.row() >= len(item_ids):
            return None
        item_id = item_ids[index.row()]
        item = self._layout.items[item_id]
        visible_count = len(self._layout.items) - len(self._hidden_items.intersection(self._layout.items))
        values = {
            self.ITEM_ID_ROLE: item_id,
            self.TITLE_ROLE: item.title,
            self.SELECTED_ROLE: item_id == group.active_item,
            self.CLOSABLE_ROLE: visible_count > 1 and item.close_behavior != "none",
            self.PINNED_ROLE: item.pinned,
            self.PREVIEW_ROLE: item.preview,
            self.ICON_ROLE: item.icon,
            self.CONTENT_ROLE: item.content,
            self.CLOSE_BEHAVIOR_ROLE: item.close_behavior,
            self.ALLOWED_TARGETS_ROLE: list(item.allowed_targets),
            self.ACTIONS_ROLE: copy.deepcopy(item.actions),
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
            self.ICON_ROLE: QByteArray(b"icon"),
            self.CONTENT_ROLE: QByteArray(b"content"),
            self.CLOSE_BEHAVIOR_ROLE: QByteArray(b"closeBehavior"),
            self.ALLOWED_TARGETS_ROLE: QByteArray(b"allowedTargets"),
            self.ACTIONS_ROLE: QByteArray(b"actions"),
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
                "icon": self.data(self.index(row, 0), self.ICON_ROLE),
                "content": self.data(self.index(row, 0), self.CONTENT_ROLE),
                "closeBehavior": self.data(self.index(row, 0), self.CLOSE_BEHAVIOR_ROLE),
                "allowedTargets": self.data(self.index(row, 0), self.ALLOWED_TARGETS_ROLE),
                "actions": self.data(self.index(row, 0), self.ACTIONS_ROLE),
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
    VIEW_VISIBLE_ROLE = ACTIVE_ROLE + 1
    ICON_ROLE = VIEW_VISIBLE_ROLE + 1

    def __init__(self, layout: DockLayout, hidden_items: set, parent: QObject = None) -> None:
        super().__init__(parent)
        self._layout = layout
        self._hidden_items = hidden_items

    def _entries(self):
        entries = []

        def visit(node):
            if isinstance(node, GroupNode):
                entries.extend(
                    (item_id, item_id == node.active_item, item_id not in self._hidden_items)
                    for item_id in node.items
                )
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
        item_id, active, view_visible = entries[index.row()]
        item = self._layout.items[item_id]
        values = {
            self.ITEM_ID_ROLE: item_id,
            self.TITLE_ROLE: item.title,
            self.ACTIVE_ROLE: active and view_visible,
            self.VIEW_VISIBLE_ROLE: view_visible,
            self.ICON_ROLE: item.icon,
        }
        if role == Qt.ItemDataRole.DisplayRole:
            return item.title
        return values.get(role)

    def roleNames(self):
        return {
            self.ITEM_ID_ROLE: QByteArray(b"itemId"),
            self.TITLE_ROLE: QByteArray(b"title"),
            self.ACTIVE_ROLE: QByteArray(b"active"),
            self.VIEW_VISIBLE_ROLE: QByteArray(b"viewVisible"),
            self.ICON_ROLE: QByteArray(b"iconGlyph"),
        }

    def rows(self) -> List[dict]:
        return [
            {
                "itemId": self.data(self.index(row, 0), self.ITEM_ID_ROLE),
                "title": self.data(self.index(row, 0), self.TITLE_ROLE),
                "active": self.data(self.index(row, 0), self.ACTIVE_ROLE),
                "viewVisible": self.data(self.index(row, 0), self.VIEW_VISIBLE_ROLE),
                "iconGlyph": self.data(self.index(row, 0), self.ICON_ROLE),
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
    hiddenViewsChanged = Signal()
    catalogOrderChanged = Signal()
    itemActionTriggered = Signal(str, str, str)
    itemPaneNavigationRequested = Signal(str, str, int, str, str)
    fileOpened = Signal(str)
    editorNavigationRequested = Signal(str, int)
    floatingGroupsChanged = Signal()
    sidebarTreeChanged = Signal()
    secondaryTreeChanged = Signal()
    panelTreeChanged = Signal()
    sidebarVisibleChanged = Signal()
    secondaryVisibleChanged = Signal()
    panelVisibleChanged = Signal()
    focusModeChanged = Signal()
    centeredEditorLayoutChanged = Signal()
    compactModeChanged = Signal()
    maximizedEditorGroupChanged = Signal()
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
        self._floating_groups = {}
        self._hidden_items = set()
        self._catalog_order = list(VIEW_CATALOG)
        self._group_ids = {"sidebar": "main", "secondary": "main", "editor": "main", "panel": "main"}
        self._visible = {"sidebar": True, "secondary": False, "panel": True}
        self._panel_position = "bottom"
        self._panel_alignment = "center"
        self._panel_maximized = False
        self._focus_mode = False
        self._centered_editor_layout = False
        self._compact_mode = False
        self._maximized_editor_group_id = ""
        self._activity_bar_visible = True
        self._activity_bar_position = "left"
        self._sidebar_position = "left"
        self._sidebar_width = 250.0
        self._secondary_width = 250.0
        self._panel_height = 210.0
        self._panel_width = 320.0
        self._add_items("sidebar", [
            DockItem("explorer", "Explorer", min_width=180, icon="▣", content="Explorer file tree"),
            DockItem("search", "Search", min_width=180, icon="⌕", content="Search results"),
            DockItem(
                "source-control", "Source Control", min_width=180, icon="⑂",
                content="Source control changes",
            ),
        ])
        self._add_items("editor", [
            DockItem(
                "welcome", "Welcome", min_width=320, min_height=220,
                icon="⌂", content="Welcome to QMLDockingEngine.",
            ),
            DockItem(
                "readme", "README.md", min_width=280, min_height=180,
                icon="▤", content="Project documentation content", supports_split=True,
            ),
        ])
        self._add_items("panel", [
            DockItem(
                "terminal", "Terminal", min_width=180, min_height=100,
                icon=">_", content="Terminal output",
            ),
            DockItem("output", "Output", min_width=180, min_height=100, icon="▤", content="Output log"),
            DockItem("problems", "Problems", min_width=180, min_height=100, icon="!", content="No problems"),
        ])
        self._workbench_layout = WorkbenchLayout.from_preferences(
            self._layouts,
            self._sidebar_position,
            self._panel_position,
            self._sidebar_width,
            self._secondary_width,
            self._panel_width,
            self._panel_height,
        )
        self._tab_models = {
            region: DockTabListModel(layout, self._group_ids[region], self._hidden_items, self)
            for region, layout in self._layouts.items()
        }
        self._sidebar_activities = DockActivityListModel(
            self._layouts["sidebar"], self._hidden_items, self
        )

    def _add_items(self, region: str, items: List[DockItem]) -> None:
        layout = self._layouts[region]
        for item in items:
            layout.add_item(item, self._group_ids[region])
        # Start each region at its first tab rather than the last seeded item.
        layout.select_item(self._group_ids[region], items[0].id)

    def _refresh_workbench_layout(self) -> None:
        self._workbench_layout = WorkbenchLayout.from_preferences(
            self._layouts,
            self._sidebar_position,
            self._panel_position,
            self._sidebar_width,
            self._secondary_width,
            self._panel_width,
            self._panel_height,
        )

    def _active_title(self, region: str) -> str:
        layout = self._layouts[region]
        group = layout._find_group(self._group_ids[region])
        if group.active_item is None or group.active_item in self._hidden_items:
            return ""
        return layout.items[group.active_item].title

    def _visible_item_count(self, layout: DockLayout) -> int:
        return len(layout.items) - len(self._hidden_items.intersection(layout.items))

    def _remove_region_item(self, layout: DockLayout, item_id: str) -> None:
        layout.remove_item(item_id)
        was_hidden = item_id in self._hidden_items
        self._hidden_items.discard(item_id)
        if was_hidden:
            self.hiddenViewsChanged.emit()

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

    def _region_node_data(
        self,
        region: str,
        node,
        layout: Optional[DockLayout] = None,
        hidden_items: Optional[set] = None,
    ):
        layout = layout or self._layouts[region]
        hidden_items = self._hidden_items if hidden_items is None else hidden_items
        if isinstance(node, GroupNode):
            content_width, content_height = self._visible_minimum_size(layout, node, hidden_items)
            minimum_width = max(120.0, content_width)
            minimum_height = content_height + TAB_STRIP_HEIGHT
            visible_items = [item_id for item_id in node.items if item_id not in hidden_items]
            visible_region_count = len(layout.items) - len(hidden_items.intersection(layout.items))
            tabs = [
                json.dumps(
                    {
                        "itemId": item_id,
                        "title": layout.items[item_id].title,
                        "icon": layout.items[item_id].icon,
                        "content": layout.items[item_id].content,
                        "closeBehavior": layout.items[item_id].close_behavior,
                        "allowedTargets": layout.items[item_id].allowed_targets,
                        "actions": layout.items[item_id].actions,
                        "supportsSplit": layout.items[item_id].supports_split,
                        "splitMode": layout.items[item_id].split_mode,
                        "groupLocked": node.locked,
                        "selected": item_id == node.active_item and item_id not in hidden_items,
                        "closable": (
                            layout.items[item_id].close_behavior != "none"
                            and (len(visible_items) > 1 or visible_region_count > 1)
                        ),
                        "pinned": layout.items[item_id].pinned,
                        "preview": layout.items[item_id].preview,
                    },
                    sort_keys=True,
                )
                for item_id in visible_items
            ]
            data = {
                "type": "group",
                "id": node.id,
                "locked": node.locked,
                "tabs": tabs,
                "activeTitle": (
                    layout.items[node.active_item].title
                    if node.active_item and node.active_item not in hidden_items else ""
                ),
                "activeContent": (
                    layout.items[node.active_item].content
                    if node.active_item and node.active_item not in hidden_items else ""
                ),
                "activeFilePath": (
                    layout.items[node.active_item].metadata.get("path", "")
                    if node.active_item and node.active_item not in hidden_items
                    and isinstance(layout.items[node.active_item].metadata.get("path", ""), str)
                    else ""
                ),
                "activeItemId": (
                    node.active_item
                    if node.active_item and node.active_item not in hidden_items else ""
                ),
                "activeSupportsSplit": bool(
                    node.active_item and layout.items[node.active_item].supports_split
                    and node.active_item not in hidden_items
                ),
                "activeSplitMode": (
                    layout.items[node.active_item].split_mode
                    if node.active_item and node.active_item not in hidden_items else "none"
                ),
                "activeActions": (
                    layout.items[node.active_item].actions
                    if node.active_item and node.active_item not in hidden_items else []
                ),
            }
        else:
            children = [
                self._region_node_data(region, child, layout, hidden_items)
                for child in node.children
            ]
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

    def _visible_minimum_size(
        self, layout: DockLayout, node, hidden_items: Optional[set] = None
    ) -> Tuple[float, float]:
        hidden_items = self._hidden_items if hidden_items is None else hidden_items
        if isinstance(node, GroupNode):
            visible_items = [
                layout.items[item_id]
                for item_id in node.items
                if item_id not in hidden_items
            ]
            return (
                max((item.min_width for item in visible_items), default=0),
                max((item.min_height for item in visible_items), default=0),
            )
        child_sizes = [
            self._visible_minimum_size(layout, child, hidden_items)
            for child in node.children
        ]
        if node.orientation == "horizontal":
            return sum(size[0] for size in child_sizes), max(
                (size[1] for size in child_sizes), default=0
            )
        return max((size[0] for size in child_sizes), default=0), sum(
            size[1] for size in child_sizes
        )

    def _region_minimum_size(
        self,
        region: str,
        layout: Optional[DockLayout] = None,
        hidden_items: Optional[set] = None,
    ) -> Tuple[float, float]:
        layout = layout or self._layouts[region]
        data = self._region_node_data(region, layout.root, layout, hidden_items)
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

    @Property(bool, notify=focusModeChanged)
    def focusMode(self) -> bool:
        return self._focus_mode

    @Property(bool, notify=centeredEditorLayoutChanged)
    def centeredEditorLayout(self) -> bool:
        return self._centered_editor_layout

    @Property(bool, notify=compactModeChanged)
    def compactMode(self) -> bool:
        return self._compact_mode

    @Property(str, notify=maximizedEditorGroupChanged)
    def maximizedEditorGroupId(self) -> str:
        return self._maximized_editor_group_id

    @Property(bool, notify=activityBarVisibleChanged)
    def activityBarVisible(self) -> bool:
        return self._activity_bar_visible

    @Property(str, notify=activityBarPositionChanged)
    def activityBarPosition(self) -> str:
        return self._activity_bar_position

    @Property(str, notify=sidebarPositionChanged)
    def sidebarPosition(self) -> str:
        return self._sidebar_position

    @Property(str, notify=outerLayoutChanged)
    def workbenchLayoutJson(self) -> str:
        return json.dumps(self._workbench_layout.to_dict(), sort_keys=True)

    @Property(str, notify=hiddenViewsChanged)
    def hiddenViewsJson(self) -> str:
        hidden_views = []
        for region, layout in self._layouts.items():
            for item_id in layout.items:
                if item_id in self._hidden_items:
                    hidden_views.append(
                        {"itemId": item_id, "region": region, "title": layout.items[item_id].title}
                    )
        return json.dumps(hidden_views, sort_keys=True)

    @Property(str, notify=floatingGroupsChanged)
    def floatingGroupsJson(self) -> str:
        floating_groups = []
        for floating_id, data in self._floating_groups.items():
            layout = data["layout"]
            node_data = self._region_node_data("editor", layout.root, layout)
            floating_groups.append(
                {
                    "id": floating_id,
                    "sourceRegion": data["source_region"],
                    "sourceGroupId": data["source_group_id"],
                    "x": data["x"],
                    "y": data["y"],
                    "width": data["width"],
                    "height": data["height"],
                    "title": node_data["activeTitle"] or "Floating Group",
                    "activeTitle": node_data["activeTitle"],
                    "activeContent": node_data["activeContent"],
                    "activeItemId": node_data["activeItemId"],
                    "tabs": [json.loads(tab) for tab in node_data["tabs"]],
                }
            )
        return json.dumps(floating_groups, sort_keys=True)

    @Property(str, notify=catalogOrderChanged)
    def viewCatalogJson(self) -> str:
        return json.dumps(
            [
                {"viewId": view_id, "title": VIEW_CATALOG[view_id]["title"]}
                for view_id in self._catalog_order
            ],
            sort_keys=True,
        )

    @Slot(str, int, result=bool)
    def moveCatalogView(self, view_id: str, index: int) -> bool:
        if (
            view_id not in self._catalog_order
            or isinstance(index, bool)
            or not isinstance(index, int)
            or index < 0
            or index >= len(self._catalog_order)
        ):
            return False
        old_index = self._catalog_order.index(view_id)
        if old_index == index:
            return True
        self._catalog_order.pop(old_index)
        self._catalog_order.insert(index, view_id)
        self.catalogOrderChanged.emit()
        return True

    @Property("QStringList", notify=outerLayoutChanged)
    def outerRegions(self) -> List[str]:
        regions = list(self._workbench_layout.outer_region_order)
        if self._activity_bar_visible and self._activity_bar_position == "left":
            regions.insert(0, "activity-left")
        if self._activity_bar_visible and self._activity_bar_position == "right":
            regions.append("activity-right")
        return regions

    @Property("QStringList", notify=panelPositionChanged)
    def centerRegions(self) -> List[str]:
        return self._workbench_layout.center_region_order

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
        if item_id in self._hidden_items:
            self.setItemVisible(region, item_id, True)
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
        item = layout.items[item_id]
        if item.close_behavior == "none":
            return False
        if item_id not in self._hidden_items and self._visible_item_count(layout) <= 1:
            return False
        if item.close_behavior == "hide":
            return self.setItemVisible(region, item_id, False)
        self._remove_region_item(layout, item_id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def selectGroupItem(self, group_id: str, item_id: str) -> bool:
        return self.selectRegionGroupItem("editor", group_id, item_id)

    @Slot(str, str, str, result=bool)
    def selectRegionGroupItem(self, region: str, group_id: str, item_id: str) -> bool:
        if region not in self._layouts:
            return False
        if item_id in self._hidden_items:
            self.setItemVisible(region, item_id, True)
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

    @Slot(str, str, str, str, result=bool)
    def addRegionGroupItem(self, region: str, group_id: str, item_id: str, title: str) -> bool:
        """Add a new tab to a selected group, generating an ID when omitted."""
        if region not in self._layouts or not isinstance(title, str) or not title.strip():
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False

        title = title.strip()
        if not item_id:
            item_id = "view-{}".format(uuid.uuid4())
            existing_titles = {layout.items[existing].title for existing in group.items}
            base_title = title
            suffix = 2
            while title in existing_titles:
                title = "{} {}".format(base_title, suffix)
                suffix += 1
        if any(item_id in region_layout.items for region_layout in self._layouts.values()):
            return False

        try:
            layout.add_item(DockItem(item_id, title, min_width=180, min_height=120), group_id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def addDockItemFromJson(self, region: str, group_id: str, serialized_item: str) -> bool:
        """Register a data-driven dock item descriptor in a selected group."""
        if region not in self._layouts:
            return False
        try:
            data = json.loads(serialized_item, parse_constant=_reject_json_constant)
            if not isinstance(data, dict):
                return False
            item = DockItem(
                id=data["id"],
                title=data["title"],
                min_width=data.get("min_width", 0),
                min_height=data.get("min_height", 0),
                metadata=data.get("metadata", {}),
                pinned=data.get("pinned", False),
                preview=data.get("preview", False),
                icon=data.get("icon", ""),
                content=data.get("content", ""),
                close_behavior=data.get("close_behavior", "close"),
                allowed_targets=data.get("allowed_targets", list(DOCK_TARGETS)),
                actions=data.get("actions", []),
                supports_split=data.get("supports_split", False),
                split_mode=data.get("split_mode", "none"),
            )
            if region not in item.allowed_targets:
                return False
            if any(item.id in layout.items for layout in self._layouts.values()):
                return False
            self._layouts[region].add_item(item, group_id)
        except (KeyError, TypeError, ValueError):
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def triggerItemAction(self, region: str, item_id: str, action_id: str) -> bool:
        if region not in self._layouts or item_id in self._hidden_items:
            return False
        try:
            group = self._layouts[region]._find_item_group(item_id)
        except ValueError:
            return False
        if group.active_item != item_id:
            return False
        if not any(action.get("id") == action_id for action in self._layouts[region].items[item_id].actions):
            return False
        self.itemActionTriggered.emit(region, item_id, action_id)
        return True

    @Slot(str, str, str, str, result=bool)
    def setItemSplitMode(self, region: str, group_id: str, item_id: str, mode: str) -> bool:
        if region != "editor" or mode not in ("none", "synchronized", "independent"):
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items:
            return False
        item = layout.items[item_id]
        if mode != "none" and not item.supports_split:
            return False
        if item.split_mode == mode:
            return True
        item.split_mode = mode
        try:
            layout.validate()
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, int, str, result=bool)
    def navigateItemPane(self, region: str, item_id: str, pane_index: int, direction: str) -> bool:
        if region != "editor" or type(pane_index) is not int or pane_index not in (0, 1):
            return False
        if direction not in ("up", "down", "left", "right", "page-up", "page-down"):
            return False
        layout = self._layouts[region]
        try:
            item = layout.items[item_id]
            layout._find_item_group(item_id)
        except (KeyError, ValueError):
            return False
        if not item.supports_split or item.split_mode == "none":
            return False
        self.itemPaneNavigationRequested.emit(
            region,
            item_id,
            -1 if item.split_mode == "synchronized" else pane_index,
            direction,
            item.split_mode,
        )
        return True

    @Slot(str, str, str, result=bool)
    @Slot(str, str, str, float, float, result=bool)
    def openDroppedFile(
        self,
        region: str,
        group_id: str,
        file_url: str,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        """Open a local file URL as a dock item in the region/group receiving it."""
        if region not in self._layouts or not isinstance(file_url, str):
            return False
        try:
            url = QUrl(file_url)
            if not url.isValid() or url.scheme().lower() != "file":
                return False
            path = os.path.realpath(url.toLocalFile())
            if not path or not os.path.isfile(path):
                return False
            target_layout = self._layouts[region]
            target_layout._find_group(group_id)
        except (OSError, ValueError):
            return False

        path_key = os.path.normcase(path).encode("utf-8")
        item_id = "file-{}".format(hashlib.sha256(path_key).hexdigest())
        for source_region, source_layout in self._layouts.items():
            if item_id not in source_layout.items:
                continue
            existing_path = source_layout.items[item_id].metadata.get("path")
            if (
                not isinstance(existing_path, str)
                or os.path.normcase(existing_path) != os.path.normcase(path)
            ):
                return False
            source_group = source_layout._find_item_group(item_id)
            if source_region == region and source_group.id == group_id:
                opened = self.selectRegionGroupItem(region, group_id, item_id)
                if opened:
                    self.fileOpened.emit(path)
                return opened
            moved = self.dockItemToGroup(
                source_region,
                item_id,
                region,
                group_id,
                "",
                False,
                target_width,
                target_height,
            )
            if moved and item_id in self._hidden_items:
                self.setItemVisible(region, item_id, True)
            if moved:
                self.fileOpened.emit(path)
            return moved

        title = os.path.basename(path) or path
        group = target_layout._find_group(group_id)
        existing_titles = {target_layout.items[existing].title for existing in group.items}
        base_title = title
        suffix = 2
        while title in existing_titles:
            title = "{} ({})".format(base_title, suffix)
            suffix += 1
        item = DockItem(
            item_id,
            title,
            min_width=180,
            min_height=120,
            metadata={"path": path},
            icon="▤",
            content=path,
            allowed_targets=list(DOCK_TARGETS),
        )
        if not self._region_group_drop_fits(
            target_layout, group, None, item, "", target_width, target_height
        ):
            return False
        try:
            target_layout.add_item(item, group_id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        self.fileOpened.emit(path)
        return True

    @Slot(str, int, result=bool)
    def openSearchResult(self, file_url: str, line_number: int) -> bool:
        """Open a search result and notify editor hosts of its requested line."""
        if type(line_number) is not int or line_number < 1:
            return False
        url = QUrl(file_url)
        if not url.isValid() or url.scheme().lower() != "file":
            return False
        path = os.path.realpath(url.toLocalFile())
        if not path or not self.openDroppedFile("editor", self.editorGroupId, file_url):
            return False
        QTimer.singleShot(
            0, lambda: self.editorNavigationRequested.emit(path, line_number)
        )
        return True

    @Slot(str, str, bool, result=bool)
    def setItemVisible(self, region: str, item_id: str, visible: bool) -> bool:
        """Hide/show a dock item without removing it from its group or catalog."""
        if region not in self._layouts or type(visible) is not bool:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_item_group(item_id)
        except ValueError:
            return False

        is_visible = item_id not in self._hidden_items
        if is_visible == visible:
            return True
        if visible:
            group_was_empty = all(existing in self._hidden_items for existing in group.items)
            self._hidden_items.remove(item_id)
            if group_was_empty:
                layout.select_item(group.id, item_id)
        else:
            self._hidden_items.add(item_id)
            if group.active_item == item_id:
                index = group.items.index(item_id)
                candidates = group.items[index + 1:] + list(reversed(group.items[:index]))
                replacement = next(
                    (existing for existing in candidates if existing not in self._hidden_items),
                    None,
                )
                if replacement is not None:
                    layout.select_item(group.id, replacement)

        self._emit_region_changed(region)
        self.hiddenViewsChanged.emit()
        return True

    @Slot(str, str, str, result=bool)
    def openCatalogView(self, region: str, group_id: str, view_id: str) -> bool:
        """Open a catalog view in a group, moving an existing instance if needed."""
        if region not in self._layouts or view_id not in VIEW_CATALOG:
            return False
        target_layout = self._layouts[region]
        try:
            target_group = target_layout._find_group(group_id)
        except ValueError:
            return False

        descriptor = VIEW_CATALOG[view_id]
        title = descriptor["title"]
        for source_region, source_layout in self._layouts.items():
            if view_id not in source_layout.items:
                continue
            source_group = source_layout._find_item_group(view_id)
            if view_id in self._hidden_items:
                self.setItemVisible(source_region, view_id, True)
            if source_region == region and source_group.id == target_group.id:
                return self.selectRegionGroupItem(region, group_id, view_id)
            return self.dockItemToGroup(source_region, view_id, region, group_id, "", False)

        try:
            target_layout.add_item(
                DockItem(view_id, **descriptor),
                group_id,
            )
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    @Slot(str, str, str, str, bool, float, float, result=bool)
    def openCatalogViewBeside(
        self,
        region: str,
        group_id: str,
        view_id: str,
        orientation: str = "horizontal",
        before: bool = False,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        """Create a neighboring editor group with a catalog view, retaining current tabs."""
        if (
            region != "editor"
            or view_id not in VIEW_CATALOG
            or orientation not in ("horizontal", "vertical")
        ):
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if not group.items:
            return False

        item_id = view_id
        if any(item_id in region_layout.items for region_layout in self._layouts.values()):
            item_id = "{}-beside-{}".format(view_id, uuid.uuid4())
        descriptor = VIEW_CATALOG[view_id]
        item = DockItem(
            item_id,
            descriptor["title"],
            min_width=descriptor["min_width"],
            min_height=descriptor["min_height"],
            metadata={"catalog_view_id": view_id},
            icon=descriptor["icon"],
            content=descriptor["content"],
        )
        if not self._region_group_drop_fits(
            layout, group, group, item, orientation, target_width, target_height
        ):
            return False

        candidate = copy.deepcopy(layout)
        new_group_id = "editor-beside-{}".format(uuid.uuid4())
        try:
            target_group = candidate._find_group(group_id)
            candidate.items[item_id] = item
            new_group = GroupNode(id=new_group_id, items=[item_id], active_item=item_id)
            split = SplitNode(
                orientation=orientation,
                children=[new_group, target_group] if before else [target_group, new_group],
                sizes=[0.5, 0.5],
            )
            candidate._replace_node(group_id, split)
            candidate.validate()
        except ValueError:
            return False
        self._layouts[region] = candidate
        self._tab_models[region].set_layout(candidate)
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
        if item_id not in group.items:
            return False
        item = layout.items[item_id]
        if item.close_behavior == "none":
            return False
        if item_id not in self._hidden_items and self._visible_item_count(layout) <= 1:
            return False
        if item.close_behavior == "hide":
            return self.setItemVisible(region, item_id, False)
        self._remove_region_item(layout, item_id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def closeOtherRegionGroupItems(self, region: str, group_id: str, item_id: str) -> bool:
        """Close other unpinned tabs in a group, keeping the requested tab active."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items:
            return False

        to_close = [
            existing for existing in group.items
            if existing != item_id and existing not in self._hidden_items
            and not layout.items[existing].pinned and layout.items[existing].close_behavior != "none"
        ]
        if not to_close:
            return False
        for existing in to_close:
            if layout.items[existing].close_behavior == "hide":
                self.setItemVisible(region, existing, False)
            else:
                self._remove_region_item(layout, existing)
        layout.select_item(group_id, item_id)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=bool)
    def closeRegionGroup(self, region: str, group_id: str, item_id: str) -> bool:
        """Close a group's unpinned tabs while preserving pins and the region's last tab."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        try:
            group = layout._find_group(group_id)
        except ValueError:
            return False
        if item_id not in group.items:
            return False

        pinned = [
            existing for existing in group.items
            if layout.items[existing].pinned or layout.items[existing].close_behavior == "none"
        ]
        keep = pinned[:]
        visible_items = [existing for existing in group.items if existing not in self._hidden_items]
        if not keep and self._visible_item_count(layout) == len(visible_items):
            # A region must remain usable even when its only group is closed.
            keep = [item_id] if item_id in visible_items else []
        to_close = [
            existing for existing in group.items
            if existing not in keep and existing not in self._hidden_items
        ]
        if not to_close:
            return False

        for existing in to_close:
            if layout.items[existing].close_behavior == "hide":
                self.setItemVisible(region, existing, False)
            else:
                self._remove_region_item(layout, existing)
        if keep:
            remaining_group = layout._find_group(group_id)
            active = next((existing for existing in keep if existing == remaining_group.active_item), keep[0])
            layout.select_item(group_id, active)
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def resetRegionGroupLocation(self, region: str, group_id: str) -> bool:
        """Merge a split group back into its region's base group."""
        if region not in self._layouts:
            return False
        layout = self._layouts[region]
        target_group_id = self._group_ids[region]
        try:
            source_group = layout._find_group(group_id)
            target_group = layout._find_group(target_group_id)
        except ValueError:
            return False
        if source_group is target_group:
            return True

        active_item = source_group.active_item
        try:
            layout.merge_groups(source_group.id, target_group.id)
            if active_item is not None:
                layout.select_item(target_group.id, active_item)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, result=bool)
    def equalizeRegionGroup(self, region: str, group_id: str) -> bool:
        if region not in self._layouts:
            return False
        layout = self._layouts[region]

        def find_parent(node):
            if not isinstance(node, SplitNode):
                return None
            if any(child.id == group_id for child in node.children):
                return node
            for child in node.children:
                parent = find_parent(child)
                if parent is not None:
                    return parent
            return None

        try:
            layout._find_group(group_id)
        except ValueError:
            return False
        parent = find_parent(layout.root)
        if parent is None:
            return False
        try:
            layout.distribute_split(parent.id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, bool, result=bool)
    def setRegionGroupLocked(self, region: str, group_id: str, locked: bool) -> bool:
        if region not in self._layouts or type(locked) is not bool:
            return False
        layout = self._layouts[region]
        try:
            layout.set_group_locked(group_id, locked)
        except ValueError:
            return False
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
        if region not in layout.items[item_id].allowed_targets:
            return False
        try:
            layout.move_item(item_id, target.id)
        except ValueError:
            return False
        self._emit_region_changed(region)
        return True

    @Slot(str, str, str, result=str)
    def neighboringGroup(self, region: str, group_id: str, direction: str) -> str:
        if region not in self._layouts:
            return ""
        try:
            return self._layouts[region].neighboring_group(group_id, direction) or ""
        except ValueError:
            return ""

    @Slot(str, str, str, result=bool)
    @Slot(str, str, str, float, float, result=bool)
    def moveRegionGroupToRegion(
        self,
        source_region: str,
        group_id: str,
        target_region: str,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        """Move a complete tab group into another region as a sibling group."""
        if (
            source_region not in self._layouts
            or target_region not in self._layouts
            or source_region == target_region
        ):
            return False
        source_layout = self._layouts[source_region]
        target_layout = self._layouts[target_region]
        try:
            source_group = source_layout._find_group(group_id)
        except ValueError:
            return False
        if not source_group.items:
            return False
        if any(
            target_region not in source_layout.items[item_id].allowed_targets
            for item_id in source_group.items
        ):
            return False
        if source_region != "secondary" and len(source_layout.items) <= len(source_group.items):
            return False
        source_items = list(source_group.items)
        if any(item_id in target_layout.items for item_id in source_items):
            return False
        if any(source_layout.items[item_id].preview for item_id in source_items) and any(
            item.preview for item in target_layout.items.values()
        ):
            return False

        target_is_empty = isinstance(target_layout.root, GroupNode) and not target_layout.root.items
        if target_is_empty and target_layout.root.locked:
            return False
        orientation = (
            "vertical"
            if target_region in ("sidebar", "secondary")
            or (target_region == "panel" and self._panel_position in ("left", "right"))
            else "horizontal"
        )
        source_minimum = self._region_node_data(source_region, source_group, source_layout)
        target_minimum = self._region_node_data(target_region, target_layout.root, target_layout)
        if target_is_empty:
            required_width = source_minimum["minimumWidth"]
            required_height = source_minimum["minimumHeight"]
        elif orientation == "horizontal":
            required_width = target_minimum["minimumWidth"] + source_minimum["minimumWidth"]
            required_height = max(target_minimum["minimumHeight"], source_minimum["minimumHeight"])
        else:
            required_width = max(target_minimum["minimumWidth"], source_minimum["minimumWidth"])
            required_height = target_minimum["minimumHeight"] + source_minimum["minimumHeight"]
        if not self._fits_dimensions(required_width, required_height, target_width, target_height):
            return False

        source_copy = copy.deepcopy(source_layout)
        target_copy = copy.deepcopy(target_layout)
        source_copy_group = source_copy._find_group(group_id)
        active_item = source_copy_group.active_item
        try:
            moved_items = {item_id: copy.deepcopy(source_copy.items[item_id]) for item_id in source_items}
            for item_id, item in moved_items.items():
                target_copy.items[item_id] = item

            if isinstance(target_copy.root, GroupNode) and not target_copy.root.items:
                target_copy.root.items = list(source_items)
                target_copy.root.active_item = active_item
            else:
                new_group_id = "{}-group-{}".format(target_region, uuid.uuid4())
                split_id = "{}-split-{}".format(target_region, uuid.uuid4())
                new_group = GroupNode(
                    id=new_group_id,
                    items=list(source_items),
                    active_item=active_item,
                )
                target_copy.root = SplitNode(
                    id=split_id,
                    orientation=orientation,
                    children=[target_copy.root, new_group],
                    sizes=[0.5, 0.5],
                )

            for item_id in source_items:
                source_copy.remove_item(item_id)
            self._normalize_visible_selection(source_copy)
            self._normalize_visible_selection(target_copy)
            source_copy.validate()
            target_copy.validate()
        except ValueError:
            return False

        self._layouts[source_region] = source_copy
        self._layouts[target_region] = target_copy
        self._tab_models[source_region].set_layout(source_copy)
        self._tab_models[target_region].set_layout(target_copy)
        if source_region == "sidebar":
            self._sidebar_activities.set_layout(source_copy)
        elif target_region == "sidebar":
            self._sidebar_activities.set_layout(target_copy)
        if target_region in self._visible:
            self.setRegionVisible(target_region, True)
        self._workbench_layout.validate()
        self._emit_region_changed(source_region)
        self._emit_region_changed(target_region)
        return True

    @Slot(str, str, float, float, result=str)
    def detachRegionGroup(self, region: str, group_id: str, x: float, y: float) -> str:
        if (
            region not in self._layouts
            or isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
            or isinstance(y, bool) or not isinstance(y, (int, float)) or not math.isfinite(y)
        ):
            return ""
        source_layout = self._layouts[region]
        try:
            source_group = source_layout._find_group(group_id)
        except ValueError:
            return ""
        if not source_group.items or any(item_id in self._hidden_items for item_id in source_group.items):
            return ""
        if region != "secondary" and len(source_layout.items) <= len(source_group.items):
            return ""

        item_ids = list(source_group.items)
        floating_id = "floating-{}".format(uuid.uuid4())
        floating_layout = DockLayout(
            copy.deepcopy(source_group),
            {item_id: copy.deepcopy(source_layout.items[item_id]) for item_id in item_ids},
        )
        source_copy = copy.deepcopy(source_layout)
        try:
            for item_id in item_ids:
                source_copy.remove_item(item_id)
            source_copy.validate()
        except ValueError:
            return ""

        self._layouts[region] = source_copy
        self._tab_models[region].set_layout(source_copy)
        if region == "sidebar":
            self._sidebar_activities.set_layout(source_copy)
        self._floating_groups[floating_id] = {
            "source_region": region,
            "source_group_id": group_id,
            "layout": floating_layout,
            "x": float(x),
            "y": float(y),
            "width": 720.0,
            "height": 480.0,
        }
        self._emit_region_changed(region)
        self.floatingGroupsChanged.emit()
        return floating_id

    @Slot(str, str, result=bool)
    def selectFloatingItem(self, floating_id: str, item_id: str) -> bool:
        data = self._floating_groups.get(floating_id)
        if data is None:
            return False
        layout = data["layout"]
        try:
            group = layout._find_group(layout.root.id)
            if item_id not in group.items or item_id in self._hidden_items:
                return False
            layout.select_item(group.id, item_id)
        except ValueError:
            return False
        self.floatingGroupsChanged.emit()
        return True

    @Slot(str, str, str, result=bool)
    @Slot(str, str, str, float, float, result=bool)
    def redockFloatingGroup(
        self,
        floating_id: str,
        target_region: str,
        target_group_id: str,
        target_width: float = 0,
        target_height: float = 0,
    ) -> bool:
        if target_region not in self._layouts:
            return False
        floating = self._floating_groups.get(floating_id)
        if floating is None:
            return False
        target_layout = self._layouts[target_region]
        try:
            target_group = target_layout._find_group(target_group_id)
        except ValueError:
            target_group_id = self._group_ids[target_region]
            try:
                target_group = target_layout._find_group(target_group_id)
            except ValueError:
                return False

        source_layout = floating["layout"]
        source_group = source_layout._find_group(source_layout.root.id)
        item_ids = list(source_group.items)
        if not item_ids or any(
            target_region not in source_layout.items[item_id].allowed_targets for item_id in item_ids
        ):
            return False
        if any(item_id in target_layout.items for item_id in item_ids):
            return False
        orientation = (
            "vertical"
            if target_region in ("sidebar", "secondary")
            or (target_region == "panel" and self._panel_position in ("left", "right"))
            else "horizontal"
        )
        source_minimum = self._region_node_data("editor", source_group, source_layout)
        target_minimum = self._region_node_data(target_region, target_group, target_layout)
        if target_group is target_layout.root and not target_group.items:
            required_width = source_minimum["minimumWidth"]
            required_height = source_minimum["minimumHeight"]
        elif orientation == "horizontal":
            required_width = target_minimum["minimumWidth"] + source_minimum["minimumWidth"]
            required_height = max(target_minimum["minimumHeight"], source_minimum["minimumHeight"])
        else:
            required_width = max(target_minimum["minimumWidth"], source_minimum["minimumWidth"])
            required_height = target_minimum["minimumHeight"] + source_minimum["minimumHeight"]
        if not self._fits_dimensions(required_width, required_height, target_width, target_height):
            return False

        target_copy = copy.deepcopy(target_layout)
        try:
            copied_target = target_copy._find_group(target_group_id)
            copied_source = copy.deepcopy(source_group)
            for item_id in item_ids:
                target_copy.items[item_id] = copy.deepcopy(source_layout.items[item_id])
            if copied_target is target_copy.root and not copied_target.items:
                copied_source.id = copied_target.id
                target_copy.root = copied_source
            else:
                if target_copy._find_node(copied_source.id) is not None or copied_source.id in target_copy.items:
                    copied_source.id = "{}-float-{}".format(target_region, uuid.uuid4())
                split = SplitNode(
                    id="{}-float-split-{}".format(target_region, uuid.uuid4()),
                    orientation=orientation,
                    children=[copied_target, copied_source],
                    sizes=[0.5, 0.5],
                )
                target_copy._replace_node(copied_target.id, split)
            target_copy.validate()
        except ValueError:
            return False

        self._layouts[target_region] = target_copy
        self._tab_models[target_region].set_layout(target_copy)
        if target_region == "sidebar":
            self._sidebar_activities.set_layout(target_copy)
        self._floating_groups.pop(floating_id)
        if target_region in self._visible:
            self.setRegionVisible(target_region, True)
        self._emit_region_changed(target_region)
        self.floatingGroupsChanged.emit()
        return True

    @Slot(str, float, float, float, float)
    def setFloatingGroupBounds(self, floating_id: str, x: float, y: float, width: float, height: float) -> None:
        data = self._floating_groups.get(floating_id)
        if data is None:
            return
        values = (x, y, width, height)
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            for value in values
        ):
            return
        if width < 320 or height < 240:
            return
        data.update(x=float(x), y=float(y), width=float(width), height=float(height))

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
        if region not in layout.items[item_id].allowed_targets:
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

    @Slot(str, str, str, str, str, float, float, result=bool)
    def canDockItemToGroup(
        self,
        source_region: str,
        item_id: str,
        target_region: str,
        target_group_id: str,
        orientation: str,
        target_width: float,
        target_height: float,
    ) -> bool:
        if (
            source_region not in self._layouts
            or target_region not in self._layouts
            or orientation not in ("", "horizontal", "vertical")
        ):
            return False
        source_layout = self._layouts[source_region]
        target_layout = self._layouts[target_region]
        try:
            source_group = source_layout._find_item_group(item_id)
            target_group = target_layout._find_group(target_group_id)
        except ValueError:
            return False
        if source_layout is target_layout and source_group is target_group and orientation:
            if len(source_group.items) < 2:
                return False
        elif source_layout is not target_layout:
            if source_region != "secondary" and len(source_layout.items) <= 1:
                return False
            if item_id in target_layout.items:
                return False
        item = source_layout.items[item_id]
        if target_region not in item.allowed_targets:
            return False
        if item.preview and any(
            target_layout.items[existing].preview for existing in target_group.items
            if existing != item_id
        ):
            return False
        return self._region_group_drop_fits(
            target_layout,
            target_group,
            source_group,
            item,
            orientation,
            target_width,
            target_height,
        )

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
        if target_region not in item.allowed_targets:
            return False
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

        # The secondary sidebar is an optional view container and may be left
        # empty; the three initially populated regions must retain one item.
        protected_last_item = source_region != "secondary" and len(source_layout.items) <= 1
        if protected_last_item or item_id in target_layout.items:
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
        if region == "editor" and self._maximized_editor_group_id:
            try:
                self._layouts[region]._find_group(self._maximized_editor_group_id)
            except ValueError:
                self._maximized_editor_group_id = ""
                self.maximizedEditorGroupChanged.emit()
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
        self._normalize_visible_selection(self._layouts[region])
        self._sync_region_base_group(region)
        self._tab_models[region].refresh()
        if region == "sidebar":
            self._sidebar_activities.refresh()
            self.sidebarActivitiesChanged.emit()
        for signal in signals[region]:
            signal.emit()
        tree_signals[region].emit()

    def _normalize_visible_selection(self, layout: DockLayout) -> None:
        def visit(node) -> None:
            if isinstance(node, GroupNode):
                if node.active_item in self._hidden_items:
                    node.active_item = next(
                        (item_id for item_id in node.items if item_id not in self._hidden_items),
                        node.active_item,
                    )
                return
            for child in node.children:
                visit(child)

        visit(layout.root)
        layout.validate()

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
        if target_group.locked and source_group is not target_group:
            return False
        existing_ids = [
            item_id for item_id in target_group.items
            if item_id not in self._hidden_items
        ]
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
        self._refresh_workbench_layout()
        self.sidebarPositionChanged.emit()
        self.outerLayoutChanged.emit()

    @Slot(str, float)
    def setRegionSize(self, region: str, size: float) -> None:
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            return
        changed = False
        if region == "sidebar" and size >= max(120, self.sidebarMinimumWidth) and self._sidebar_width != size:
            self._sidebar_width = float(size)
            self.sidebarWidthChanged.emit()
            changed = True
        elif region == "secondary" and size >= max(120, self.secondaryMinimumWidth) and self._secondary_width != size:
            self._secondary_width = float(size)
            self.secondaryWidthChanged.emit()
            changed = True
        elif region == "panel" and size >= max(100, self.panelMinimumHeight) and self._panel_height != size:
            self._panel_height = float(size)
            self.panelHeightChanged.emit()
            changed = True
        if changed:
            self._refresh_workbench_layout()
            self.outerLayoutChanged.emit()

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
        self._refresh_workbench_layout()
        self.panelPositionChanged.emit()
        self.outerLayoutChanged.emit()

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

    @Slot(bool)
    def setFocusMode(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._focus_mode == enabled:
            return
        self._focus_mode = enabled
        self.focusModeChanged.emit()

    @Slot(bool)
    def setCenteredEditorLayout(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._centered_editor_layout == enabled:
            return
        self._centered_editor_layout = enabled
        self.centeredEditorLayoutChanged.emit()

    @Slot(bool)
    def setCompactMode(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._compact_mode == enabled:
            return
        self._compact_mode = enabled
        self.compactModeChanged.emit()

    @Slot(str, result=bool)
    def toggleEditorGroupMaximized(self, group_id: str) -> bool:
        if self._maximized_editor_group_id == group_id:
            self._maximized_editor_group_id = ""
            self.maximizedEditorGroupChanged.emit()
            return True
        layout = self._layouts["editor"]
        if not isinstance(layout.root, SplitNode):
            return False
        try:
            layout._find_group(group_id)
        except ValueError:
            return False
        self._maximized_editor_group_id = group_id
        self.maximizedEditorGroupChanged.emit()
        return True

    @Slot(result=bool)
    def resetLayout(self) -> bool:
        """Restore the built-in workbench layout without changing persistence scope."""
        defaults = WorkbenchModel()
        if not self.restoreLayout(defaults.serializeLayout()):
            return False
        self.setFocusMode(False)
        return True

    @Slot(str, float)
    def setPanelExtent(self, dimension: str, size: float) -> None:
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size):
            return
        changed = False
        if dimension == "width" and size >= max(120, self.panelMinimumWidth) and self._panel_width != size:
            self._panel_width = float(size)
            self.panelWidthChanged.emit()
            changed = True
        elif dimension == "height" and size >= max(100, self.panelMinimumHeight) and self._panel_height != size:
            self._panel_height = float(size)
            self.panelHeightChanged.emit()
            changed = True
        if changed:
            self._refresh_workbench_layout()
            self.outerLayoutChanged.emit()

    @Slot(str)
    def toggleRegion(self, region: str) -> None:
        if region in self._visible:
            self.setRegionVisible(region, not self._visible[region])

    @Slot(result=str)
    def serializeLayout(self) -> str:
        """Serialize complete workbench-owned state using a versioned schema."""
        self._workbench_layout.validate()
        return json.dumps(
            {
                "version": WORKBENCH_SCHEMA_VERSION,
                "layout_tree": self._workbench_layout.to_dict(),
                "regions": {region: layout.to_dict() for region, layout in self._layouts.items()},
                "floating_groups": [
                    {
                        "id": floating_id,
                        "source_region": floating["source_region"],
                        "source_group_id": floating["source_group_id"],
                        "x": floating["x"],
                        "y": floating["y"],
                        "width": floating["width"],
                        "height": floating["height"],
                        "layout": floating["layout"].to_dict(),
                    }
                    for floating_id, floating in self._floating_groups.items()
                ],
                "hidden_items": sorted(self._hidden_items),
                "catalog_order": list(self._catalog_order),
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
            migrate_layout_tree = False
            migrate_hidden_items = False
            migrate_catalog_order = False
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
                version = 7
            if version == 7:
                migrate_layout_tree = True
                version = 8
            if version in (8, 9):
                migrate_hidden_items = True
                version = 10
            if version == 10:
                migrate_catalog_order = True
                version = 11
            if version == 11:
                version = 12
            if version == 12:
                data["floating_groups"] = []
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
            raw_floating_groups = data["floating_groups"]
            if not isinstance(raw_floating_groups, list):
                return False
            floating_groups = {}
            floating_ids = set()
            for entry in raw_floating_groups:
                if not isinstance(entry, dict) or set(entry) != {
                    "id", "source_region", "source_group_id", "x", "y", "width", "height", "layout"
                }:
                    return False
                floating_id = entry["id"]
                source_region = entry["source_region"]
                source_group_id = entry["source_group_id"]
                x, y = entry["x"], entry["y"]
                width, height = entry["width"], entry["height"]
                if (
                    not isinstance(floating_id, str) or not floating_id or floating_id in floating_ids
                    or source_region not in expected_regions
                    or not isinstance(source_group_id, str) or not source_group_id
                    or isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
                    or isinstance(y, bool) or not isinstance(y, (int, float)) or not math.isfinite(y)
                    or not self._valid_dimension(width, 320)
                    or not self._valid_dimension(height, 240)
                ):
                    return False
                floating_layout = DockLayout.from_dict(entry["layout"])
                if not isinstance(floating_layout.root, GroupNode) or not floating_layout.root.items:
                    return False
                if set(floating_layout.items).intersection(all_item_ids):
                    return False
                all_item_ids.extend(floating_layout.items)
                floating_ids.add(floating_id)
                floating_groups[floating_id] = {
                    "source_region": source_region,
                    "source_group_id": source_group_id,
                    "layout": floating_layout,
                    "x": float(x),
                    "y": float(y),
                    "width": float(width),
                    "height": float(height),
                }
            if migrate_hidden_items:
                hidden_items = set()
            else:
                raw_hidden_items = data["hidden_items"]
                if (
                    not isinstance(raw_hidden_items, list)
                    or any(not isinstance(item_id, str) for item_id in raw_hidden_items)
                    or len(raw_hidden_items) != len(set(raw_hidden_items))
                    or not set(raw_hidden_items).issubset(all_item_ids)
                ):
                    return False
                hidden_items = set(raw_hidden_items)
            if migrate_catalog_order:
                catalog_order = list(VIEW_CATALOG)
            else:
                catalog_order = data["catalog_order"]
                if (
                    not isinstance(catalog_order, list)
                    or any(not isinstance(view_id, str) for view_id in catalog_order)
                    or len(catalog_order) != len(VIEW_CATALOG)
                    or len(catalog_order) != len(set(catalog_order))
                    or set(catalog_order) != set(VIEW_CATALOG)
                ):
                    return False
            for layout in layouts.values():
                layout.validate()
            if sidebar_width < max(
                120,
                self._region_minimum_size("sidebar", layouts["sidebar"], hidden_items)[0],
            ):
                return False
            if secondary_width < max(
                120,
                self._region_minimum_size("secondary", layouts["secondary"], hidden_items)[0],
            ):
                return False
            panel_minimum_width, panel_minimum_height = self._region_minimum_size(
                "panel", layouts["panel"], hidden_items
            )
            if panel_position in ("top", "bottom") and panel_height < max(100, panel_minimum_height):
                return False
            if panel_position in ("left", "right") and panel_width < max(120, panel_minimum_width):
                return False
            if migrate_layout_tree:
                workbench_layout = WorkbenchLayout.from_preferences(
                    layouts,
                    sidebar_position,
                    panel_position,
                    sidebar_width,
                    secondary_width,
                    panel_width,
                    panel_height,
                )
            else:
                workbench_layout = WorkbenchLayout.from_dict(layouts, data["layout_tree"])
                if not workbench_layout.matches_preferences(sidebar_position, panel_position):
                    return False
        except (KeyError, TypeError, ValueError, OverflowError):
            return False

        self._layouts = layouts
        self._workbench_layout = workbench_layout
        self._floating_groups = floating_groups
        self.floatingGroupsChanged.emit()
        if self._maximized_editor_group_id:
            self._maximized_editor_group_id = ""
            self.maximizedEditorGroupChanged.emit()
        self._hidden_items.clear()
        self._hidden_items.update(hidden_items)
        self._catalog_order = list(catalog_order)
        for layout in layouts.values():
            self._normalize_visible_selection(layout)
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
        self.editorTreeChanged.emit()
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
        self.hiddenViewsChanged.emit()
        self.catalogOrderChanged.emit()
        return True

    @staticmethod
    def _valid_dimension(value, minimum: float) -> bool:
        return (
            not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(value)
            and value >= minimum
        )
