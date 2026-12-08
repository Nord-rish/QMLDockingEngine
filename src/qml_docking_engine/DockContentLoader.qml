import QtQuick

Item {
    id: root

    property Component contentDelegate
    property string itemId: ""
    property var itemData: null
    property string groupId: ""
    property string region: ""
    property int paneIndex: -1
    property bool loadEmpty: false
    property string delegateObjectName: ""

    // Key the loader by item identity, not the descriptor object (which is
    // refreshed on selection, resize, and metadata changes).
    Repeater {
        model: root.visible && (root.loadEmpty || root.itemId !== "") ? [root.itemId] : []
        delegate: Loader {
            anchors.fill: parent
            sourceComponent: root.contentDelegate

            function updateContent() {
                if (!item)
                    return
                item.dockItemId = root.itemId
                item.dockGroupId = root.groupId
                item.dockItem = root.itemData
                if ("dockRegion" in item)
                    item.dockRegion = root.region
                if ("dockPaneIndex" in item)
                    item.dockPaneIndex = root.paneIndex
                if (root.delegateObjectName !== "")
                    item.objectName = root.delegateObjectName
            }

            onLoaded: updateContent()
            Connections {
                target: root
                function onItemDataChanged() { updateContent() }
                function onGroupIdChanged() { updateContent() }
                function onRegionChanged() { updateContent() }
                function onPaneIndexChanged() { updateContent() }
                function onDelegateObjectNameChanged() { updateContent() }
            }
        }
    }
}
