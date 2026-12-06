"""Headless Qt Quick integration tests for pointer-driven docking behavior."""

import json
import os
import subprocess
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import sys
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QMimeData, QObject, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import (
    QAccessible,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QGuiApplication,
    QMouseEvent,
    QWindow,
)
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QSignalSpy, QTest

from qml_docking_engine.model import GroupNode, SplitNode
from qml_docking_engine.presets import LayoutPresetStore
from qml_docking_engine.workbench import WorkbenchModel
from qml_docking_engine.workspace_explorer import WorkspaceExplorerModel
from qml_docking_engine.workspace_search import WorkspaceSearchModel
from qml_docking_engine.workspace_git import WorkspaceGitStatusModel
from qml_docking_engine.workspace_files import WorkspaceFileContentProvider
from qml_docking_engine.workspace_output import WorkbenchOutputModel, connect_output_sources


QML_PATH = Path(__file__).resolve().parents[1] / "src" / "qml_docking_engine" / "Main.qml"


class QmlDockingInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

    def setUp(self):
        self.engine = None
        self.window = None
        self.workbench = None
        self._settings_directory = tempfile.TemporaryDirectory()
        settings_path = Path(self._settings_directory.name) / "settings.ini"
        self.settings = QSettings(str(settings_path), QSettings.Format.IniFormat)
        self.presets = LayoutPresetStore(self.settings)
        self._open_workbench()

    def tearDown(self):
        self._close_workbench()
        self._settings_directory.cleanup()

    def _open_workbench(
        self,
        workbench=None,
        reduced_motion=False,
        workspace_explorer=None,
        workspace_search=None,
        workspace_git=None,
        workspace_files=None,
        workbench_output=None,
    ):
        self.workbench = workbench or WorkbenchModel()
        self.engine = QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("workbench", self.workbench)
        self.engine.rootContext().setContextProperty(
            "workspaceExplorer",
            WorkspaceExplorerModel() if workspace_explorer is None else workspace_explorer,
        )
        self.engine.rootContext().setContextProperty(
            "workspaceSearch",
            WorkspaceSearchModel() if workspace_search is None else workspace_search,
        )
        self.engine.rootContext().setContextProperty(
            "workspaceGit",
            WorkspaceGitStatusModel() if workspace_git is None else workspace_git,
        )
        self.engine.rootContext().setContextProperty(
            "workspaceFiles",
            WorkspaceFileContentProvider() if workspace_files is None else workspace_files,
        )
        self.engine.rootContext().setContextProperty(
            "workbenchOutput",
            WorkbenchOutputModel() if workbench_output is None else workbench_output,
        )
        self.engine.rootContext().setContextProperty("presets", self.presets)
        self.engine.rootContext().setContextProperty("reducedMotionPreference", reduced_motion)
        self.engine.load(QUrl.fromLocalFile(str(QML_PATH)))
        roots = self.engine.rootObjects()
        self.assertTrue(roots, "Main.qml should load successfully")
        self.window = roots[0]
        self.window.show()
        QTest.qWait(60)

    def _close_workbench(self):
        if self.window is not None:
            self.window.close()
        if self.engine is not None:
            self.engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            QCoreApplication.processEvents()
        self.engine = None
        self.window = None
        self.workbench = None

    def _visual_items(self):
        root = next(
            item for item in self.window.findChildren(QQuickItem)
            if item.objectName() == "Main"
        )

        def walk(item):
            for child in item.childItems():
                if not isinstance(child, QQuickItem):
                    continue
                yield child
                yield from walk(child)

        return list(walk(root))

    def _item(self, object_name):
        return next(item for item in self._visual_items() if item.objectName() == object_name)

    def _drag(self, source, target, x_fraction=0.5, y_fraction=0.5, drop_area=False):
        if drop_area:
            target = target.property("dockDropArea")
            self.assertIsNotNone(target)
        end = self._start_drag(source, target, x_fraction, y_fraction)
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(40)

    def _start_drag(self, source, target, x_fraction=0.5, y_fraction=0.5):
        start = source.mapToScene(QPointF(source.width() / 2, source.height() / 2))
        end = target.mapToScene(QPointF(target.width() * x_fraction, target.height() * y_fraction))
        QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move = QMouseEvent(
            QEvent.MouseMove,
            end,
            end,
            end,
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        QCoreApplication.sendEvent(self.window, move)
        QTest.qWait(20)
        return end

    def test_same_region_reorder_and_cross_region_tab_move(self):
        self._drag(
            self._item("dock-tab-sidebar-explorer"),
            self._item("dock-tab-sidebar-search"),
            x_fraction=0.8,
        )
        self.assertEqual(
            [row["itemId"] for row in self.workbench.tabRows("sidebar")],
            ["search", "explorer", "source-control"],
        )

        self._drag(self._item("dock-tab-sidebar-search"), self._item("region-panel"))
        self.assertNotIn("search", [row["itemId"] for row in self.workbench.tabRows("sidebar")])
        self.assertIn("search", [row["itemId"] for row in self.workbench.tabRows("panel")])

    def test_same_group_tab_insertion_reorders_editor_panel_and_secondary(self):
        cases = (
            ("editor", "welcome", "readme", ["readme", "welcome"]),
            ("panel", "terminal", "output", ["output", "terminal", "problems"]),
            ("secondary", "search", "source-control", ["source-control", "search"]),
        )
        for region, source_id, target_id, expected in cases:
            with self.subTest(region=region):
                self._close_workbench()
                workbench = WorkbenchModel()
                if region == "secondary":
                    workbench.setRegionVisible("secondary", True)
                    workbench.setRegionSize("secondary", 340)
                    workbench.moveItemToRegion("sidebar", "search", "secondary", 340, 500)
                    workbench.moveItemToRegion("sidebar", "source-control", "secondary", 340, 500)
                self._open_workbench(workbench)

                self._drag(
                    self._item("dock-tab-{}-{}".format(region, source_id)),
                    self._item("dock-tab-{}-{}".format(region, target_id)),
                    x_fraction=0.8,
                )
                self.assertEqual(
                    [row["itemId"] for row in workbench.tabRows(region)],
                    expected,
                )
                self.assertEqual(
                    [row["itemId"] for row in workbench.tabRows(region) if row["selected"]],
                    [source_id],
                )

    def test_sidebar_views_can_be_grouped_and_switched_by_tab(self):
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        QTest.qWait(60)
        self._drag(
            self._item("dock-tab-sidebar-search"),
            self._item("sidebar-group-main"),
            drop_area=True,
        )

        self.assertEqual(
            [row["itemId"] for row in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")
        explorer = self._item("dock-tab-sidebar-explorer")
        position = explorer.mapToScene(QPointF(explorer.width() / 2, explorer.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual(self.workbench.activeSidebarTitle, "Explorer")

    def test_group_add_button_creates_and_selects_tabs(self):
        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        add_tab = self._item("add-tab-sidebar-main")
        click(add_tab)
        click(self._item("add-new-tab-sidebar-main"))
        first = self.workbench.tabRows("sidebar")[-1]
        self.assertEqual(first["title"], "New View")
        self.assertTrue(first["selected"])

        click(self._item("add-tab-sidebar-main"))
        click(self._item("add-new-tab-sidebar-main"))
        second = self.workbench.tabRows("sidebar")[-1]
        self.assertEqual(second["title"], "New View 2")
        self.assertNotEqual(first["itemId"], second["itemId"])

        first_tab = self._item("dock-tab-sidebar-" + first["itemId"])
        click(first_tab)
        self.assertEqual(self.workbench.activeSidebarTitle, "New View")

    def test_dynamic_model_updates_and_restore_rebuild_tabs_without_stale_nodes(self):
        default = self.workbench.serializeLayout()
        self.assertTrue(self.workbench.addRegionGroupItem("editor", "main", "", "Temporary"))
        temporary_id = next(
            item_id for item_id, item in self.workbench._layouts["editor"].items.items()
            if item.title == "Temporary"
        )
        QTest.qWait(40)
        self.assertEqual(
            sum(item.objectName() == "dock-tab-editor-" + temporary_id for item in self._visual_items()),
            1,
        )
        self.assertTrue(self.workbench.closeRegionGroupItem("editor", "main", temporary_id))
        QTest.qWait(40)
        self.assertFalse(any(
            item.objectName() == "dock-tab-editor-" + temporary_id for item in self._visual_items()
        ))

        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        nested_state = self.workbench.serializeLayout()
        self.assertTrue(self.workbench.restoreLayout(default))
        QTest.qWait(60)
        names = [item.objectName() for item in self._visual_items()]
        editor_tabs = [name for name in names if name.startswith("dock-tab-editor-")]
        self.assertCountEqual(editor_tabs, ["dock-tab-editor-welcome", "dock-tab-editor-readme"])
        self.assertFalse(any(name.startswith("editor-group-editor-") for name in names))

        self.assertTrue(self.workbench.restoreLayout(nested_state))
        QTest.qWait(60)
        layout = self.workbench._layouts["editor"]
        nested_group = layout._find_item_group("readme")
        self.assertEqual(
            sum(item.objectName() == "editor-group-" + nested_group.id for item in self._visual_items()),
            1,
        )

    def test_empty_root_group_remains_a_drop_target_and_can_reopen_a_catalog_view(self):
        layout = self.workbench._layouts["editor"]
        for item_id in list(layout.items):
            layout.remove_item(item_id)
        self.workbench._emit_region_changed("editor")
        QTest.qWait(50)

        self.assertEqual(layout.root.items, [])
        self.assertTrue(self._item("editor-group-main").isVisible())
        self.assertTrue(self._item("file-drop-editor-main").isVisible())
        self.assertTrue(self._item("add-tab-editor-main").isVisible())

        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        click(self._item("add-tab-editor-main"))
        click(self._item("catalog-view-editor-main-outline"))
        self.assertEqual(self.workbench._layouts["editor"]._find_group("main").items, ["outline"])

    def test_hide_and_restore_view_from_toolbar_and_activity_bar(self):
        self.window.resize(1600, self.window.height())
        QTest.qWait(40)
        self.assertTrue(self.workbench.selectItem("sidebar", "search"))
        QTest.qWait(40)
        search = self._item("dock-tab-sidebar-search")
        position = search.mapToScene(QPointF(search.width() / 2, search.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        hide_view = self._item("hide-view-sidebar-search")
        position = hide_view.mapToScene(QPointF(hide_view.width() / 2, hide_view.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertNotIn("search", [row["itemId"] for row in self.workbench.tabRows("sidebar")])
        self.assertIn("search", {row["itemId"] for row in json.loads(self.workbench.hiddenViewsJson)})
        self.assertEqual(self.workbench.activeSidebarTitle, "Source Control")

        restore_button = self._item("restore-hidden-view-button")
        position = restore_button.mapToScene(
            QPointF(restore_button.width() / 2, restore_button.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        restore_action = self._item("restore-view-sidebar-search")
        position = restore_action.mapToScene(
            QPointF(restore_action.width() / 2, restore_action.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertIn("search", [row["itemId"] for row in self.workbench.tabRows("sidebar")])
        self.assertEqual(self.workbench.activeSidebarTitle, "Source Control")

        search_activity = self._item("activity-left-search")
        position = search_activity.mapToScene(
            QPointF(search_activity.width() / 2, search_activity.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertIn("search", [row["itemId"] for row in self.workbench.tabRows("sidebar")])
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")

    def test_view_catalog_opens_and_moves_views_to_selected_group(self):
        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        click(self._item("add-tab-sidebar-main"))
        click(self._item("catalog-view-sidebar-main-outline"))
        self.assertIn("outline", self.workbench._layouts["sidebar"].items)
        self.assertEqual(self.workbench.activeSidebarTitle, "Outline")

        click(self._item("add-tab-editor-main"))
        click(self._item("catalog-view-editor-main-outline"))
        self.assertNotIn("outline", self.workbench._layouts["sidebar"].items)
        self.assertIn("outline", self.workbench._layouts["editor"].items)
        self.assertEqual(self.workbench.activeEditorTitle, "Outline")

    def test_view_catalog_open_beside_creates_group_and_keeps_source_tabs(self):
        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        click(self._item("add-tab-editor-main"))
        click(self._item("catalog-view-beside-main-outline"))

        layout = self.workbench._layouts["editor"]
        self.assertEqual(layout._find_group("main").items, ["welcome", "readme"])
        beside_group = layout._find_item_group("outline")
        self.assertNotEqual(beside_group.id, "main")
        self.assertEqual(beside_group.items, ["outline"])
        self.assertEqual(beside_group.active_item, "outline")
        self.assertIsInstance(layout.root, SplitNode)

    def test_view_catalog_order_can_be_changed_in_manage_dialog(self):
        self.window.resize(2400, self.window.height())
        QTest.qWait(40)

        manage = self._item("manage-view-catalog-button")
        position = manage.mapToScene(QPointF(manage.width() / 2, manage.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        dialog = self.window.findChild(QObject, "view-catalog-dialog")
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.property("visible"))

        move_outline_down = self._item("move-catalog-down-outline")
        position = move_outline_down.mapToScene(
            QPointF(move_outline_down.width() / 2, move_outline_down.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual(
            [entry["viewId"] for entry in json.loads(self.workbench.viewCatalogJson)],
            ["timeline", "outline", "extensions"],
        )

    def test_custom_dock_item_descriptor_supplies_icon_content_and_close_behavior(self):
        actions_triggered = []
        self.workbench.itemActionTriggered.connect(
            lambda region, item_id, action_id: actions_triggered.append((region, item_id, action_id))
        )
        descriptor = {
            "id": "custom-editor-view",
            "title": "Custom Editor View",
            "icon": "◇",
            "content": "Provided by a custom dock item",
            "min_width": 240,
            "min_height": 150,
            "close_behavior": "none",
            "allowed_targets": ["editor"],
            "actions": [
                {"id": "refresh", "title": "Refresh", "icon": "↻", "placement": "toolbar"},
                {"id": "details", "title": "Details", "placement": "overflow"},
            ],
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("editor", "main", json.dumps(descriptor))
        )
        QTest.qWait(40)

        tab = self._item("dock-tab-editor-custom-editor-view")
        self.assertEqual(tab.property("icon"), "◇")
        self.assertEqual(tab.property("closeBehavior"), "none")
        content = self._item("active-content-editor-main")
        self.assertEqual(content.property("text"), "Provided by a custom dock item")
        self.assertFalse(self._item("close-tab-editor-custom-editor-view").isVisible())

        refresh = self._item("dock-action-editor-main-refresh")
        position = refresh.mapToScene(QPointF(refresh.width() / 2, refresh.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertEqual(actions_triggered, [("editor", "custom-editor-view", "refresh")])

        overflow = self._item("dock-action-overflow-editor-main")
        position = overflow.mapToScene(QPointF(overflow.width() / 2, overflow.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        detail_action = self._item("dock-action-menu-editor-main-details")
        position = detail_action.mapToScene(
            QPointF(detail_action.width() / 2, detail_action.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertEqual(
            actions_triggered,
            [
                ("editor", "custom-editor-view", "refresh"),
                ("editor", "custom-editor-view", "details"),
            ],
        )

    def test_secondary_sidebar_visibility_and_cross_region_docking(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setRegionVisible("secondary", True)
        workbench.setRegionSize("secondary", 340)
        self._open_workbench(workbench)
        secondary = self._item("region-secondary")
        self.assertTrue(secondary.isVisible())
        self.assertEqual(secondary.width(), 340)

        self._drag(self._item("dock-tab-sidebar-search"), secondary)
        self.assertNotIn("search", workbench._layouts["sidebar"].items)
        self.assertIn("search", workbench._layouts["secondary"].items)
        self._drag(self._item("dock-tab-secondary-search"), self._item("region-sidebar"))
        self.assertIn("search", workbench._layouts["sidebar"].items)
        self.assertNotIn("search", workbench._layouts["secondary"].items)

        self._drag(self._item("dock-tab-sidebar-search"), secondary)
        self.assertNotIn("search", workbench._layouts["sidebar"].items)
        self.assertIn("search", workbench._layouts["secondary"].items)

    def test_secondary_sidebar_group_tree_survives_hide_restore_and_group_move(self):
        self.window.resize(1800, self.window.height())
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setRegionSize("secondary", 340)
        self.workbench.openCatalogView("secondary", "main", "outline")
        self.workbench.addRegionGroupItem("secondary", "main", "", "Notes")
        notes_id = next(
            item_id for item_id, item in self.workbench._layouts["secondary"].items.items()
            if item.title == "Notes"
        )
        self.workbench.splitRegionGroup("secondary", "main", "outline", "main", "vertical", False)
        outline_group = self.workbench._layouts["secondary"]._find_item_group("outline")
        QTest.qWait(60)
        self.assertTrue(self._item("secondary-group-" + outline_group.id).isVisible())
        before = self.workbench.serializeLayout()

        self.workbench.setRegionVisible("secondary", False)
        QTest.qWait(40)
        self.assertFalse(any(
            item.objectName() == "region-secondary" and item.isVisible()
            for item in self._visual_items()
        ))
        self.workbench.setRegionVisible("secondary", True)
        QTest.qWait(60)
        self.assertTrue(self._item("secondary-group-" + outline_group.id).isVisible())
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.assertTrue(
            self.workbench.moveRegionGroupToRegion("secondary", outline_group.id, "editor", 1200, 700)
        )
        QTest.qWait(60)
        self.assertIn("outline", self.workbench._layouts["editor"].items)
        self.assertEqual(self.workbench._layouts["secondary"]._find_group("main").items, [notes_id])
        moved_group = self.workbench._layouts["editor"]._find_item_group("outline")
        self.assertTrue(self._item("editor-group-" + moved_group.id).isVisible())

    def test_hidden_region_trees_reappear_with_groups_and_tabs_intact(self):
        workbench = self.workbench
        workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        workbench.splitRegionGroup("panel", "main", "output", "main", "horizontal", False)
        workbench.setRegionVisible("secondary", True)
        workbench.openCatalogView("secondary", "main", "outline")
        workbench.setRegionSize("sidebar", 320)
        workbench.setRegionSize("secondary", 340)
        workbench.setPanelExtent("height", 280)
        QTest.qWait(50)

        before = workbench.serializeLayout()
        expected_layouts = {
            region: layout.to_dict()
            for region, layout in workbench._layouts.items()
        }
        for region in ("sidebar", "secondary", "panel"):
            workbench.setRegionVisible(region, False)
        QTest.qWait(40)
        for region in ("sidebar", "secondary", "panel"):
            workbench.setRegionVisible(region, True)
        QTest.qWait(80)

        self.assertEqual(workbench.serializeLayout(), before)
        for region, expected in expected_layouts.items():
            self.assertEqual(workbench._layouts[region].to_dict(), expected)
        self.assertEqual(workbench.tabRows("secondary")[0]["itemId"], "outline")
        sidebar_search_group = workbench._layouts["sidebar"]._find_item_group("search")
        panel_output_group = workbench._layouts["panel"]._find_item_group("output")
        self.assertTrue(self._item("sidebar-group-" + sidebar_search_group.id).isVisible())
        self.assertTrue(self._item("panel-group-" + panel_output_group.id).isVisible())
        self.assertTrue(self._item("secondary-group-main").isVisible())
        self.assertEqual(workbench.sidebarWidth, 320)
        self.assertEqual(workbench.secondaryWidth, 340)
        self.assertEqual(workbench.panelHeight, 280)

    def test_activity_bar_switches_sidebar_view_and_repositions(self):
        activity_bar = self._item("activity-bar-left")
        self.assertTrue(activity_bar.isVisible())
        explorer = QAccessible.queryAccessibleInterface(self._item("activity-left-explorer"))
        self.assertEqual(explorer.text(QAccessible.Text.Name), "Explorer")
        self.assertTrue(explorer.state().checked)
        search_button = self._item("activity-left-search")
        position = search_button.mapToScene(QPointF(search_button.width() / 2, search_button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertTrue(self.workbench.sidebarActivityRows()[1]["active"])
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")
        explorer = QAccessible.queryAccessibleInterface(self._item("activity-left-explorer"))
        search_button = self._item("activity-left-search")
        search_accessible = QAccessible.queryAccessibleInterface(search_button)
        self.assertFalse(explorer.state().checked)
        self.assertTrue(search_accessible.state().checked)

        # Hidden sidebar views stay available in the activity bar; activating one
        # restores it and selects its tab.
        self.workbench.setItemVisible("sidebar", "explorer", False)
        QTest.qWait(30)
        hidden_explorer = self._item("activity-left-explorer")
        self.assertEqual(hidden_explorer.property("opacity"), 0.45)
        self.assertIn("hidden", QAccessible.queryAccessibleInterface(hidden_explorer)
                        .text(QAccessible.Text.Description).lower())
        position = hidden_explorer.mapToScene(
            QPointF(hidden_explorer.width() / 2, hidden_explorer.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertTrue(self.workbench.sidebarActivityRows()[0]["viewVisible"])
        self.assertTrue(self.workbench.sidebarActivityRows()[0]["active"])

        position_control = self._item("activity-bar-position-control")
        right_index = position_control.property("model").index("right")
        position_control.setProperty("currentIndex", right_index)
        position_control.activated.emit(right_index)
        QTest.qWait(40)
        self.assertTrue(self._item("activity-bar-right").isVisible())

        toggle = self._item("toggle-activity-bar-button")
        position = toggle.mapToScene(QPointF(toggle.width() / 2, toggle.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertFalse(self.workbench.activityBarVisible)
        try:
            self.assertFalse(self._item("activity-bar-right").isVisible())
        except StopIteration:
            pass

        toggle = self._item("toggle-activity-bar-button")
        position = toggle.mapToScene(QPointF(toggle.width() / 2, toggle.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertTrue(self._item("activity-bar-right").isVisible())

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored.activityBarVisible)
        self.assertEqual(restored.activityBarPosition, "right")
        self.assertTrue(restored.sidebarActivityRows()[0]["active"])

    def test_workspace_explorer_expands_refreshes_and_opens_files(self):
        workspace_directory = tempfile.TemporaryDirectory()
        self.addCleanup(workspace_directory.cleanup)
        root = Path(workspace_directory.name)
        source_directory = root / "src"
        source_directory.mkdir()
        source_file = source_directory / "main.py"
        source_file.write_text("print('workspace file')\n", encoding="utf-8")
        (root / "README.md").write_text("Workspace notes\n", encoding="utf-8")

        workbench = self.workbench
        explorer = WorkspaceExplorerModel(str(root))
        file_content = WorkspaceFileContentProvider(str(root))
        self._close_workbench()
        self._open_workbench(
            workbench, workspace_explorer=explorer, workspace_files=file_content
        )

        self.assertEqual(self._item("explorer-root-path").property("text"), str(root.resolve()))
        self.assertIsNotNone(self._item("explorer-entry-src"))
        self.assertIsNotNone(self._item("explorer-entry-README-md"))
        self.assertNotIn("explorer-entry-main-py", {item.objectName() for item in self._visual_items()})

        def click_item(object_name):
            item = self._item(object_name)
            point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
            QTest.qWait(40)

        click_item("explorer-entry-src")
        self.assertIsNotNone(self._item("explorer-entry-src-main-py"))
        click_item("explorer-entry-src-main-py")
        file_item_id = next(
            item_id for item_id, item in workbench._layouts["editor"].items.items()
            if item.metadata.get("path") == str(source_file.resolve())
        )
        self.assertEqual(workbench.activeEditorTitle, "main.py")
        self.assertIn(file_item_id, workbench._layouts["editor"].items)
        editor_text = self._item("file-editor-text-main")
        self.assertIn("print('workspace file')", editor_text.property("text"))

        (source_directory / "new.py").write_text("pass\n", encoding="utf-8")
        click_item("explorer-refresh-button")
        self.assertIsNotNone(self._item("explorer-entry-src-new-py"))

    def test_workspace_search_drives_query_and_opens_result_line(self):
        workspace_directory = tempfile.TemporaryDirectory()
        self.addCleanup(workspace_directory.cleanup)
        root = Path(workspace_directory.name)
        source_directory = root / "src"
        source_directory.mkdir()
        source_file = source_directory / "app.py"
        source_file.write_text(
            "first line\nNeedle is on this line\nlast line\n", encoding="utf-8"
        )
        (root / "notes.txt").write_text("needle appears here too\n", encoding="utf-8")

        workbench = self.workbench
        self.assertTrue(workbench.selectItem("sidebar", "search"))
        search_model = WorkspaceSearchModel(str(root))
        file_content = WorkspaceFileContentProvider(str(root))
        self._close_workbench()
        self._open_workbench(
            workbench, workspace_search=search_model, workspace_files=file_content
        )

        query = self._item("workspace-search-query")
        query.setProperty("text", "NEEDLE")
        button = self._item("workspace-search-button")
        point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(40)

        self.assertEqual(search_model.resultCount, 2)
        self.assertEqual(search_model.status, "2 matches")
        self.assertEqual(
            search_model.data(search_model.index(0, 0), search_model.RelativePathRole),
            "notes.txt",
        )
        self.assertEqual(search_model.data(search_model.index(1, 0), search_model.LineNumberRole), 2)

        navigation = QSignalSpy(workbench.editorNavigationRequested)
        result = self._item("workspace-search-result-1")
        point = result.mapToScene(QPointF(result.width() / 2, result.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(40)
        self.assertEqual(navigation.count(), 1)
        self.assertEqual(navigation.at(0), [str(source_file.resolve()), 2])
        self.assertEqual(workbench.activeEditorTitle, "app.py")
        editor_text = self._item("file-editor-text-main")
        self.assertEqual(editor_text.property("selectedText"), "Needle is on this line")

        query.setProperty("text", "no-such-token")
        query.accepted.emit()
        QTest.qWait(30)
        self.assertEqual(search_model.resultCount, 0)
        self.assertEqual(search_model.status, "0 matches")

    def test_source_control_shows_git_changes_and_opens_existing_files(self):
        workspace_directory = tempfile.TemporaryDirectory()
        self.addCleanup(workspace_directory.cleanup)
        root = Path(workspace_directory.name)

        def git(*arguments):
            return subprocess.run(
                ["git", "-C", str(root), *arguments],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
            )

        git("init", "--quiet")
        tracked = root / "tracked.py"
        tracked.write_text("before\n", encoding="utf-8")
        git("add", "tracked.py")
        git(
            "-c", "user.name=Workbench Tests", "-c", "user.email=tests@example.invalid",
            "commit", "--quiet", "-m", "initial",
        )
        tracked.write_text("after\n", encoding="utf-8")

        workbench = self.workbench
        self.assertTrue(workbench.selectItem("sidebar", "source-control"))
        git_status = WorkspaceGitStatusModel(str(root))
        self._close_workbench()
        self._open_workbench(workbench, workspace_git=git_status)

        self.assertEqual(git_status.status, "1 changed file")
        row = next(
            index for index in range(git_status.rowCount())
            if git_status.data(git_status.index(index, 0), git_status.RelativePathRole)
            == "tracked.py"
        )
        change = self._item("source-control-change-" + str(row))
        self.assertIn("Modified", change.property("text"))
        point = change.mapToScene(QPointF(change.width() / 2, change.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(40)
        self.assertEqual(workbench.activeEditorTitle, "tracked.py")

        (root / "new file.txt").write_text("untracked\n", encoding="utf-8")
        refresh = self._item("source-control-refresh-button")
        point = refresh.mapToScene(QPointF(refresh.width() / 2, refresh.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(40)
        self.assertEqual(git_status.resultCount, 2)
        self.assertTrue(any(
            git_status.data(git_status.index(index, 0), git_status.RelativePathRole)
            == "new file.txt"
            for index in range(git_status.rowCount())
        ))

    def test_output_view_records_file_and_search_navigation_and_can_clear(self):
        workspace_directory = tempfile.TemporaryDirectory()
        self.addCleanup(workspace_directory.cleanup)
        root = Path(workspace_directory.name)
        file_path = root / "notes.txt"
        file_path.write_bytes(b"first line\nsecond line\n")

        workbench = self.workbench
        output = WorkbenchOutputModel()
        connect_output_sources(output, workbench)
        self.assertTrue(workbench.selectItem("panel", "output"))
        self.assertTrue(
            workbench.openSearchResult(QUrl.fromLocalFile(str(file_path)).toString(), 2)
        )
        QCoreApplication.processEvents()
        self._close_workbench()
        self._open_workbench(
            workbench,
            workspace_files=WorkspaceFileContentProvider(str(root)),
            workbench_output=output,
        )

        self.assertEqual(output.rowCount(), 3)
        messages = [
            output.data(output.index(row, 0), output.MessageRole)
            for row in range(output.rowCount())
        ]
        self.assertIn("Opened file:", messages[1])
        self.assertIn("Navigated to", messages[2])
        self.assertIsNotNone(self._item("workbench-output-entries"))

        clear = self._item("clear-output-button")
        point = clear.mapToScene(QPointF(clear.width() / 2, clear.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
        QTest.qWait(30)
        self.assertEqual(output.rowCount(), 0)
        self.assertTrue(self._item("output-empty-state").isVisible())

    def test_keyboard_focus_navigation_and_tab_reorder(self):
        workbench = self.workbench
        workbench.setRegionVisible("sidebar", False)
        self._close_workbench()
        self._open_workbench(workbench)
        QTest.keyClick(self.window, Qt.Key_E, Qt.ControlModifier | Qt.ShiftModifier)
        QTest.qWait(60)
        self.assertTrue(self.workbench.sidebarVisible)
        explorer = self._item("dock-tab-sidebar-explorer").property("focusItem")
        self.assertTrue(explorer.hasActiveFocus())

        QTest.keyClick(self.window, Qt.Key_Down)
        QTest.qWait(30)
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")
        search = self._item("dock-tab-sidebar-search").property("focusItem")
        self.assertTrue(search.hasActiveFocus())

        QTest.keyClick(self.window, Qt.Key_Down, Qt.AltModifier)
        QTest.qWait(40)
        self.assertEqual(
            [row["itemId"] for row in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )
        self.assertTrue(self._item("dock-tab-sidebar-search").property("focusItem").hasActiveFocus())

    def test_ctrl_w_closes_tab_and_restores_focus_to_remaining_selection(self):
        readme = self._item("dock-tab-editor-readme").property("focusItem")
        readme.forceActiveFocus()
        self.assertTrue(readme.hasActiveFocus())

        QTest.keyClick(self.window, Qt.Key_W, Qt.ControlModifier)
        QTest.qWait(70)

        self.assertNotIn("readme", self.workbench._layouts["editor"].items)
        self.assertEqual(self.workbench._layouts["editor"]._find_group("main").active_item, "welcome")
        self.assertTrue(self._item("dock-tab-editor-welcome").property("focusItem").hasActiveFocus())

    def test_tab_key_moves_focus_between_tabs_and_group_content(self):
        welcome = self._item("dock-tab-editor-welcome").property("focusItem")
        readme = self._item("dock-tab-editor-readme").property("focusItem")
        content = self._item("group-content-focus-editor-main")
        welcome_accessible = QAccessible.queryAccessibleInterface(welcome)
        readme_accessible = QAccessible.queryAccessibleInterface(readme)
        region_accessible = QAccessible.queryAccessibleInterface(self._item("region-editor"))
        self.assertEqual(region_accessible.text(QAccessible.Text.Name), "Editor Area")
        self.assertEqual(welcome_accessible.text(QAccessible.Text.Name), "Welcome")
        self.assertEqual(welcome_accessible.text(QAccessible.Text.Description), "editor tab, selected")
        self.assertTrue(welcome_accessible.state().checked)
        self.assertFalse(readme_accessible.state().checked)

        self.assertTrue(self.workbench.selectItem("editor", "readme"))
        QTest.qWait(30)
        welcome = self._item("dock-tab-editor-welcome").property("focusItem")
        readme = self._item("dock-tab-editor-readme").property("focusItem")
        welcome_accessible = QAccessible.queryAccessibleInterface(welcome)
        readme_accessible = QAccessible.queryAccessibleInterface(readme)
        self.assertFalse(welcome_accessible.state().checked)
        self.assertTrue(readme_accessible.state().checked)
        readme.forceActiveFocus()
        self.assertTrue(readme.hasActiveFocus())

        QTest.keyClick(self.window, Qt.Key_Tab)
        QTest.qWait(30)
        pin = self._item("pin-tab-editor-readme")
        self.assertTrue(pin.hasActiveFocus())
        QTest.keyClick(self.window, Qt.Key_Tab)
        QTest.qWait(30)
        move_left = self._item("move-tab-left-editor-readme")
        self.assertTrue(move_left.hasActiveFocus())
        close_button = self._item("close-tab-editor-readme")
        QTest.keyClick(self.window, Qt.Key_Tab)
        QTest.qWait(30)
        self.assertTrue(close_button.hasActiveFocus())

        for _ in range(10):
            if content.hasActiveFocus():
                break
            QTest.keyClick(self.window, Qt.Key_Tab)
            QTest.qWait(20)
        self.assertTrue(content.hasActiveFocus())
        content_accessible = QAccessible.queryAccessibleInterface(content)
        self.assertEqual(content_accessible.text(QAccessible.Text.Name), "editor group content")
        self.assertTrue(content_accessible.state().focused)

        QTest.keyClick(self.window, Qt.Key_Tab, Qt.ShiftModifier)
        QTest.qWait(30)
        self.assertFalse(content.hasActiveFocus())
        self.assertIsNotNone(self.window.activeFocusItem())
        self.assertNotEqual(self.window.activeFocusItem(), content)

        for _ in range(10):
            if readme.hasActiveFocus():
                break
            QTest.keyClick(self.window, Qt.Key_Tab, Qt.ShiftModifier)
            QTest.qWait(20)
        self.assertTrue(readme.hasActiveFocus())

    def test_toolbar_and_keyboard_context_actions_have_accessible_names(self):
        expected_names = {
            "toggle-sidebar-button": "Hide primary sidebar",
            "toggle-activity-bar-button": "Hide activity bar",
            "toggle-secondary-sidebar-button": "Show secondary sidebar",
            "toggle-panel-button": "Hide panel",
            "toggle-panel-maximize-button": "Maximize panel",
            "open-preview-button": "Open preview tab",
            "manage-view-catalog-button": "Manage view catalog order",
        }
        for object_name, expected_name in expected_names.items():
            with self.subTest(control=object_name):
                interface = QAccessible.queryAccessibleInterface(self._item(object_name))
                self.assertIsNotNone(interface)
                self.assertEqual(interface.text(QAccessible.Text.Name), expected_name)

        tab = self._item("dock-tab-editor-readme").property("focusItem")
        tab.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_F10, Qt.ShiftModifier)
        QTest.qWait(40)
        hide_view = self._item("hide-view-editor-readme")
        interface = QAccessible.queryAccessibleInterface(hide_view)
        self.assertEqual(interface.text(QAccessible.Text.Name), "Hide View")

    def test_accessibility_roles_and_checked_states_cover_dock_navigation(self):
        cases = (
            ("region-editor", QAccessible.Role.Pane, "Editor Area"),
            ("editor-group-main", QAccessible.Role.Grouping, "Editor group"),
            ("tab-strip-editor-main", QAccessible.Role.PageTabList, "editor tabs"),
            ("activity-bar-left", QAccessible.Role.ToolBar, "Left activity bar"),
        )
        for object_name, expected_role, expected_name in cases:
            with self.subTest(object_name=object_name):
                interface = QAccessible.queryAccessibleInterface(self._item(object_name))
                self.assertIsNotNone(interface)
                self.assertEqual(interface.role(), expected_role)
                self.assertEqual(interface.text(QAccessible.Text.Name), expected_name)

        welcome = self._item("dock-tab-editor-welcome").property("focusItem")
        welcome_accessible = QAccessible.queryAccessibleInterface(welcome)
        self.assertEqual(welcome_accessible.role(), QAccessible.Role.PageTab)
        self.assertTrue(welcome_accessible.state().checked)
        readme_accessible = QAccessible.queryAccessibleInterface(
            self._item("dock-tab-editor-readme").property("focusItem")
        )
        self.assertFalse(readme_accessible.state().checked)
        self.assertFalse(readme_accessible.state().selected)

        sidebar_toggle = QAccessible.queryAccessibleInterface(self._item("toggle-sidebar-button"))
        self.assertTrue(sidebar_toggle.state().checked)
        secondary_toggle = QAccessible.queryAccessibleInterface(
            self._item("toggle-secondary-sidebar-button")
        )
        self.assertFalse(secondary_toggle.state().checked)

    def test_keyboard_commands_move_regions_and_split_editor_groups(self):
        QTest.keyClick(self.window, Qt.Key_E, Qt.ControlModifier | Qt.ShiftModifier)
        QTest.qWait(30)
        QTest.keyClick(self.window, Qt.Key_Down)
        QTest.qWait(30)
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")

        QTest.keyClick(self.window, Qt.Key_3, Qt.ControlModifier | Qt.AltModifier)
        QTest.qWait(60)
        self.assertIn("search", self.workbench._layouts["panel"].items)
        self.assertNotIn("search", self.workbench._layouts["sidebar"].items)

        QTest.keyClick(self.window, Qt.Key_1, Qt.ControlModifier)
        QTest.qWait(30)
        QTest.keyClick(self.window, Qt.Key_Right, Qt.ControlModifier | Qt.AltModifier)
        QTest.qWait(60)
        editor = self.workbench._layouts["editor"]
        self.assertIsInstance(editor.root, SplitNode)
        self.assertEqual(editor.root.orientation, "horizontal")

    def test_keyboard_editor_split_commands_support_all_four_directions(self):
        cases = (
            (Qt.Key_Left, "horizontal", True),
            (Qt.Key_Right, "horizontal", False),
            (Qt.Key_Up, "vertical", True),
            (Qt.Key_Down, "vertical", False),
        )
        for key, orientation, new_group_first in cases:
            with self.subTest(key=key):
                self._close_workbench()
                self._open_workbench()
                source_item = self.workbench._layouts["editor"]._find_group("main").active_item
                QTest.keyClick(self.window, Qt.Key_1, Qt.ControlModifier)
                QTest.qWait(40)
                QTest.keyClick(self.window, key, Qt.ControlModifier | Qt.AltModifier)
                QTest.qWait(60)

                editor = self.workbench._layouts["editor"]
                self.assertIsInstance(editor.root, SplitNode)
                self.assertEqual(editor.root.orientation, orientation)
                moved_group = editor._find_item_group(source_item)
                self.assertEqual(moved_group.items, [source_item])
                self.assertEqual(
                    editor.root.children[0].id == moved_group.id,
                    new_group_first,
                )

    def test_keyboard_group_move_restores_focus_at_each_target(self):
        self.workbench.addRegionGroupItem("editor", "main", "", "Notes")
        notes_id = next(
            item_id for item_id, item in self.workbench._layouts["editor"].items.items()
            if item.title == "Notes"
        )
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self.workbench.splitEditorGroup("main", notes_id, "main", "vertical", False)
        QTest.qWait(60)

        QTest.keyClick(self.window, Qt.Key_1, Qt.ControlModifier)
        QTest.qWait(50)
        welcome = self._item("dock-tab-editor-welcome").property("focusItem")
        self.assertTrue(welcome.hasActiveFocus())
        QTest.keyClick(self.window, Qt.Key_Right, Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier)
        QTest.qWait(80)

        editor = self.workbench._layouts["editor"]
        readme_group = editor._find_item_group("readme")
        self.assertIn("welcome", readme_group.items)
        self.assertEqual(readme_group.active_item, "welcome")
        self.assertTrue(self._item("dock-tab-editor-welcome").property("focusItem").hasActiveFocus())

        QTest.keyClick(self.window, Qt.Key_Left, Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier)
        QTest.qWait(80)
        notes_group = editor._find_item_group(notes_id)
        self.assertIn("welcome", notes_group.items)
        self.assertEqual(notes_group.active_item, "welcome")
        self.assertTrue(self._item("dock-tab-editor-welcome").property("focusItem").hasActiveFocus())

    def test_keyboard_group_picker_moves_focused_tab_to_chosen_group(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        target_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(60)

        QTest.keyClick(self.window, Qt.Key_1, Qt.ControlModifier)
        QTest.qWait(40)
        self.assertTrue(self._item("dock-tab-editor-welcome").property("focusItem").hasActiveFocus())
        QTest.keyClick(
            self.window,
            Qt.Key_G,
            Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier,
        )
        QTest.qWait(50)

        menu = self.window.findChild(QObject, "keyboard-move-to-group-menu")
        self.assertIsNotNone(menu)
        self.assertTrue(menu.property("visible"))
        target_action = self._item("keyboard-move-to-group-editor-" + target_group.id)
        for _ in range(12):
            if target_action.hasActiveFocus():
                break
            QTest.keyClick(self.window, Qt.Key_Down)
            QTest.qWait(15)
        self.assertTrue(target_action.hasActiveFocus())
        target_accessible = QAccessible.queryAccessibleInterface(target_action)
        self.assertIn("Move focused tab to editor", target_accessible.text(QAccessible.Text.Name))
        QTest.keyClick(self.window, Qt.Key_Return)
        QTest.qWait(80)

        editor = self.workbench._layouts["editor"]
        target_group = editor._find_group(target_group.id)
        self.assertIsInstance(editor.root, GroupNode)
        self.assertEqual(editor.root.items, ["readme", "welcome"])
        self.assertIn("welcome", target_group.items)
        self.assertEqual(target_group.active_item, "welcome")
        self.assertTrue(self._item("dock-tab-editor-welcome").property("focusItem").hasActiveFocus())

    def test_keyboard_group_picker_rejects_undersized_destination_without_mutation(self):
        self.window.resize(1800, self.window.height())
        descriptor = {
            "id": "wide-keyboard-view",
            "title": "Wide Keyboard View",
            "min_width": 900,
            "min_height": 120,
            "allowed_targets": ["editor"],
        }
        self.assertTrue(self.workbench.addDockItemFromJson("editor", "main", json.dumps(descriptor)))
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        target_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(70)
        QTest.keyClick(self.window, Qt.Key_1, Qt.ControlModifier)
        QTest.qWait(40)
        self.assertTrue(
            self._item("dock-tab-editor-wide-keyboard-view").property("focusItem").hasActiveFocus()
        )
        before = self.workbench.serializeLayout()

        QTest.keyClick(
            self.window,
            Qt.Key_G,
            Qt.ControlModifier | Qt.AltModifier | Qt.ShiftModifier,
        )
        QTest.qWait(50)
        menu = self.window.findChild(QObject, "keyboard-move-to-group-menu")
        self.assertTrue(menu.property("visible"))
        target_action_name = "keyboard-move-to-group-editor-" + target_group.id
        target_action = next(
            (item for item in self._visual_items() if item.objectName() == target_action_name),
            None,
        )
        self.assertIsNotNone(
            target_action,
            [item.objectName() for item in self._visual_items()
             if item.objectName().startswith("keyboard-move-to-group-")],
        )
        for _ in range(12):
            if target_action.hasActiveFocus():
                break
            QTest.keyClick(self.window, Qt.Key_Down)
            QTest.qWait(15)
        self.assertTrue(target_action.hasActiveFocus())
        QTest.keyClick(self.window, Qt.Key_Return)
        QTest.qWait(70)

        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertIn("wide-keyboard-view", self.workbench._layouts["editor"]._find_group("main").items)
        feedback = QAccessible.queryAccessibleInterface(self._item("dock-feedback-label"))
        self.assertEqual(feedback.role(), QAccessible.Role.AlertMessage)
        self.assertIn("rejected", feedback.text(QAccessible.Text.Name))

    def test_preview_tab_replacement_promotion_and_pin_controls(self):
        # The toolbar's controls extend past the default offscreen width.
        self.window.resize(1600, self.window.height())
        QTest.qWait(40)

        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        click(self._item("open-preview-button"))
        first_preview = next(item for item in self.workbench._layouts["editor"].items if item.startswith("preview-"))
        click(self._item("open-preview-button"))
        previews = [item_id for item_id, item in self.workbench._layouts["editor"].items.items() if item.preview]
        self.assertEqual(len(previews), 1)
        self.assertNotEqual(previews[0], first_preview)
        self.assertNotIn(first_preview, self.workbench._layouts["editor"].items)

        promote = self._item("promote-tab-editor-" + previews[0])
        click(promote)
        self.assertFalse(self.workbench._layouts["editor"].items[previews[0]].preview)

        pin = self._item("pin-tab-editor-" + previews[0])
        click(pin)
        group = self.workbench._layouts["editor"]._find_item_group(previews[0])
        self.assertTrue(self.workbench._layouts["editor"].items[previews[0]].pinned)
        self.assertTrue(self.workbench._layouts["editor"].items[group.items[0]].pinned)

    def test_tab_context_menu_closes_other_tabs(self):
        readme = self._item("dock-tab-editor-readme")
        position = readme.mapToScene(QPointF(readme.width() / 2, readme.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        close_others = self._item("close-other-tabs-editor-readme")
        position = close_others.mapToScene(QPointF(close_others.width() / 2, close_others.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual([row["itemId"] for row in self.workbench.tabRows("editor")], ["readme"])

    def test_tab_context_menu_closes_split_group(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(60)
        readme = self._item("dock-tab-editor-readme")
        position = readme.mapToScene(QPointF(readme.width() / 2, readme.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        close_group = self._item("close-tab-group-editor-" + readme_group.id)
        position = close_group.mapToScene(QPointF(close_group.width() / 2, close_group.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        layout = self.workbench._layouts["editor"]
        layout.validate()
        self.assertNotIn("readme", layout.items)
        self.assertIn("welcome", layout.items)
        self.assertEqual(layout.root.id, "main")

    def test_group_context_menu_moves_all_tabs_to_another_region(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.workbench.addRegionGroupItem("editor", readme_group.id, "", "Notes")
        self.workbench.selectRegionGroupItem("editor", readme_group.id, "readme")
        QTest.qWait(60)

        readme = self._item("dock-tab-editor-readme")
        position = readme.mapToScene(QPointF(readme.width() / 2, readme.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        move_group = self._item("move-group-to-panel-editor-" + readme_group.id)
        position = move_group.mapToScene(QPointF(move_group.width() / 2, move_group.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(60)

        editor = self.workbench._layouts["editor"]
        panel = self.workbench._layouts["panel"]
        self.assertIn("welcome", editor.items)
        self.assertNotIn("readme", editor.items)
        self.assertNotIn("Notes", [item.title for item in editor.items.values()])
        moved_group = panel._find_item_group("readme")
        self.assertEqual(moved_group.items, ["readme", next(
            item_id for item_id, item in panel.items.items() if item.title == "Notes"
        )])
        self.assertEqual(moved_group.active_item, "readme")
        self.assertIsInstance(panel.root, SplitNode)

    def test_group_drag_handle_moves_whole_group_to_another_region(self):
        self.workbench.setPanelAlignment("justify")
        self.workbench.setPanelExtent("height", 260)
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.workbench.addRegionGroupItem("editor", readme_group.id, "", "Notes")
        self.workbench.selectRegionGroupItem("editor", readme_group.id, "readme")
        QTest.qWait(60)

        source = self._item("drag-group-editor-" + readme_group.id)
        target = self._item("region-panel")
        self._drag(source, target)

        editor = self.workbench._layouts["editor"]
        panel = self.workbench._layouts["panel"]
        self.assertIn("welcome", editor.items)
        self.assertNotIn("readme", editor.items)
        self.assertEqual(self.workbench._layouts["editor"].root.id, "main")
        moved_group = panel._find_item_group("readme")
        self.assertEqual(len(moved_group.items), 2)
        self.assertEqual(moved_group.active_item, "readme")

    def test_group_drag_outside_window_detaches_and_dock_back_redocks(self):
        self.window.resize(1600, 900)
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        source_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(60)
        before = self.workbench.serializeLayout()
        handle = self._item("drag-group-editor-" + source_group.id)
        start = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2))
        end = QPointF(self.window.width() + 120, self.window.height() / 2)
        QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        QCoreApplication.sendEvent(
            self.window,
            QMouseEvent(QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier),
        )
        QTest.qWait(30)
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(100)

        floating = json.loads(self.workbench.floatingGroupsJson)
        self.assertEqual(len(floating), 1)
        floating_id = floating[0]["id"]
        self.assertNotIn("readme", self.workbench._layouts["editor"].items)
        float_window = next(
            item for item in QGuiApplication.topLevelWindows()
            if item.objectName() == "floating-window-" + floating_id
        )
        self.assertTrue(float_window.isVisible())
        dock_back = float_window.findChild(QQuickItem, "dock-back-floating-" + floating_id)
        self.assertIsNotNone(dock_back)
        position = dock_back.mapToScene(QPointF(dock_back.width() / 2, dock_back.height() / 2))
        QTest.mouseClick(float_window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)

        self.assertEqual(json.loads(self.workbench.floatingGroupsJson), [])
        self.assertIn("readme", self.workbench._layouts["editor"].items)
        self.assertIsInstance(self.workbench._layouts["editor"].root, SplitNode)
        self.assertNotEqual(self.workbench.serializeLayout(), before)

        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        closed_float_id = self.workbench.detachRegionGroup("editor", readme_group.id, 80, 90)
        QTest.qWait(60)
        closed_window = next(
            item for item in QGuiApplication.topLevelWindows()
            if item.objectName() == "floating-window-" + closed_float_id
        )
        closed_window.close()
        QTest.qWait(60)
        self.assertEqual(json.loads(self.workbench.floatingGroupsJson), [])
        self.assertIn("readme", self.workbench._layouts["editor"].items)

    def test_restored_floating_group_creates_one_native_window_and_docks_back(self):
        floating_workbench = WorkbenchModel()
        floating_workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        source_group = floating_workbench._layouts["editor"]._find_item_group("readme")
        floating_id = floating_workbench.detachRegionGroup("editor", source_group.id, 100, 120)
        self.assertTrue(floating_id)
        saved = floating_workbench.serializeLayout()

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(saved))
        self._close_workbench()
        self._open_workbench(restored)
        QTest.qWait(80)
        windows = [
            item for item in QGuiApplication.topLevelWindows()
            if item.objectName() == "floating-window-" + floating_id
        ]
        self.assertEqual(len(windows), 1)
        dock_back = windows[0].findChild(QQuickItem, "dock-back-floating-" + floating_id)
        self.assertIsNotNone(dock_back)
        position = dock_back.mapToScene(QPointF(dock_back.width() / 2, dock_back.height() / 2))
        QTest.mouseClick(windows[0], Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)

        self.assertEqual(json.loads(restored.floatingGroupsJson), [])
        self.assertIn("readme", restored._layouts["editor"].items)
        self.assertFalse(any(
            item.objectName() == "floating-window-" + floating_id
            for item in QGuiApplication.topLevelWindows()
        ))

    def test_escape_cancels_whole_group_drag_without_mutation(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        source_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(60)
        before = self.workbench.serializeLayout()
        end = self._start_drag(
            self._item("drag-group-editor-" + source_group.id),
            self._item("region-panel"),
        )
        QTest.keyClick(self.window, Qt.Key_Escape)
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(40)

        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertIn("readme", self.workbench._layouts["editor"].items)
        self.assertNotIn("readme", self.workbench._layouts["panel"].items)
        self.assertEqual(self._item("dock-feedback-label").property("text"), "Drag cancelled")

    def test_group_drag_rejects_undersized_target_atomically(self):
        self.window.resize(1800, 900)
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        source_group = self.workbench._layouts["editor"]._find_item_group("readme")
        descriptor = {
            "id": "wide-group-view",
            "title": "Wide Group View",
            "min_width": 900,
            "min_height": 120,
            "allowed_targets": ["editor", "sidebar"],
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("editor", source_group.id, json.dumps(descriptor))
        )
        QTest.qWait(60)
        before = self.workbench.serializeLayout()

        self._drag(
            self._item("drag-group-editor-" + source_group.id),
            self._item("region-sidebar"),
        )

        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertIn("wide-group-view", self.workbench._layouts["editor"].items)
        self.assertNotIn("wide-group-view", self.workbench._layouts["sidebar"].items)
        self.assertIn("too small", self._item("dock-feedback-label").property("text"))

    def test_group_context_menu_resets_split_group_to_base_location(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(60)
        readme = self._item("dock-tab-editor-readme")
        position = readme.mapToScene(QPointF(readme.width() / 2, readme.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        reset_location = self._item("reset-group-location-editor-" + readme_group.id)
        position = reset_location.mapToScene(
            QPointF(reset_location.width() / 2, reset_location.height() / 2)
        )
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        editor = self.workbench._layouts["editor"]
        self.assertEqual(editor.root.id, "main")
        self.assertEqual(editor.root.items, ["welcome", "readme"])
        self.assertEqual(editor.root.active_item, "readme")

    def test_group_context_menu_equalizes_sibling_split_sizes(self):
        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.7, 0.3])
        self.workbench._emit_region_changed("editor")
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(50)

        readme = self._item("dock-tab-editor-readme")
        position = readme.mapToScene(QPointF(readme.width() / 2, readme.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)

        equalize = self._item("equalize-group-sizes-editor-" + readme_group.id)
        position = equalize.mapToScene(QPointF(equalize.width() / 2, equalize.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, [0.5, 0.5])

    def test_group_context_menu_locks_incoming_adds_and_unlocks(self):
        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        def open_context_menu(item_id="readme"):
            tab = self._item("dock-tab-editor-" + item_id)
            position = tab.mapToScene(QPointF(tab.width() / 2, tab.height() / 2))
            QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(60)

        open_context_menu("welcome")
        lock_action = self._item("toggle-lock-group-editor-main")
        self.assertEqual(lock_action.property("text"), "Lock Group")
        click(lock_action)

        self.assertTrue(self.workbench._layouts["editor"]._find_group("main").locked)
        self.assertTrue(self._item("dock-tab-editor-readme").property("groupLocked"))
        self.assertFalse(self.workbench.addRegionGroupItem("editor", "main", "", "Notes"))
        self.assertFalse(self.workbench.openCatalogView("editor", "main", "outline"))

        click(self._item("add-tab-editor-main"))
        self.assertFalse(self._item("add-new-tab-editor-main").isEnabled())
        self.assertFalse(self._item("catalog-view-editor-main-outline").isEnabled())
        beside_action = self._item("catalog-view-beside-main-outline")
        self.assertTrue(beside_action.isEnabled())
        click(beside_action)
        self.assertTrue(self.workbench._layouts["editor"]._find_group("main").locked)
        self.assertNotEqual(self.workbench._layouts["editor"]._find_item_group("outline").id, "main")

        open_context_menu("welcome")
        unlock_action = self._item("toggle-lock-group-editor-main")
        self.assertEqual(unlock_action.property("text"), "Unlock Group")
        self.assertTrue(QAccessible.queryAccessibleInterface(unlock_action).state().checked)
        click(unlock_action)
        self.assertFalse(self.workbench._layouts["editor"]._find_group("main").locked)
        self.assertTrue(self.workbench.openCatalogView("editor", "main", "outline"))

    def test_split_item_menu_shows_two_panes_and_routes_navigation_mode(self):
        self.assertTrue(self.workbench.selectItem("editor", "readme"))
        QTest.qWait(40)

        def click(item):
            position = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
            QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        def open_menu():
            tab = self._item("dock-tab-editor-readme")
            position = tab.mapToScene(QPointF(tab.width() / 2, tab.height() / 2))
            QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
            QTest.qWait(40)

        navigation = QSignalSpy(self.workbench.itemPaneNavigationRequested)
        open_menu()
        self.assertTrue(self._item("split-item-synchronized-editor-readme").isVisible())
        click(self._item("split-item-synchronized-editor-readme"))
        QTest.qWait(40)

        first = self._item("item-split-pane-editor-main-0")
        second = self._item("item-split-pane-editor-main-1")
        self.assertTrue(first.isVisible())
        self.assertTrue(second.isVisible())
        self.assertEqual(self.workbench._layouts["editor"].items["readme"].split_mode, "synchronized")
        first.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Down)
        self.assertEqual(navigation.at(0), ["editor", "readme", -1, "down", "synchronized"])

        open_menu()
        click(self._item("split-item-independent-editor-readme"))
        second.forceActiveFocus()
        QTest.keyClick(self.window, Qt.Key_Up)
        self.assertEqual(navigation.at(1), ["editor", "readme", 1, "up", "independent"])

        open_menu()
        click(self._item("split-item-single-editor-readme"))
        self.assertFalse(first.isVisible())
        self.assertFalse(second.isVisible())
        self.assertEqual(self.workbench._layouts["editor"].items["readme"].split_mode, "none")

    def test_tab_drag_rejects_locked_group_target_with_feedback(self):
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        source_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertTrue(self.workbench.setRegionGroupLocked("editor", "main", True))
        QTest.qWait(60)
        before = self.workbench.serializeLayout()

        self._drag(
            self._item("dock-tab-editor-readme"),
            self._item("editor-group-main"),
        )

        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertEqual(self.workbench._layouts["editor"]._find_item_group("readme").id, source_group.id)
        self.assertIn("locked", self._item("dock-feedback-label").property("text"))

    def test_group_context_menu_maximizes_and_restores_split_dimensions(self):
        self.window.resize(1800, self.window.height())
        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.7, 0.3])
        self.workbench._emit_region_changed("editor")
        target_group = self.workbench._layouts["editor"]._find_item_group("readme")
        QTest.qWait(80)
        target_item = self._item("editor-group-" + target_group.id)
        source_item = self._item("editor-group-main")
        target_width_before = target_item.width()
        saved = self.workbench.serializeLayout()
        split_sizes = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)

        tab = self._item("dock-tab-editor-readme")
        position = tab.mapToScene(QPointF(tab.width() / 2, tab.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        maximize = self._item("toggle-maximize-group-editor-" + target_group.id)
        position = maximize.mapToScene(QPointF(maximize.width() / 2, maximize.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)

        self.assertEqual(self.workbench.maximizedEditorGroupId, target_group.id)
        self.assertTrue(target_item.isVisible())
        self.assertFalse(source_item.isVisible())
        target_accessible = QAccessible.queryAccessibleInterface(target_item)
        self.assertEqual(target_accessible.text(QAccessible.Text.Description), "Maximized editor group")
        self.assertTrue(self._item("region-sidebar").isVisible())
        self.assertTrue(self._item("region-panel").isVisible())
        self.assertGreater(target_item.width(), target_width_before)
        self.assertEqual(self.workbench.serializeLayout(), saved)

        position = tab.mapToScene(QPointF(tab.width() / 2, tab.height() / 2))
        QTest.mouseClick(self.window, Qt.RightButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        restore = self._item("toggle-maximize-group-editor-" + target_group.id)
        restore_accessible = QAccessible.queryAccessibleInterface(restore)
        self.assertTrue(restore_accessible.state().checked)
        position = restore.mapToScene(QPointF(restore.width() / 2, restore.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(100)

        self.assertEqual(self.workbench.maximizedEditorGroupId, "")
        self.assertTrue(source_item.isVisible())
        self.assertAlmostEqual(target_item.width(), target_width_before, delta=5)
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, split_sizes)
        self.assertEqual(self.workbench.serializeLayout(), saved)

    def test_primary_sidebar_moves_around_center_opposite_secondary(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setRegionVisible("secondary", True)
        workbench.setRegionSize("sidebar", 310)
        workbench.setRegionSize("secondary", 340)
        self._open_workbench(workbench)
        self.window.resize(2100, self.window.height())
        QTest.qWait(50)

        def x_position(name):
            return self._item("region-" + name).mapToScene(QPointF(0, 0)).x()

        def activate_control(object_name, value):
            control = self._item(object_name)
            index = control.property("model").index(value)
            control.setProperty("currentIndex", index)
            control.activated.emit(index)
            QTest.qWait(50)

        activate_control("sidebar-position-control", "right")
        self.assertLess(x_position("secondary"), x_position("editor"))
        self.assertLess(x_position("editor"), x_position("sidebar"))
        self.assertEqual(workbench.sidebarWidth, 310)
        self.assertEqual(workbench.secondaryWidth, 340)

        activate_control("activity-bar-position-control", "right")
        activity_x = self._item("activity-bar-right").mapToScene(QPointF(0, 0)).x()
        self.assertGreater(activity_x, x_position("sidebar"))

        activate_control("sidebar-position-control", "left")
        self.assertLess(x_position("sidebar"), x_position("editor"))
        self.assertLess(x_position("editor"), x_position("secondary"))
        self.assertGreater(self._item("activity-bar-right").mapToScene(QPointF(0, 0)).x(),
                           x_position("secondary"))
        self.assertEqual(workbench.sidebarWidth, 310)
        self.assertEqual(workbench.secondaryWidth, 340)
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(workbench.serializeLayout()))
        self.assertEqual(restored.sidebarPosition, "left")
        self.assertEqual(restored.activityBarPosition, "right")
        self.assertEqual(restored.sidebarWidth, 310)
        self.assertEqual(restored.secondaryWidth, 340)

    def test_panel_position_control_reflows_preserving_panel_dimensions(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setPanelExtent("width", 410)
        workbench.setPanelExtent("height", 260)
        self._open_workbench(workbench)

        def region(name):
            return self._item("region-" + name)

        position_control = self._item("panel-position-control")

        def activate_position(position):
            index = position_control.property("model").index(position)
            position_control.setProperty("currentIndex", index)
            position_control.activated.emit(index)
            QTest.qWait(40)

        activate_position("left")
        self.assertLess(region("panel").mapToScene(QPointF(0, 0)).x(), region("editor").mapToScene(QPointF(0, 0)).x())
        self.assertAlmostEqual(region("panel").width(), 410, delta=2)

        activate_position("right")
        self.assertLess(region("editor").mapToScene(QPointF(0, 0)).x(), region("panel").mapToScene(QPointF(0, 0)).x())

        activate_position("top")
        self.assertLess(region("panel").mapToScene(QPointF(0, 0)).y(), region("editor").mapToScene(QPointF(0, 0)).y())
        self.assertAlmostEqual(region("panel").height(), 260, delta=2)

        activate_position("bottom")
        self.assertLess(region("editor").mapToScene(QPointF(0, 0)).y(), region("panel").mapToScene(QPointF(0, 0)).y())
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(workbench.serializeLayout()))
        self.assertEqual(restored.panelPosition, "bottom")
        self.assertEqual(restored.panelWidth, 410)
        self.assertEqual(restored.panelHeight, 260)

    def test_panel_maximize_hides_editor_and_restores_panel_extent(self):
        workbench = self.workbench
        workbench.setPanelExtent("height", 260)
        self._close_workbench()
        self._open_workbench(workbench)
        self.window.resize(2000, self.window.height())
        QTest.qWait(40)
        editor = self._item("region-editor")
        panel = self._item("region-panel")
        original_height = panel.height()
        self.assertTrue(editor.isVisible())

        maximize = self._item("toggle-panel-maximize-button")
        position = maximize.mapToScene(QPointF(maximize.width() / 2, maximize.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(50)
        self.assertFalse(editor.isVisible())
        self.assertTrue(panel.isVisible())
        self.assertGreater(panel.height(), original_height)

        restore = self._item("toggle-panel-maximize-button")
        position = restore.mapToScene(QPointF(restore.width() / 2, restore.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(50)
        self.assertTrue(editor.isVisible())
        self.assertAlmostEqual(panel.height(), original_height, delta=2)

    def test_panel_maximize_toolbar_preserves_editor_and_panel_state_at_all_positions(self):
        for position_name in ("bottom", "top", "left", "right"):
            with self.subTest(position=position_name):
                self._close_workbench()
                workbench = WorkbenchModel()
                workbench.setPanelExtent("width", 410)
                workbench.setPanelExtent("height", 260)
                workbench.setPanelPosition(position_name)
                workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
                self._open_workbench(workbench)
                self.window.resize(2200, 1200)
                QTest.qWait(70)
                panel = self._item("region-panel")
                editor = self._item("region-editor")
                original_extent = panel.height() if position_name in ("top", "bottom") else panel.width()
                saved = workbench.serializeLayout()
                before_data = json.loads(saved)

                button = self._item("toggle-panel-maximize-button")
                point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2))
                QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
                QTest.qWait(60)

                self.assertTrue(workbench.panelMaximized)
                self.assertFalse(editor.isVisible())
                self.assertTrue(panel.isVisible())
                extent = panel.height() if position_name in ("top", "bottom") else panel.width()
                self.assertGreater(extent, original_extent)
                during = json.loads(workbench.serializeLayout())
                self.assertTrue(during["panel_maximized"])
                during["panel_maximized"] = before_data["panel_maximized"]
                self.assertEqual(during, before_data)

                restore = self._item("toggle-panel-maximize-button")
                point = restore.mapToScene(QPointF(restore.width() / 2, restore.height() / 2))
                QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, point.toPoint())
                QTest.qWait(60)
                self.assertFalse(workbench.panelMaximized)
                self.assertTrue(editor.isVisible())
                self.assertAlmostEqual(
                    panel.height() if position_name in ("top", "bottom") else panel.width(),
                    original_extent,
                    delta=3,
                )
                self.assertEqual(workbench.serializeLayout(), saved)

    def test_status_bar_stays_outside_docked_and_maximized_panel(self):
        status = self._item("status-bar")
        self.assertEqual(status.height(), 24)
        before = self.workbench.serializeLayout()
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "search", "status-bar"))
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.workbench.setPanelMaximized(True)
        QTest.qWait(40)
        self.assertTrue(status.isVisible())
        self.assertEqual(status.height(), 24)
        self.assertGreater(status.mapToScene(QPointF(0, 0)).y(), self._item("region-panel").mapToScene(QPointF(0, 0)).y())

    def test_panel_alignment_applies_only_at_bottom(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setPanelPosition("bottom")
        workbench.setPanelAlignment("center")
        self._open_workbench(workbench)

        def content():
            return self._item("dock-content-panel-main")

        alignment_control = self._item("panel-alignment-control")

        def activate_alignment(alignment):
            index = alignment_control.property("model").index(alignment)
            alignment_control.setProperty("currentIndex", index)
            alignment_control.activated.emit(index)
            QTest.qWait(30)

        centered = content()
        self.assertAlmostEqual(centered.width(), 0.7 * self._item("panel-group-main").width(), delta=2)
        self.assertGreater(centered.x(), 0)

        activate_alignment("justify")
        self.assertAlmostEqual(content().width(), self._item("panel-group-main").width(), delta=2)
        self.assertEqual(content().x(), 0)

        activate_alignment("left")
        self.assertEqual(content().x(), 0)
        activate_alignment("right")
        self.assertAlmostEqual(
            content().x() + content().width(), self._item("panel-group-main").width(), delta=2
        )

        workbench.setPanelPosition("left")
        QTest.qWait(40)
        self.assertFalse(alignment_control.isVisible())
        self.assertEqual(content().x(), 0)
        self.assertEqual(content().width(), self._item("panel-group-main").width())
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(workbench.serializeLayout()))
        self.assertEqual(restored.panelPosition, "left")
        self.assertEqual(restored.panelAlignment, "right")

    def test_editor_tab_docks_at_all_four_edges(self):
        for edge, point, orientation, new_first in (
            ("left", (0.05, 0.5), "horizontal", True),
            ("right", (0.95, 0.5), "horizontal", False),
            ("top", (0.5, 0.05), "vertical", True),
            ("bottom", (0.5, 0.95), "vertical", False),
        ):
            with self.subTest(edge=edge):
                self._close_workbench()
                self._open_workbench()
                target_group = self._item("editor-group-main")
                target_area = target_group.property("dockDropArea")
                end = self._start_drag(
                    self._item("dock-tab-editor-readme"),
                    target_area,
                    x_fraction=point[0],
                    y_fraction=point[1],
                )
                QTest.qWait(30)
                preview = self._item("split-preview-{}-editor-main".format(edge))
                self.assertTrue(preview.isVisible(), "the {} split preview should be allowed".format(edge))
                QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
                QTest.qWait(40)
                root = self.workbench._layouts["editor"].root
                self.assertEqual(root.orientation, orientation)
                self.assertEqual("readme" in root.children[0].items, new_first)
                self.workbench._layouts["editor"].validate()

    def test_sidebar_and_panel_groups_split_at_edges(self):
        cases = (
            ("sidebar", "search", "left", (0.05, 0.5), "horizontal", True),
            ("sidebar", "search", "top", (0.5, 0.05), "vertical", True),
            ("sidebar", "search", "right", (0.95, 0.5), "horizontal", False),
            ("sidebar", "search", "bottom", (0.5, 0.95), "vertical", False),
            ("panel", "terminal", "left", (0.05, 0.5), "horizontal", True),
            ("panel", "terminal", "top", (0.5, 0.05), "vertical", True),
            ("panel", "terminal", "right", (0.95, 0.5), "horizontal", False),
            ("panel", "terminal", "bottom", (0.5, 0.95), "vertical", False),
        )
        for region, item_id, edge, point, orientation, new_first in cases:
            with self.subTest(region=region, edge=edge):
                self._close_workbench()
                workbench = WorkbenchModel()
                if region == "sidebar" and orientation == "horizontal":
                    workbench.setRegionSize("sidebar", 400)
                if region == "panel" and orientation == "vertical":
                    workbench.setPanelExtent("height", 300)
                self._open_workbench(workbench)
                self._drag(
                    self._item("dock-tab-{}-{}".format(region, item_id)),
                    self._item("{}-group-main".format(region)),
                    x_fraction=point[0],
                    y_fraction=point[1],
                    drop_area=True,
                )
                root = self.workbench._layouts[region].root
                self.assertEqual(root.orientation, orientation)
                self.assertEqual(item_id in root.children[0].items, new_first)

    def test_editor_splitter_stops_at_item_minimums(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self._open_workbench(workbench)

        split_handle = next(
            item for item in self._visual_items()
            if "Rectangle" in item.metaObject().className()
            and 0 < item.width() <= 6
            and 400 < item.height() < 600
        )
        start = split_handle.mapToScene(QPointF(split_handle.width() / 2, split_handle.height() / 2))
        end = QPointF(start.x() - 400, start.y())
        QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        QCoreApplication.sendEvent(
            self.window,
            QMouseEvent(QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier),
        )
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(40)

        editor_groups = {
            item.objectName(): item
            for item in self._visual_items()
            if item.objectName().startswith("editor-group-")
        }
        self.assertGreaterEqual(editor_groups["editor-group-main"].width(), 320)
        self.assertGreaterEqual(self.workbench._layouts["editor"].root.sizes[0], 0.32)

    def test_layout_recovers_after_temporary_undersized_window(self):
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        QTest.qWait(60)
        before = self.workbench.serializeLayout()
        original_size = (self.window.width(), self.window.height())
        minimum_width = self.window.minimumWidth()
        minimum_height = self.window.minimumHeight()
        editor_tree = json.loads(self.workbench.editorTreeJson)
        panel_tree = json.loads(self.workbench.panelTreeJson)
        sidebar_tree = json.loads(self.workbench.sidebarTreeJson)
        secondary_tree = json.loads(self.workbench.secondaryTreeJson)
        expected_center_width = max(
            editor_tree["minimumWidth"], panel_tree["minimumWidth"] / 0.7
        )
        expected_center_height = editor_tree["minimumHeight"] + panel_tree["minimumHeight"] + 32
        expected_minimum_width = (
            48 + self.workbench.sidebarMinimumWidth + self.workbench.secondaryMinimumWidth
            + 6 + expected_center_width
        )
        expected_minimum_height = max(
            480, sidebar_tree["minimumHeight"], secondary_tree["minimumHeight"], expected_center_height
        )

        self.window.resize(320, 260)
        QTest.qWait(60)
        editor_groups = {
            item.objectName(): item
            for item in self._visual_items()
            if item.objectName().startswith("editor-group-")
        }
        self.assertGreaterEqual(minimum_width + 1, expected_minimum_width)
        self.assertGreaterEqual(minimum_height + 1, expected_minimum_height)
        self.assertGreaterEqual(editor_groups["editor-group-main"].width(), 320)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertGreaterEqual(editor_groups["editor-group-" + readme_group.id].width(), 280)
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.window.resize(*original_size)
        QTest.qWait(60)
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertGreater(self._item("region-editor").width(), 600)

    def test_full_screen_round_trip_preserves_workbench_layout(self):
        self.window.resize(1800, 900)
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        QTest.qWait(50)
        before = self.workbench.serializeLayout()
        full_screen = self._item("toggle-full-screen-button")
        position = full_screen.mapToScene(QPointF(full_screen.width() / 2, full_screen.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)
        self.assertEqual(self.window.visibility(), QWindow.Visibility.FullScreen)
        self.assertEqual(self.workbench.serializeLayout(), before)

        full_screen = self._item("toggle-full-screen-button")
        position = full_screen.mapToScene(QPointF(full_screen.width() / 2, full_screen.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)
        self.assertEqual(self.window.visibility(), QWindow.Visibility.Windowed)
        self.assertEqual(self.workbench.serializeLayout(), before)

    def test_centered_editor_layout_constrains_content_without_resizing_docks(self):
        self.window.resize(2600, self.window.height())
        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.65, 0.35])
        self.workbench._emit_region_changed("editor")
        QTest.qWait(70)
        group = self._item("editor-group-main")
        content = self._item("dock-content-editor-main")
        split_sizes = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)
        before = self.workbench.serializeLayout()
        group_width = group.width()
        sidebar_width = self.workbench.sidebarWidth
        panel_height = self.workbench.panelHeight

        toggle = self._item("centered-editor-layout-button")
        self.assertEqual(group.property("centeredMotionDuration"), 180)
        position = toggle.mapToScene(QPointF(toggle.width() / 2, toggle.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(240)

        self.assertTrue(self.workbench.centeredEditorLayout)
        self.assertEqual(group.width(), group_width)
        self.assertEqual(content.width(), min(group_width, self.window.property("centeredEditorMaxWidth")))
        self.assertAlmostEqual(content.x() + content.width() / 2, group.width() / 2, delta=1)
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, split_sizes)
        self.assertEqual(self.workbench.sidebarWidth, sidebar_width)
        self.assertEqual(self.workbench.panelHeight, panel_height)
        self.assertEqual(self.workbench.serializeLayout(), before)

        position = toggle.mapToScene(QPointF(toggle.width() / 2, toggle.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(240)
        self.assertFalse(self.workbench.centeredEditorLayout)
        self.assertEqual(content.width(), group.width())
        self.assertEqual(self.workbench.serializeLayout(), before)

    def test_compact_mode_reduces_control_spacing_without_changing_layout_state(self):
        self.window.resize(2000, self.window.height())
        self.workbench.setRegionVisible("secondary", True)
        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        QTest.qWait(60)
        before = self.workbench.serializeLayout()
        normal_tab_height = self._item("dock-tab-editor-welcome").height()
        normal_strip_height = self._item("tab-strip-editor-main").height()
        normal_activity_height = self._item("activity-left-explorer").height()
        normal_status_height = self._item("status-bar").height()
        split_sizes = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)

        self.workbench.setCompactMode(True)
        QTest.qWait(50)
        self.assertLess(self._item("dock-tab-editor-welcome").height(), normal_tab_height)
        self.assertLess(self._item("tab-strip-editor-main").height(), normal_strip_height)
        self.assertLess(self._item("activity-left-explorer").height(), normal_activity_height)
        self.assertLess(self._item("status-bar").height(), normal_status_height)
        self.assertTrue(QAccessible.queryAccessibleInterface(
            self._item("compact-mode-toggle-button")
        ).state().checked)
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, split_sizes)
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.workbench.setCompactMode(False)
        QTest.qWait(50)
        self.assertEqual(self._item("tab-strip-editor-main").height(), normal_strip_height)
        self.assertEqual(self.workbench.serializeLayout(), before)

    def test_system_reduced_motion_disables_centered_layout_animation(self):
        self._close_workbench()
        self._open_workbench(reduced_motion=True)
        self.window.resize(2200, self.window.height())
        QTest.qWait(50)

        group = self._item("editor-group-main")
        content = self._item("dock-content-editor-main")
        self.assertEqual(group.property("centeredMotionDuration"), 0)
        self.workbench.setCenteredEditorLayout(True)
        QTest.qWait(20)
        content = self._item("dock-content-editor-main")
        self.assertEqual(content.width(), self.window.property("centeredEditorMaxWidth"))

    def test_focus_mode_hides_chrome_and_restores_exact_layout(self):
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setPanelMaximized(True)
        saved = self.workbench.serializeLayout()
        QTest.qWait(40)

        self.workbench.setFocusMode(True)
        QTest.qWait(80)
        self.assertTrue(self._item("region-editor").isVisible())
        for region in ("sidebar", "secondary", "panel"):
            self.assertFalse(
                any(item.objectName() == "region-" + region and item.isVisible()
                    for item in self._visual_items())
            )
        self.assertFalse(self._item("status-bar").isVisible())
        self.assertTrue(self._item("focus-mode-exit-button").isVisible())
        self.assertEqual(self.workbench.serializeLayout(), saved)

        exit_button = self._item("focus-mode-exit-button")
        position = exit_button.mapToScene(QPointF(exit_button.width() / 2, exit_button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(80)
        self.assertFalse(self._item("focus-mode-exit-button").isVisible())
        self.assertTrue(self._item("region-sidebar").isVisible())
        self.assertTrue(self._item("region-secondary").isVisible())
        self.assertTrue(self._item("region-panel").isVisible())
        self.assertEqual(self.workbench.serializeLayout(), saved)

        QTest.keyClick(self.window, Qt.Key_Z, Qt.ControlModifier | Qt.AltModifier)
        QTest.qWait(50)
        self.assertTrue(self._item("focus-mode-exit-button").isVisible())
        QTest.keyClick(self.window, Qt.Key_Z, Qt.ControlModifier | Qt.AltModifier)
        QTest.qWait(50)
        self.assertFalse(self._item("focus-mode-exit-button").isVisible())
        self.assertEqual(self.workbench.serializeLayout(), saved)

    def test_reset_layout_dialog_confirms_or_cancels_without_partial_reset(self):
        self.window.resize(2400, self.window.height())
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setSidebarPosition("right")
        self.workbench.setPanelPosition("left")
        self.workbench.openCatalogView("secondary", "main", "outline")
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        QTest.qWait(50)
        before = self.workbench.serializeLayout()
        default = WorkbenchModel().serializeLayout()

        reset_button = self._item("reset-layout-button")
        position = reset_button.mapToScene(QPointF(reset_button.width() / 2, reset_button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        reset_dialog = self.window.findChild(QObject, "reset-layout-dialog")
        self.assertIsNotNone(reset_dialog)
        self.assertTrue(reset_dialog.property("visible"))
        cancel = self._item("cancel-layout-reset")
        position = cancel.mapToScene(QPointF(cancel.width() / 2, cancel.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual(self.workbench.serializeLayout(), before)

        reset_button = self._item("reset-layout-button")
        position = reset_button.mapToScene(QPointF(reset_button.width() / 2, reset_button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        confirm = self._item("confirm-layout-reset")
        position = confirm.mapToScene(QPointF(confirm.width() / 2, confirm.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(60)
        self.assertEqual(self.workbench.serializeLayout(), default)

    def test_named_layout_presets_save_restore_and_delete_from_qml(self):
        self.window.resize(2600, self.window.height())
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setPanelPosition("left")
        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        QTest.qWait(50)
        saved = self.workbench.serializeLayout()

        manage = self._item("manage-layout-presets-button")
        position = manage.mapToScene(QPointF(manage.width() / 2, manage.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        name_field = self._item("layout-preset-name-field")
        name_field.setProperty("text", "Studio")
        click = self._item("save-layout-preset-button")
        position = click.mapToScene(QPointF(click.width() / 2, click.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertIn({"name": "Studio"}, json.loads(self.presets.presetsJson))

        self.workbench.setPanelPosition("right")
        restore = self._item("restore-layout-preset-Studio")
        position = restore.mapToScene(QPointF(restore.width() / 2, restore.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(60)
        self.assertEqual(self.workbench.serializeLayout(), saved)

        manage = self._item("manage-layout-presets-button")
        position = manage.mapToScene(QPointF(manage.width() / 2, manage.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        delete = self._item("delete-layout-preset-Studio")
        position = delete.mapToScene(QPointF(delete.width() / 2, delete.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(40)
        self.assertEqual(json.loads(self.presets.presetsJson), [])

    def test_nested_splitters_resize_and_persist_independently(self):
        self.workbench.addRegionGroupItem("editor", "main", "", "Notes")
        notes_id = next(
            item_id for item_id, item in self.workbench._layouts["editor"].items.items()
            if item.title == "Notes"
        )
        outer_split = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        inner_split = self.workbench.splitEditorGroup("main", notes_id, "main", "vertical", False)
        QTest.qWait(60)

        def find_handle(split_id, orientation):
            split = self._item("split-editor-" + split_id)
            for item in self._visual_items():
                if "Rectangle" not in item.metaObject().className() or not item.isVisible():
                    continue
                is_handle = (
                    item.height() <= 8 and item.width() > 100
                    if orientation == "vertical"
                    else item.width() <= 8 and item.height() > 100
                )
                if not is_handle:
                    continue
                local = split.mapFromItem(item, QPointF(item.width() / 2, item.height() / 2))
                if 0 <= local.x() <= split.width() and 0 <= local.y() <= split.height():
                    return item
            self.fail("No {} splitter handle found for {}".format(orientation, split_id))

        def drag_handle(handle, dx, dy):
            start = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2))
            end = start + QPointF(dx, dy)
            QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
            QCoreApplication.sendEvent(
                self.window,
                QMouseEvent(QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier),
            )
            QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
            QTest.qWait(50)

        inner_before = list(self.workbench._layouts["editor"]._find_split(inner_split).sizes)
        drag_handle(find_handle(inner_split, "vertical"), 0, 30)
        inner_after = list(self.workbench._layouts["editor"]._find_split(inner_split).sizes)
        self.assertNotEqual(inner_after, inner_before)
        self.assertAlmostEqual(sum(inner_after), 1.0)

        outer_before = list(self.workbench._layouts["editor"]._find_split(outer_split).sizes)
        drag_handle(find_handle(outer_split, "horizontal"), -30, 0)
        outer_after = list(self.workbench._layouts["editor"]._find_split(outer_split).sizes)
        self.assertNotEqual(outer_after, outer_before)
        self.assertAlmostEqual(sum(outer_after), 1.0)

        saved = self.workbench.serializeLayout()
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(saved))
        self.assertEqual(restored._layouts["editor"]._find_split(inner_split).sizes, inner_after)
        self.assertEqual(restored._layouts["editor"]._find_split(outer_split).sizes, outer_after)

    def test_outer_and_panel_splitters_resize_with_pointer_and_accessible_feedback(self):
        self.window.resize(2100, 1000)
        self.workbench.setRegionVisible("secondary", True)
        QTest.qWait(80)

        def drag(handle, dx, dy):
            start = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2))
            end = start + QPointF(dx, dy)
            QTest.mousePress(self.window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
            QCoreApplication.sendEvent(
                self.window,
                QMouseEvent(QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier),
            )
            QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
            QTest.qWait(60)

        def handle_near(region, edge):
            pane = self._item("region-" + region)
            point = pane.mapToScene(QPointF(
                0 if edge == "left" else pane.width(), pane.height() / 2
            ))
            handles = [item for item in self._visual_items()
                       if item.objectName() == "workbench-splitter-handle" and item.isVisible()]
            return min(
                handles,
                key=lambda item: abs(
                    item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).x() - point.x()
                ),
            )

        sidebar = self._item("region-sidebar")
        sidebar_width = sidebar.width()
        drag(handle_near("sidebar", "right"), 35, 0)
        self.assertGreater(abs(sidebar.width() - sidebar_width), 15)
        self.assertAlmostEqual(self.workbench.sidebarWidth, sidebar.width(), delta=2)

        secondary = self._item("region-secondary")
        secondary_width = secondary.width()
        drag(handle_near("secondary", "left"), -35, 0)
        self.assertGreater(abs(secondary.width() - secondary_width), 15)
        self.assertAlmostEqual(self.workbench.secondaryWidth, secondary.width(), delta=2)

        center_handle = self._item("center-splitter-handle")
        center_accessible = QAccessible.queryAccessibleInterface(center_handle)
        self.assertEqual(center_accessible.role(), QAccessible.Role.Splitter)
        self.assertEqual(center_accessible.text(QAccessible.Text.Name), "Editor and panel splitter")
        normal_color = center_handle.property("color")
        hover_position = center_handle.mapToScene(
            QPointF(center_handle.width() / 2, center_handle.height() / 2)
        )
        QTest.mouseMove(self.window, hover_position.toPoint())
        QTest.qWait(40)
        self.assertNotEqual(center_handle.property("color"), normal_color)

        panel = self._item("region-panel")
        panel_height = panel.height()
        drag(center_handle, 0, -35)
        self.assertGreater(abs(panel.height() - panel_height), 15)
        self.assertAlmostEqual(self.workbench.panelHeight, panel.height(), delta=3)

        self.workbench.setPanelPosition("left")
        QTest.qWait(60)
        center_handle = self._item("center-splitter-handle")
        panel = self._item("region-panel")
        panel_width = panel.width()
        drag(center_handle, 35, 0)
        self.assertGreater(abs(panel.width() - panel_width), 15)
        self.assertAlmostEqual(self.workbench.panelWidth, panel.width(), delta=3)

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertAlmostEqual(restored.sidebarWidth, self.workbench.sidebarWidth, delta=0.1)
        self.assertAlmostEqual(restored.secondaryWidth, self.workbench.secondaryWidth, delta=0.1)
        self.assertAlmostEqual(restored.panelWidth, self.workbench.panelWidth, delta=0.1)
        self.assertAlmostEqual(restored.panelHeight, self.workbench.panelHeight, delta=0.1)

    def test_cross_region_drop_rejects_targets_smaller_than_item_minimums(self):
        self._drag(self._item("dock-tab-editor-welcome"), self._item("region-sidebar"))
        self.assertIn("welcome", self.workbench._layouts["editor"].items)
        self.assertNotIn("welcome", self.workbench._layouts["sidebar"].items)

        self._drag(self._item("dock-tab-editor-welcome"), self._item("region-panel"))
        self.assertIn("welcome", self.workbench._layouts["editor"].items)
        self.assertNotIn("welcome", self.workbench._layouts["panel"].items)
        self.assertIn("too small", self._item("dock-feedback-label").property("text"))

    def test_external_file_url_drop_creates_a_file_tab(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dropped.txt"
            path.write_text("drop test", encoding="utf-8")
            mime_data = QMimeData()
            mime_data.setUrls([QUrl.fromLocalFile(str(path))])
            group = self._item("editor-group-main")
            self.assertTrue(self._item("file-drop-editor-main").isVisible())
            position = group.mapToScene(QPointF(group.width() / 2, group.height() / 2))

            enter = QDragEnterEvent(position, Qt.CopyAction, mime_data, Qt.LeftButton, Qt.NoModifier)
            QCoreApplication.sendEvent(self.window, enter)
            move = QDragMoveEvent(position, Qt.CopyAction, mime_data, Qt.LeftButton, Qt.NoModifier)
            QCoreApplication.sendEvent(self.window, move)
            drop = QDropEvent(position, Qt.CopyAction, mime_data, Qt.LeftButton, Qt.NoModifier)
            QCoreApplication.sendEvent(self.window, drop)
            QTest.qWait(60)

            self.assertTrue(drop.isAccepted())
            file_item = next(
                item for item in self.workbench._layouts["editor"].items.values()
                if item.metadata.get("path") == str(path)
            )
            self.assertEqual(file_item.title, "dropped.txt")
            self.assertIn(file_item.id, [row["itemId"] for row in self.workbench.tabRows("editor")])

    def test_rejected_cross_region_drop_to_secondary_shows_feedback(self):
        self.window.resize(1800, self.window.height())
        QTest.qWait(40)
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setRegionSize("secondary", 340)
        descriptor = {
            "id": "wide-view",
            "title": "Wide View",
            "min_width": 800,
            "min_height": 120,
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("panel", "main", json.dumps(descriptor))
        )
        QTest.qWait(40)

        source_tab = self._item("dock-tab-panel-wide-view")
        self._drag(source_tab.property("focusItem"), self._item("region-secondary"))
        self.assertIn("wide-view", self.workbench._layouts["panel"].items)
        self.assertNotIn("wide-view", self.workbench._layouts["secondary"].items)
        feedback = self._item("dock-feedback-label")
        self.assertIn("too small", feedback.property("text"))

    def test_rejected_cross_region_drop_to_editor_shows_feedback(self):
        descriptor = {
            "id": "oversized-panel-view",
            "title": "Oversized Panel View",
            "min_width": 1800,
            "min_height": 1200,
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("panel", "main", json.dumps(descriptor))
        )
        QTest.qWait(60)

        self._drag(self._item("dock-tab-panel-oversized-panel-view"), self._item("region-editor"))
        self.assertIn("oversized-panel-view", self.workbench._layouts["panel"].items)
        self.assertNotIn("oversized-panel-view", self.workbench._layouts["editor"].items)
        self.assertIn("too small", self._item("dock-feedback-label").property("text"))

    def test_escape_cancels_drag_without_mutation(self):
        before = self.workbench.tabRows("sidebar")
        end = self._start_drag(
            self._item("dock-tab-sidebar-explorer"),
            self._item("dock-tab-sidebar-search"),
            x_fraction=0.8,
        )
        QTest.keyClick(self.window, Qt.Key_Escape)
        QTest.mouseRelease(self.window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(30)

        self.assertEqual(self.workbench.tabRows("sidebar"), before)
        self.assertEqual(self._item("dock-feedback-label").property("text"), "Drag cancelled")

    def test_rejected_drop_shows_feedback(self):
        self._drag(self._item("dock-tab-editor-welcome"), self._item("region-sidebar"))
        self.assertIn("welcome", self.workbench._layouts["editor"].items)
        self.assertIn("too small", self._item("dock-feedback-label").property("text"))


if __name__ == "__main__":
    unittest.main()
