"""Smoke test the embeddable generic QML view through the example host."""

import os
from pathlib import Path
import sys
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QPointF,
    Qt,
    QUrl,
    qInstallMessageHandler,
)
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from qml_docking_engine import DockItem, DockLayout, DockLayoutAdapter


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EXAMPLE_QML = ROOT / "examples" / "MinimalWindow.qml"


class DockLayoutViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

    def test_example_loads_packaged_view_and_custom_content(self):
        layout = DockLayout()
        layout.add_item(DockItem("files", "Files", min_width=160, min_height=100), "main")
        layout.add_item(DockItem("notes", "Notes", content="Host content"), "main")
        layout.add_item(DockItem("details", "Details", min_width=180, min_height=100), "main")
        layout.split_group("main", "details", "details-group", orientation="horizontal")
        adapter = DockLayoutAdapter(layout)

        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("dockAdapter", adapter)
        qml_errors = []

        def capture_qml_errors(message_type, context, message):
            if "TypeError" in message or "Unable to assign" in message:
                qml_errors.append(message)

        previous_handler = qInstallMessageHandler(capture_qml_errors)
        try:
            engine.load(QUrl.fromLocalFile(str(EXAMPLE_QML)))
            self.assertTrue(engine.rootObjects(), "example QML failed to load: {!r}".format(qml_errors))
            window = engine.rootObjects()[0]
            window.show()
            QTest.qWait(40)
            self.app.processEvents()
        finally:
            qInstallMessageHandler(previous_handler)
        self.assertEqual(qml_errors, [])

        view = window.findChild(QQuickItem, "dock-layout-view")
        self.assertIsNotNone(view)

        def find_visual_item(parent, object_name):
            for child in parent.childItems():
                if child.objectName() == object_name:
                    return child
                found = find_visual_item(child, object_name)
                if found is not None:
                    return found
            return None

        self.assertGreater(view.property("minimumDockWidth"), 0)
        self.assertEqual(view.property("minimumDockWidth"), layout.minimum_size()[0])
        self.assertTrue(adapter.selectItem("main", "files"))

        handle = window.findChild(
            QQuickItem, "dock-splitter-" + layout.root.id
        )
        self.assertIsNotNone(handle)
        start = handle.mapToScene(QPointF(handle.width() / 2, handle.height() / 2))
        end = QPointF(start.x() + 70, start.y())
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move = QMouseEvent(
            QEvent.MouseMove,
            end,
            end,
            end,
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        QCoreApplication.sendEvent(window, move)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(30)
        self.app.processEvents()
        self.assertNotEqual(layout.root.sizes, [0.5, 0.5])

        def group_count(node):
            if node["type"] == "group":
                return 1
            return sum(group_count(child) for child in node["children"])

        def move_pointer(position):
            event = QMouseEvent(
                QEvent.MouseMove, position, position, position,
                Qt.NoButton, Qt.LeftButton, Qt.NoModifier
            )
            QCoreApplication.sendEvent(window, event)
            QTest.qWait(20)

        # A drop in the tab strip's trailing space appends after the last tab.
        files_tab = find_visual_item(view, "dock-tab-main-files")
        notes_tab = find_visual_item(view, "dock-tab-main-notes")
        main_tab_strip = find_visual_item(view, "dock-tab-strip-main")
        self.assertIsNotNone(files_tab)
        self.assertIsNotNone(main_tab_strip)
        start = files_tab.mapToScene(QPointF(files_tab.width() / 2, files_tab.height() / 2))
        end = main_tab_strip.mapToScene(
            QPointF(main_tab_strip.width() - 3, main_tab_strip.height() / 2)
        )
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move_pointer(end)
        QTest.qWait(30)
        tail_indicator = find_visual_item(view, "dock-tab-insertion-indicator-main")
        dpr = 2 / view.property("insertionLineThickness")
        expected_line_thickness = 2 / dpr
        self.assertTrue(tail_indicator.isVisible())
        self.assertEqual(tail_indicator.width(), expected_line_thickness)
        aligned_position = tail_indicator.mapToScene(QPointF(0, 0))
        self.assertAlmostEqual(aligned_position.x() * dpr,
                               round(aligned_position.x() * dpr), places=5)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(30)
        self.assertEqual(layout._find_group("main").items, ["notes", "files"])

        # Reordering within a group marks the exact insertion edge without
        # exposing a region split zone over the tab strip.
        files_tab = find_visual_item(view, "dock-tab-main-files")
        notes_tab = find_visual_item(view, "dock-tab-main-notes")
        start = files_tab.mapToScene(QPointF(files_tab.width() / 2, files_tab.height() / 2))
        before = notes_tab.mapToScene(QPointF(notes_tab.width() * 0.1, notes_tab.height() / 2))
        after = notes_tab.mapToScene(QPointF(notes_tab.width() * 0.9, notes_tab.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move_pointer(before)
        QTest.qWait(30)
        insertion_line = find_visual_item(view, "dock-tab-insertion-indicator-main")
        main_drop_preview = find_visual_item(view, "dock-drop-preview-main")
        self.assertTrue(insertion_line.isVisible())
        self.assertEqual(insertion_line.width(), expected_line_thickness)
        aligned_position = insertion_line.mapToScene(QPointF(0, 0))
        self.assertAlmostEqual(aligned_position.x() * dpr,
                               round(aligned_position.x() * dpr), places=5)
        before_x = insertion_line.x()
        self.assertFalse(main_drop_preview.isVisible())
        move_pointer(after)
        self.assertTrue(insertion_line.isVisible())
        self.assertEqual(insertion_line.width(), expected_line_thickness)
        aligned_position = insertion_line.mapToScene(QPointF(0, 0))
        self.assertAlmostEqual(aligned_position.x() * dpr,
                               round(aligned_position.x() * dpr), places=5)
        self.assertNotEqual(insertion_line.x(), before_x)
        move_pointer(before)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, before.toPoint())
        QTest.qWait(30)
        self.assertEqual(layout._find_group("main").items, ["files", "notes"])

        source = find_visual_item(view, "dock-tab-main-files")
        target_tab = find_visual_item(view, "dock-tab-details-group-details")
        self.assertIsNotNone(source)
        self.assertIsNotNone(target_tab)
        initial_group_count = group_count(layout.to_dict()["root"])
        start = source.mapToScene(QPointF(source.width() / 2, source.height() / 2))
        end = target_tab.mapToScene(QPointF(target_tab.width() / 2, target_tab.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move = QMouseEvent(
            QEvent.MouseMove,
            end,
            end,
            end,
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        QCoreApplication.sendEvent(window, move)
        QTest.qWait(30)
        preview = find_visual_item(view, "dock-tab-drag-preview")
        preview_label = find_visual_item(view, "dock-tab-drag-preview-label")
        cursor_handler = window.findChild(QObject, "dock-drag-cursor-handler")
        target_preview = find_visual_item(view, "dock-drop-preview-details-group")
        target_insertion_line = find_visual_item(
            view, "dock-tab-insertion-indicator-details-group"
        )
        self.assertTrue(preview.isVisible())
        self.assertIn("Files", preview_label.property("text"))
        self.assertFalse(target_preview.isVisible(), "tabbar must not show docking zones")
        self.assertTrue(target_insertion_line.isVisible())
        self.assertIsNotNone(cursor_handler)
        self.assertTrue(cursor_handler.property("enabled"))
        self.assertEqual(cursor_handler.property("cursorShape"), Qt.ClosedHandCursor)
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(30)
        self.assertEqual(layout._find_group("details-group").items, ["details", "files"])
        self.assertEqual(group_count(layout.to_dict()["root"]), initial_group_count)

        # Edge zones begin below the group header and tab strip, in content only.
        notes_tab = find_visual_item(view, "dock-tab-main-notes")
        details_content = find_visual_item(view, "dock-group-content-details-group")
        self.assertIsNotNone(notes_tab)
        self.assertIsNotNone(details_content)
        start = notes_tab.mapToScene(QPointF(notes_tab.width() / 2, notes_tab.height() / 2))
        end = details_content.mapToScene(QPointF(2, details_content.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        move = QMouseEvent(
            QEvent.MouseMove,
            end,
            end,
            end,
            Qt.NoButton,
            Qt.LeftButton,
            Qt.NoModifier,
        )
        QCoreApplication.sendEvent(window, move)
        QTest.qWait(30)
        target_preview = find_visual_item(view, "dock-drop-preview-details-group")
        preview_label = find_visual_item(view, "dock-drop-preview-label-details-group")
        self.assertTrue(target_preview.isVisible())
        self.assertEqual(target_preview.property("edge"), "left")
        self.assertEqual(preview_label.property("text"), "Split left")
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        QTest.qWait(30)
        self.assertEqual(group_count(layout.to_dict()["root"]), initial_group_count)
        self.assertEqual(layout.to_dict()["root"]["type"], "split")
        self.assertNotEqual(layout._find_item_group("notes").id, "details-group")


if __name__ == "__main__":
    unittest.main()
