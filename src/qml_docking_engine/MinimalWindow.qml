import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import qml_docking_engine 1.0

ApplicationWindow {
    id: window
    visible: true
    width: 1120
    height: 720
    minimumWidth: Math.max(760, dockingView.implicitWidth + 2)
    minimumHeight: Math.max(480, dockingView.implicitHeight + header.height + footer.height + 2)
    title: "QMLDockingEngine — Minimal Dock Layout"
    color: "#17191d"

    property var layoutData: JSON.parse(dockAdapter.layoutJson)

    function groupCount(node) {
        if (node.type === "group")
            return 1
        let count = 0
        for (let i = 0; i < node.children.length; ++i)
            count += groupCount(node.children[i])
        return count
    }

    header: Rectangle {
        height: 58
        color: "#202329"
        border.color: "#2c3038"

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 20
            spacing: 12

            Rectangle {
                width: 28
                height: 28
                radius: 7
                color: "#7086f5"
                Label {
                    anchors.centerIn: parent
                    text: "D"
                    color: "white"
                    font.bold: true
                }
            }
            Label {
                text: "Workspace"
                color: "#eef0f5"
                font.pixelSize: 15
                font.bold: true
            }
            Label {
                text: "DockLayoutView example"
                color: "#858b98"
                font.pixelSize: 12
                Layout.leftMargin: 8
            }
            Item { Layout.fillWidth: true }
            Label {
                text: "●  All systems ready"
                color: "#8ccf9b"
                font.pixelSize: 12
            }
        }
    }

    Item {
        anchors.fill: parent
        anchors.margins: 1

        DockLayoutView {
            id: dockingView
            anchors.fill: parent
            adapter: dockAdapter
            contentDelegate: mockContentComponent
            groupColor: "#1e2127"
            groupHeaderColor: "#24272e"
            tabStripColor: "#202329"
            accentColor: "#8294ff"
            reducedMotion: typeof presentation !== "undefined" && presentation.reducedMotion
            onDropRejected: function(message) {
                statusLabel.text = message
                statusTimer.restart()
            }
        }
    }

    footer: Rectangle {
        height: 30
        color: "#202329"
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            Label { text: "QMLDockingEngine"; color: "#a7acb7"; font.pixelSize: 11 }
            Item { Layout.fillWidth: true }
            Label {
                text: window.groupCount(window.layoutData.root) + " dock groups"
                color: "#858b98"
                font.pixelSize: 11
            }
            Label { id: statusLabel; text: "Ready"; color: "#8ccf9b"; font.pixelSize: 11 }
        }
    }

    Timer {
        id: statusTimer
        interval: 2500
        onTriggered: statusLabel.text = "Ready"
    }

    Component {
        id: mockContentComponent
        Rectangle {
            property string dockItemId: ""
            property string dockGroupId: ""
            property var dockItem: null
            color: "#1e2127"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 14
                Label {
                    text: dockItem ? dockItem.title : "Empty group"
                    color: "#e6e8ee"
                    font.pixelSize: 16
                    font.bold: true
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#30343d" }
                Label {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    text: dockItem ? dockItem.content : "Drop a tab here"
                    color: "#aeb4c0"
                    font.family: "Consolas"
                    font.pixelSize: 12
                    lineHeight: 1.35
                    wrapMode: Text.Wrap
                    verticalAlignment: Text.AlignTop
                }
            }
        }
    }
}
