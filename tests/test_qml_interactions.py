"""Headless Qt Quick integration tests for pointer-driven docking behavior."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import sys
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from qml_docking_engine.model import SplitNode
from qml_docking_engine.workbench import WorkbenchModel


QML_PATH = Path(__file__).resolve().parents[1] / "src" / "qml_docking_engine" / "Main.qml"


class QmlDockingInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

    def setUp(self):
        self.engine = None
        self.window = None
        self.workbench = None
        self._open_workbench()

    def tearDown(self):
        self._close_workbench()

    def _open_workbench(self, workbench=None):
        self.workbench = workbench or WorkbenchModel()
        self.engine = QQmlApplicationEngine()
        self.engine.rootContext().setContextProperty("workbench", self.workbench)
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

    def test_activity_bar_switches_sidebar_view_and_repositions(self):
        activity_bar = self._item("activity-bar-left")
        self.assertTrue(activity_bar.isVisible())
        search_button = self._item("activity-left-search")
        position = search_button.mapToScene(QPointF(search_button.width() / 2, search_button.height() / 2))
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        self.assertTrue(self.workbench.sidebarActivityRows()[1]["active"])
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")

        self.workbench.setActivityBarPosition("right")
        QTest.qWait(40)
        self.assertTrue(self._item("activity-bar-right").isVisible())
        self.workbench.setActivityBarVisible(False)
        QTest.qWait(30)
        try:
            self.assertFalse(self._item("activity-bar-right").isVisible())
        except StopIteration:
            pass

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
        self.assertEqual(
            [row["itemId"] for row in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )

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

    def test_preview_tab_replacement_promotion_and_pin_controls(self):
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

    def test_primary_sidebar_moves_around_center_opposite_secondary(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setRegionVisible("secondary", True)
        self._open_workbench(workbench)

        def x_position(name):
            return self._item("region-" + name).mapToScene(QPointF(0, 0)).x()

        workbench.setSidebarPosition("right")
        QTest.qWait(50)
        self.assertLess(x_position("secondary"), x_position("editor"))
        self.assertLess(x_position("editor"), x_position("sidebar"))

        workbench.setActivityBarPosition("right")
        QTest.qWait(50)
        activity_x = self._item("activity-bar-right").mapToScene(QPointF(0, 0)).x()
        self.assertGreater(activity_x, x_position("sidebar"))

    def test_panel_position_control_reflows_preserving_panel_dimensions(self):
        self._close_workbench()
        workbench = WorkbenchModel()
        workbench.setPanelExtent("width", 410)
        workbench.setPanelExtent("height", 260)
        self._open_workbench(workbench)

        def region(name):
            return self._item("region-" + name)

        workbench.setPanelPosition("left")
        QTest.qWait(40)
        self.assertLess(region("panel").mapToScene(QPointF(0, 0)).x(), region("editor").mapToScene(QPointF(0, 0)).x())
        self.assertAlmostEqual(region("panel").width(), 410, delta=2)

        workbench.setPanelPosition("right")
        QTest.qWait(40)
        self.assertLess(region("editor").mapToScene(QPointF(0, 0)).x(), region("panel").mapToScene(QPointF(0, 0)).x())

        workbench.setPanelPosition("top")
        QTest.qWait(40)
        self.assertLess(region("panel").mapToScene(QPointF(0, 0)).y(), region("editor").mapToScene(QPointF(0, 0)).y())
        self.assertAlmostEqual(region("panel").height(), 260, delta=2)

        workbench.setPanelPosition("bottom")
        QTest.qWait(40)
        self.assertLess(region("editor").mapToScene(QPointF(0, 0)).y(), region("panel").mapToScene(QPointF(0, 0)).y())

    def test_panel_maximize_hides_editor_and_restores_panel_extent(self):
        workbench = self.workbench
        workbench.setPanelExtent("height", 260)
        self._close_workbench()
        self._open_workbench(workbench)
        editor = self._item("region-editor")
        panel = self._item("region-panel")
        original_height = panel.height()
        self.assertTrue(editor.isVisible())

        self.workbench.setPanelMaximized(True)
        QTest.qWait(50)
        self.assertFalse(editor.isVisible())
        self.assertTrue(panel.isVisible())
        self.assertGreater(panel.height(), original_height)

        self.workbench.setPanelMaximized(False)
        QTest.qWait(50)
        self.assertTrue(editor.isVisible())
        self.assertAlmostEqual(panel.height(), original_height, delta=2)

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

        centered = content()
        self.assertAlmostEqual(centered.width(), 0.7 * self._item("panel-group-main").width(), delta=2)
        self.assertGreater(centered.x(), 0)

        workbench.setPanelAlignment("left")
        QTest.qWait(30)
        self.assertEqual(content().x(), 0)
        workbench.setPanelAlignment("right")
        QTest.qWait(30)
        self.assertGreater(content().x(), 0)

        workbench.setPanelPosition("left")
        QTest.qWait(40)
        self.assertEqual(content().x(), 0)
        self.assertEqual(content().width(), self._item("panel-group-main").width())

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
                self._drag(
                    self._item("dock-tab-editor-readme"),
                    self._item("editor-group-main"),
                    x_fraction=point[0],
                    y_fraction=point[1],
                    drop_area=True,
                )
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
            and item.width() == 2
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

    def test_cross_region_drop_rejects_targets_smaller_than_item_minimums(self):
        self._drag(self._item("dock-tab-editor-welcome"), self._item("region-sidebar"))
        self.assertIn("welcome", self.workbench._layouts["editor"].items)
        self.assertNotIn("welcome", self.workbench._layouts["sidebar"].items)

        self._drag(self._item("dock-tab-editor-welcome"), self._item("region-panel"))
        self.assertIn("welcome", self.workbench._layouts["editor"].items)
        self.assertNotIn("welcome", self.workbench._layouts["panel"].items)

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
