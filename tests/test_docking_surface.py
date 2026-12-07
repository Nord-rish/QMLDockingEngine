"""Verify host content delegates receive serialized dock-item descriptors."""

import json
import os
from pathlib import Path
import sys
import unittest

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QObject, QUrl, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem

from qml_docking_engine import DockingPresentation, create_demo_workbench


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


class DockingSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

    def test_content_delegate_receives_metadata_and_identity(self):
        workbench = create_demo_workbench()
        descriptor = {
            "id": "inventory-view",
            "title": "Inventory",
            "metadata": {"kind": "inventory"},
            "content": "fallback should not be rendered",
        }
        self.assertTrue(workbench.addDockItemFromJson(
            "sidebar", "main", json.dumps(descriptor)
        ))
        self.assertTrue(workbench.selectRegionGroupItem("sidebar", "main", "inventory-view"))
        presentation = DockingPresentation()
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(SRC))
        engine.rootContext().setContextProperty("hostWorkbench", workbench)
        engine.rootContext().setContextProperty("hostPresentation", presentation)
        messages = []
        previous_handler = qInstallMessageHandler(
            lambda message_type, context, message: messages.append(str(message))
        )
        try:
            engine.loadData(b"""
            import QtQuick
            import QtQuick.Controls
            import qml_docking_engine 1.0
            ApplicationWindow {
                visible: true
                width: 900
                height: 600
                DockingSurface {
                    anchors.fill: parent
                    workbench: hostWorkbench
                    presentation: hostPresentation
                    contentDelegate: Component {
                        Rectangle {
                            property var dockItem: null
                            property string dockItemId: ""
                            property string dockRegion: ""
                            property string dockGroupId: ""
                            property int dockPaneIndex: -1
                            color: "#292929"
                            Label {
                                objectName: "host-content-kind"
                                anchors.centerIn: parent
                                text: parent.dockItem
                                      ? parent.dockItem.metadata.kind + ":" + parent.dockItemId
                                      : "unbound"
                            }
                        }
                    }
                }
            }
            """, QUrl.fromLocalFile(str(ROOT / "DockingSurfaceTest.qml")))
            self.assertTrue(engine.rootObjects(), "DockingSurface content-delegate QML failed to load")
            self.app.processEvents()
        finally:
            qInstallMessageHandler(previous_handler)

        root = engine.rootObjects()[0]
        loader = root.findChild(QQuickItem, "host-content-loader-sidebar-main")
        object_names = [child.objectName() for child in root.findChildren(QObject)]
        self.assertIsNotNone(loader, (messages, object_names))
        content = root.findChild(QQuickItem, "host-content-kind")
        self.assertIsNotNone(content, messages)
        self.assertEqual(content.property("text"), "inventory:inventory-view")


if __name__ == "__main__":
    unittest.main()
