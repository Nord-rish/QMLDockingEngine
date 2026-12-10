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
    QPoint,
    QPointF,
    Qt,
    QUrl,
    qInstallMessageHandler,
)
from PySide6.QtGui import QGuiApplication, QMouseEvent, QWheelEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from qml_docking_engine import DockItem, DockLayout, DockLayoutAdapter


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EXAMPLE_QML = SRC / "qml_docking_engine" / "MinimalWindow.qml"


class DockLayoutViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

    def test_close_button_can_move_from_tab_to_end_of_bar(self):
        layout = DockLayout()
        layout.add_item(DockItem("protected", "Protected", close_behavior="none"), "main")
        layout.add_item(DockItem("closable", "Closable"), "main")
        adapter = DockLayoutAdapter(layout)
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("dockAdapter", adapter)
        engine.loadData(b"""
            import QtQuick
            import qml_docking_engine 1.0
            Window {
                visible: true; width: 620; height: 350
                DockLayoutView {
                    anchors.fill: parent
                    adapter: dockAdapter
                    closeButtonPlacement: "tab"
                }
            }
        """)
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        try:
            view = window.findChild(QQuickItem, "dock-layout-view")

            def find(parent, name):
                for child in parent.childItems():
                    if child.objectName() == name and child.isVisible():
                        return child
                    match = find(child, name)
                    if match is not None:
                        return match
                return None

            QTest.qWait(25)
            self.assertIsNotNone(find(view, "dock-close-tab-closable"))
            self.assertIsNone(find(view, "dock-close-tab-protected"))
            view.setProperty("groupCloseButtonPlacements", {"main": "bar"})
            QTest.qWait(25)
            self.assertIsNone(find(view, "dock-close-tab-closable"))
            button = find(view, "dock-close-active-main")
            self.assertIsNotNone(button)
            self.assertTrue(button.isEnabled())
            position = button.mapToScene(QPointF(button.width() / 2, button.height() / 2))
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
            self.assertEqual(layout.root.items, ["protected"])
            self.assertFalse(button.isEnabled())
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_restoring_group_and_split_roots_emits_no_binding_errors(self):
        layout = DockLayout()
        for item_id in ("a", "b"):
            layout.add_item(DockItem(item_id, item_id), "main")
        group_snapshot = layout.to_json()
        layout.split_group("main", "b", "second", orientation="horizontal")
        split_snapshot = layout.to_json()

        adapter = DockLayoutAdapter(layout)
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("dockAdapter", adapter)
        errors = []
        engine.warnings.connect(lambda warnings: errors.extend(
            str(warning) for warning in warnings if "DockLayoutView.qml" in str(warning)
        ))
        engine.load(QUrl.fromLocalFile(str(EXAMPLE_QML)))
        self.assertTrue(engine.rootObjects(), errors)
        window = engine.rootObjects()[0]
        try:
            for snapshot in (group_snapshot, split_snapshot, group_snapshot):
                self.assertTrue(adapter.restoreLayout(snapshot))
                QTest.qWait(25)
                self.assertEqual(adapter.layoutJson, snapshot)
            self.assertFalse(errors)
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_edge_drop_rejects_small_target_and_escape_cancels_valid_drag(self):
        layout = DockLayout()
        for item_id in ("a", "b"):
            layout.add_item(DockItem(item_id, item_id, min_width=250, min_height=120), "main")
        adapter = DockLayoutAdapter(layout)
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("dockAdapter", adapter)
        engine.loadData(b"""
            import QtQuick
            import qml_docking_engine 1.0
            Window {
                visible: true; width: 420; height: 350
                DockLayoutView { anchors.fill: parent; adapter: dockAdapter }
            }
        """)
        self.assertTrue(engine.rootObjects())
        window = engine.rootObjects()[0]
        window.requestActivate()
        QTest.qWait(35)

        def find(parent, name):
            for child in parent.childItems():
                if child.objectName() == name:
                    return child
                found = find(child, name)
                if found is not None:
                    return found
            return None

        view = find(window.contentItem(), "dock-layout-view")
        rejections = []
        view.dropRejected.connect(rejections.append)
        snapshot = layout.to_json()
        try:
            for wide in (False, True):
                if wide:
                    window.setWidth(610)
                    QTest.qWait(30)
                source = find(view, "dock-tab-main-a")
                target = find(view, "dock-group-content-main")
                start = source.mapToScene(QPointF(source.width() / 2, source.height() / 2))
                end = target.mapToScene(QPointF(6, target.height() / 2))
                QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
                QCoreApplication.sendEvent(window, QMouseEvent(
                    QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier,
                ))
                QTest.qWait(30)
                self.assertEqual(find(view, "dock-drop-preview-main").isVisible(), wide)
                if wide:
                    QTest.keyClick(window, Qt.Key_Escape)
                    self.assertFalse(view.property("tabDragging"))
                QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
                self.assertEqual(layout.to_json(), snapshot)
            self.assertEqual(len(rejections), 1)
            self.assertTrue(adapter.closeItem("b"))
            QTest.qWait(25)
            source = find(view, "dock-tab-main-a")
            start = source.mapToScene(QPointF(source.width() / 2, source.height() / 2))
            end = start + QPointF(80, 50)
            QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
            QCoreApplication.sendEvent(window, QMouseEvent(
                QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier,
            ))
            self.assertFalse(view.property("tabDragging"))
            QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
        finally:
            window.close()
            engine.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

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
        main_tab_viewport = find_visual_item(view, "dock-tab-viewport-main")
        main_overflow_button = find_visual_item(view, "dock-tab-overflow-main")
        main_scrollbar = find_visual_item(view, "dock-tab-scrollbar-main")
        self.assertIsNotNone(
            main_tab_viewport.findChild(QObject, "dock-tab-touch-scroll-handler")
        )
        self.assertFalse(main_overflow_button.isVisible())
        self.assertEqual(main_scrollbar.opacity(), 0)
        self.assertLessEqual(
            main_tab_viewport.property("contentWidth"), main_tab_viewport.width() + 0.5
        )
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
        # Reordering replaces the delegates. Polish before reading their new
        # positions so the mouse press lands inside the tab viewport.
        view.ensurePolished()
        files_tab.parentItem().ensurePolished()
        main_tab_viewport.setProperty("contentX", 0)
        start = files_tab.mapToScene(QPointF(files_tab.width() / 2, files_tab.height() / 2))
        before = notes_tab.mapToScene(QPointF(notes_tab.width() * 0.1, notes_tab.height() / 2))
        after = notes_tab.mapToScene(QPointF(notes_tab.width() * 0.9, notes_tab.height() / 2))
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
        # Use an independent movement to clear the platform drag threshold;
        # the distance between these tabs can be small with some font metrics.
        for distance in (12, 24, 40):
            move_pointer(start + QPointF(0, distance))
            if view.property("tabDragging"):
                break
        self.assertTrue(view.property("tabDragging"))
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
        self.assertGreaterEqual(preview.width(), 128)
        self.assertLess(preview.width(), 180)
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

    def test_tab_overflow_menu_selects_and_reveals_any_tab(self):
        layout = DockLayout()
        item_ids = []
        for index in range(10):
            item_id = "overflow-{}".format(index)
            item_ids.append(item_id)
            layout.add_item(
                DockItem(item_id, "Overflow Document {}".format(index)), "main"
            )
        adapter = DockLayoutAdapter(layout)

        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("dockAdapter", adapter)
        qml_errors = []
        engine.warnings.connect(lambda warnings: qml_errors.extend(str(error) for error in warnings))
        engine.load(QUrl.fromLocalFile(str(EXAMPLE_QML)))
        self.assertTrue(engine.rootObjects(), "example QML failed to load: {!r}".format(qml_errors))
        window = engine.rootObjects()[0]
        window.resize(3000, window.height())
        window.show()
        QTest.qWait(50)

        def find_item(object_name):
            def find_descendant(item):
                for child in item.childItems():
                    if child.objectName() == object_name:
                        return child
                    found = find_descendant(child)
                    if found is not None:
                        return found
                return None

            for qt_window in QGuiApplication.allWindows():
                root_item = qt_window.contentItem()
                if root_item and root_item.objectName() == object_name:
                    return root_item
                if root_item:
                    found = find_descendant(root_item)
                    if found is not None:
                        return found
            return None

        viewport = find_item("dock-tab-viewport-main")
        overflow_button = find_item("dock-tab-overflow-main")
        scrollbar = find_item("dock-tab-scrollbar-main")
        dock_tab_strip = find_item("dock-tab-strip-main")
        tab_y_before_overflow = find_item(
            "dock-tab-main-{}".format(item_ids[0])
        ).mapToScene(QPointF(0, 0)).y()
        self.assertIsNotNone(viewport)
        self.assertIsNotNone(overflow_button)
        self.assertIsNotNone(scrollbar)
        strip_height = dock_tab_strip.height()
        self.assertFalse(overflow_button.isVisible())
        self.assertEqual(scrollbar.opacity(), 0)
        window.resize(760, window.height())
        QTest.qWait(50)
        self.assertTrue(overflow_button.isVisible())
        self.assertTrue(scrollbar.isVisible())
        self.assertAlmostEqual(dock_tab_strip.height(), strip_height)
        self.assertAlmostEqual(
            find_item("dock-tab-main-{}".format(item_ids[0])).mapToScene(QPointF(0, 0)).y(),
            tab_y_before_overflow,
        )
        overflow_position = overflow_button.mapToScene(QPointF(0, 0))
        scrollbar_position = scrollbar.mapToScene(QPointF(0, 0))
        self.assertLessEqual(scrollbar_position.x() + scrollbar.width(), overflow_position.x() + 0.5)
        self.assertAlmostEqual(overflow_button.height(), dock_tab_strip.height())
        self.assertLess(scrollbar.property("size"), 1)
        self.assertGreater(viewport.property("contentWidth"), viewport.width())

        start_scroll = viewport.property("contentX")
        wheel_position = viewport.mapToScene(
            QPointF(viewport.width() / 2, viewport.height() / 2)
        )
        QCoreApplication.sendEvent(
            window,
            QWheelEvent(
                wheel_position,
                wheel_position,
                QPoint(0, 0),
                QPoint(0, -120),
                Qt.NoButton,
                Qt.NoModifier,
                Qt.ScrollPhase.ScrollUpdate,
                False,
            ),
        )
        QTest.qWait(140)
        wheel_distance = abs(viewport.property("contentX") - start_scroll)
        self.assertGreater(wheel_distance, 0)
        self.assertLess(wheel_distance, 220, "one wheel notch must scroll less than a tab")

        position = overflow_button.mapToScene(
            QPointF(overflow_button.width() / 2, overflow_button.height() / 2)
        )
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, position.toPoint())
        QTest.qWait(30)
        menu = window.findChild(QObject, "dock-tab-overflow-menu-main")
        self.assertIsNotNone(menu, "overflow menu object was not created")
        self.assertTrue(menu.property("visible"), "overflow menu did not open")
        menu_repeater = menu.findChild(QObject, "dock-tab-overflow-items-main")
        self.assertIsNotNone(menu_repeater)
        self.assertEqual(menu_repeater.property("count"), len(item_ids))
        selected_item_id = item_ids[4]
        self.assertTrue(adapter.selectItem("main", selected_item_id))
        QTest.qWait(50)
        QTest.keyClick(window, Qt.Key_Escape)
        QTest.qWait(20)

        self.assertEqual(layout._find_group("main").active_item, selected_item_id)
        selected_tab = find_item("dock-tab-main-{}".format(selected_item_id))
        selected_position = selected_tab.mapToItem(viewport, QPointF(0, 0))
        self.assertGreaterEqual(selected_position.x(), -1)
        self.assertLessEqual(selected_position.x() + selected_tab.width(), viewport.width() + 1)
        scroll_range = viewport.property("contentWidth") - viewport.width()
        expected_position = viewport.property("contentX") / scroll_range
        thumb = find_item("dock-tab-scrollbar-thumb-main")
        self.assertAlmostEqual(scrollbar.property("position"), expected_position)
        self.assertAlmostEqual(thumb.x(), expected_position * (scrollbar.width() - thumb.width()))

        thumb_start = thumb.mapToScene(QPointF(thumb.width() / 2, thumb.height() / 2))
        thumb_end = QPointF(
            thumb_start.x() + scrollbar.width() - thumb.width(), thumb_start.y()
        )
        QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, thumb_start.toPoint())
        QCoreApplication.sendEvent(
            window,
            QMouseEvent(
                QEvent.MouseMove,
                thumb_end,
                thumb_end,
                thumb_end,
                Qt.NoButton,
                Qt.LeftButton,
                Qt.NoModifier,
            ),
        )
        QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, thumb_end.toPoint())
        QTest.qWait(30)
        self.assertAlmostEqual(
            viewport.property("contentX"),
            viewport.property("contentWidth") - viewport.width(),
            places=1,
            msg="contentX={!r}, range={!r}, bar position={!r}, thumb x={!r}, thumb bounds={!r}".format(
                viewport.property("contentX"),
                viewport.property("contentWidth") - viewport.width(),
                scrollbar.property("position"),
                thumb.x(),
                (thumb.mapToScene(QPointF(0, 0)).x(), thumb.mapToScene(QPointF(0, 0)).y(),
                 thumb.width(), thumb.height()),
            ),
        )
        self.assertEqual(layout._find_group("main").items, item_ids)
        window.resize(3000, window.height())
        QTest.qWait(50)
        self.assertFalse(find_item("dock-tab-overflow-main").isVisible())
        self.assertEqual(find_item("dock-tab-scrollbar-main").opacity(), 0)
        window.close()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    unittest.main()
