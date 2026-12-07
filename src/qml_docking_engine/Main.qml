import QtQuick
import QtQuick.Controls
import QtQuick.Window
import qml_docking_engine 1.0

ApplicationWindow {
    id: hostWindow
    objectName: "WorkbenchWindow"
    visible: true
    width: 1200
    height: 760
    title: "QMLDockingEngine"
    color: "#1e1e1e"
    property var workbenchModel: workbench
    property var dockingPresentation: presentation
    property Component contentDelegate: null
    property alias centeredEditorMaxWidth: dockingSurface.centeredEditorMaxWidth
    minimumWidth: dockingSurface.minimumWidth
    minimumHeight: dockingSurface.minimumHeight

    DockingSurface {
        id: dockingSurface
        anchors.fill: parent
        workbench: hostWindow.workbenchModel
        presentation: hostWindow.dockingPresentation
        contentDelegate: hostWindow.contentDelegate
    }
}
