"""Exercise the example's alternate tab and group drag surfaces."""

import os
import unittest
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, QUrl, Qt, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

from qml_docking_engine import DockingPresentation
from qml_docking_engine.demo import create_editor_example


class EditorExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def test_rail_tabs_and_empty_strip_move_the_underlying_layout(self):
        package = Path(__file__).resolve().parents[1] / "src" / "qml_docking_engine"
        workbench = create_editor_example()
        presentation = DockingPresentation(metrics={
            "tabStripHeight": {"regular": 35},
            "tabActionButtonWidth": {"regular": 28},
            "tabButtonHorizontalPadding": {"regular": 10},
        })
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(package.parent))
        engine.rootContext().setContextProperty("workbench", workbench)
        engine.rootContext().setContextProperty("presentation", presentation)
        errors = []
        engine.warnings.connect(lambda warnings: errors.extend(str(error) for error in warnings))
        stacking_errors = []
        previous_handler = qInstallMessageHandler(
            lambda kind, context, message: stacking_errors.append(message)
            if "QQuickItem::stack" in message else None
        )
        try:
            engine.load(QUrl.fromLocalFile(str(package / "DemoWindow.qml")))
        finally:
            qInstallMessageHandler(previous_handler)
        self.assertTrue(engine.rootObjects(), errors)
        window = engine.rootObjects()[0]
        window.resize(1600, 850)
        self.addCleanup(self._close_window, window, engine)
        self.assertFalse(stacking_errors)
        window.requestActivate()
        QTest.qWait(50)

        def find(parent, name):
            for child in parent.childItems():
                if child.objectName() == name and child.isVisible() and child.width() > 0:
                    return child
                match = find(child, name)
                if match is not None:
                    return match
            return None

        def item(name):
            match = find(window.contentItem(), name)
            self.assertIsNotNone(match, name)
            return match

        def point(control, y=0.5):
            return control.mapToScene(QPointF(control.width() / 2, control.height() * y))

        def click(name):
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point(item(name)).toPoint())
            QTest.qWait(30)

        def drag(source, target):
            QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, source.toPoint())
            for step in range(1, 5):
                position = source + (target - source) * (step / 4)
                QCoreApplication.sendEvent(window, QMouseEvent(
                    QEvent.MouseMove, position, position, position,
                    Qt.NoButton, Qt.LeftButton, Qt.NoModifier,
                ))
            QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, target.toPoint())
            QTest.qWait(45)

        explorer = "dock-tab-sidebar-explorer"
        outline = "dock-tab-sidebar-outline"
        self.assertEqual(item(explorer).height(), 48)
        self.assertEqual(item("dock-tab-editor-readme").height(), 32)
        self.assertTrue(item("dock-editor-tab-cap-readme").isVisible())
        click("dock-tab-editor-layout")
        self.assertTrue(item("dock-editor-tab-cap-layout").isVisible())
        self.assertIsNone(find(window.contentItem(), "dock-editor-tab-cap-readme"))
        click("dock-tab-editor-readme")
        self.assertEqual(item("dock-panel-tab-cap-terminal").property("topLeftRadius"), 7)
        workbench.setRegionVisible("secondary", True)
        QTest.qWait(35)
        editor_cap = item("dock-editor-tab-cap-readme")
        for name in ("dock-panel-tab-cap-terminal", "dock-secondary-tab-cap-details"):
            cap = item(name)
            self.assertEqual(cap.height(), editor_cap.height())
            self.assertEqual(cap.property("topLeftRadius"), editor_cap.property("topLeftRadius"))
            self.assertEqual(cap.property("color"), editor_cap.property("color"))
        workbench.setRegionVisible("secondary", False)
        self.assertTrue(item("dock-region-frame-editor").isVisible())
        self.assertTrue(item("dock-region-frame-panel").isVisible())
        click("dock-tab-panel-output")
        self.assertEqual(workbench.activePanelTitle, "Output")
        self.assertTrue(item("dock-panel-tab-cap-output").isVisible())
        self.assertIsNone(find(window.contentItem(), "dock-panel-tab-cap-terminal"))
        click(outline)
        self.assertEqual(workbench.activeSidebarTitle, "Outline")
        click(explorer)
        self.assertEqual(workbench.activeSidebarTitle, "Explorer")

        click("editor-example-section-Docking Example")
        self.assertIsNone(find(window.contentItem(), "editor-example-select-readme"))
        click("editor-example-section-Docking Example")
        self.assertTrue(item("editor-example-select-readme").isVisible())

        drag(point(item(explorer)), point(item(outline), 0.8))
        self.assertEqual([tab["itemId"] for tab in workbench.tabRows("sidebar")], ["outline", "explorer"])

        self.assertTrue(workbench.splitRegionGroup("editor", "main", "layout", "main", "horizontal", False))
        QTest.qWait(50)
        layout = workbench._layouts["editor"]
        group_id = layout._find_item_group("layout").id
        handle_name = "drag-group-editor-" + group_id
        self.assertGreater(item(handle_name).width(), 50, errors)
        drag(point(item(handle_name)), point(item("group-content-focus-editor-main")))
        self.assertEqual(layout.root.children[0].id, group_id)

        surface = item("Main")
        surface.setProperty("groupCloseButtonPlacements", {"panel": {"main": "tab"}})
        QTest.qWait(25)
        self.assertIsNone(find(window.contentItem(), "close-active-tab-panel-main"))
        self.assertTrue(item("close-tab-panel-output").isVisible())
        surface.setProperty("groupCloseButtonPlacements", {})
        QTest.qWait(25)
        self.assertIsNone(find(window.contentItem(), "close-tab-panel-output"))
        click("close-active-tab-panel-main")
        self.assertNotIn("output", [tab["itemId"] for tab in workbench.tabRows("panel")])
        self.assertTrue(find(window.contentItem(), "close-active-tab-panel-main").isEnabled())
        self.assertFalse([error for error in errors if "Unable to assign" in error or "TypeError" in error], errors)

    @staticmethod
    def _close_window(window: QQuickWindow, engine: QQmlApplicationEngine):
        window.close()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
