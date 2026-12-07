import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import qml_docking_engine 1.0

ApplicationWindow {
    id: hostWindow
    visible: true
    width: 1200
    height: 800
    title: "QMLDockingEngine — Workbench Demo"
    color: "#1e1e1e"
    property var workbenchModel: workbench
    property var dockingPresentation: presentation
    property Component workbenchContentDelegate: demoContentDelegate
    minimumWidth: dockingSurface.minimumWidth
    minimumHeight: dockingSurface.minimumHeight + demoHeader.height

    function contentComponentFor(item) {
        const kind = item && item.metadata ? item.metadata.demoKind : ""
        if (kind === "project-tree") return projectTreeContent
        if (kind === "terminal" || kind === "output") return consoleContent
        if (kind === "problems") return problemsContent
        return documentContent
    }

    header: ToolBar {
        id: demoHeader
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            Label {
                text: "QMLDockingEngine"
                font.bold: true
            }
            Label {
                text: "Workbench demo"
                color: "#999999"
            }
            Item { Layout.fillWidth: true }
            Label {
                text: "Placeholder content is supplied by the demo factory"
                color: "#999999"
                font.pixelSize: 11
            }
        }
    }

    DockingSurface {
        id: dockingSurface
        anchors.fill: parent
        workbench: hostWindow.workbenchModel
        presentation: hostWindow.dockingPresentation
        contentDelegate: hostWindow.workbenchContentDelegate
    }

    Component {
        id: demoContentDelegate
        Item {
            property string dockItemId: ""
            property string dockRegion: ""
            property string dockGroupId: ""
            property int dockPaneIndex: -1
            property var dockItem: null
            Loader {
                anchors.fill: parent
                sourceComponent: hostWindow.contentComponentFor(dockItem)
                property var dockItem: parent.dockItem
                onLoaded: if (item) item.dockItem = dockItem
                onDockItemChanged: if (item) item.dockItem = dockItem
            }
        }
    }

    Component {
        id: projectTreeContent
        ColumnLayout {
            property var dockItem: null
            anchors.fill: parent
            anchors.margins: 20
            Label { text: dockItem ? dockItem.title : "Project"; font.bold: true }
            Label { text: "▾  qml-docking-engine" }
            Label { text: "    ▣  src" }
            Label { text: "    ▣  examples" }
            Label { text: "    ▤  README.md" }
            Item { Layout.fillHeight: true }
        }
    }

    Component {
        id: consoleContent
        ColumnLayout {
            property var dockItem: null
            anchors.fill: parent
            anchors.margins: 20
            Label { text: dockItem ? dockItem.title : "Console"; font.bold: true }
            Label { text: dockItem ? dockItem.content : ""; font.family: "Consolas" }
            Item { Layout.fillHeight: true }
        }
    }

    Component {
        id: problemsContent
        ColumnLayout {
            property var dockItem: null
            anchors.fill: parent
            anchors.margins: 20
            Label { text: dockItem ? dockItem.title : "Problems"; font.bold: true }
            Label { text: dockItem ? dockItem.content : "No problems" }
            Item { Layout.fillHeight: true }
        }
    }

    Component {
        id: documentContent
        ColumnLayout {
            property var dockItem: null
            anchors.fill: parent
            anchors.margins: 28
            spacing: 14
            Label {
                text: dockItem ? dockItem.title : "Welcome"
                font.pixelSize: 22
                font.bold: true
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: "#3e3e42" }
            Label {
                Layout.fillWidth: true
                Layout.fillHeight: true
                text: dockItem ? dockItem.content : ""
                wrapMode: Text.Wrap
                color: "#b8b8b8"
            }
        }
    }
}
