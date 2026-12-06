import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    objectName: "dock-tab-" + region + "-" + itemId

    required property string region
    property string groupId: ""
    required property string itemId
    required property string title
    required property bool selected
    required property bool closable
    property bool pinned: false
    property bool preview: false
    required property int index
    required property int tabCount
    required property QtObject dragState
    required property var dropTargets
    required property var groupTargets
    property Item focusItem: tabButton

    implicitWidth: tabLayout.implicitWidth
    implicitHeight: tabLayout.implicitHeight
    opacity: dragState.active && dragState.sourceItemId === itemId ? 0.65 : 1
    Component.onCompleted: dragState.registerTab(root)
    Component.onDestruction: dragState.unregisterTab(root)

    DragHandler {
        id: dragHandler
        target: null
        acceptedButtons: Qt.LeftButton
        onCanceled: root.dragState.cancelDrag()
        onCentroidChanged: {
            if (active) {
                root.dragState.sceneX = centroid.scenePosition.x
                root.dragState.sceneY = centroid.scenePosition.y
            }
        }
        onActiveChanged: {
            if (active) {
                root.dragState.beginDrag(
                    root.region,
                    root.itemId,
                    root.groupId,
                    centroid.scenePosition.x,
                    centroid.scenePosition.y
                )
                return
            }
            if (!root.dragState.active || root.dragState.sourceItemId !== root.itemId)
                return
            const releasePosition = centroid.scenePosition
            let sameRegionTarget = null
            const tabs = root.dragState.tabTargets
            for (let i = 0; i < tabs.length; ++i) {
                const candidate = tabs[i]
                if (!candidate || candidate.region !== root.region || candidate.groupId !== root.groupId || candidate === root)
                    continue
                const localPosition = candidate.mapFromItem(null, releasePosition)
                if (localPosition.x < 0 || localPosition.y < 0 || localPosition.x > candidate.width || localPosition.y > candidate.height)
                    continue
                sameRegionTarget = candidate
                break
            }

            let targetEditorGroup = null
            let targetOrientation = ""
            let targetBefore = false
            for (let i = 0; i < root.groupTargets.length; ++i) {
                const target = root.groupTargets[i]
                if (!target || !target.visible)
                    continue
                const groupPosition = target.mapFromItem(null, releasePosition)
                if (groupPosition.x < 0 || groupPosition.y < 0 || groupPosition.x > target.width || groupPosition.y > target.height)
                    continue
                const splitArea = target.dockDropArea || target
                const localPosition = splitArea.mapFromItem(null, releasePosition)
                if (localPosition.x >= 0 && localPosition.y >= 0 &&
                        localPosition.x <= splitArea.width && localPosition.y <= splitArea.height) {
                    const horizontalEdge = Math.min(localPosition.x, splitArea.width - localPosition.x) / splitArea.width
                    const verticalEdge = Math.min(localPosition.y, splitArea.height - localPosition.y) / splitArea.height
                    if (verticalEdge < 0.2) {
                        targetOrientation = "vertical"
                        targetBefore = localPosition.y < splitArea.height / 2
                    } else if (horizontalEdge < 0.2) {
                        targetOrientation = "horizontal"
                        targetBefore = localPosition.x < splitArea.width / 2
                    }
                }
                targetEditorGroup = target
                break
            }
            if (targetEditorGroup && targetOrientation) {
                const dragState = root.dragState
                dragState.active = false
                const accepted = workbench.dockItemToGroup(
                    root.region,
                    root.itemId,
                    targetEditorGroup.dockRegion,
                    targetEditorGroup.dockGroupId,
                    targetOrientation,
                    targetBefore,
                    targetEditorGroup.dockDropWidth,
                    targetEditorGroup.height
                )
                dragState.finishDrop(accepted, "Drop rejected: the target group is too small or cannot be split here")
                return
            }

            if (sameRegionTarget) {
                const position = sameRegionTarget.mapFromItem(null, releasePosition)
                const after = root.region === "sidebar"
                              ? position.y >= sameRegionTarget.height / 2
                              : position.x >= sameRegionTarget.width / 2
                const dragState = root.dragState
                dragState.active = false
                const accepted = workbench.dropRegionGroupItem(
                    root.region,
                    root.groupId,
                    root.itemId,
                    sameRegionTarget.itemId,
                    after
                )
                dragState.finishDrop(accepted, "Tab reorder was rejected")
                return
            }

            if (targetEditorGroup) {
                const dragState = root.dragState
                dragState.active = false
                const accepted = workbench.dockItemToGroup(
                    root.region,
                    root.itemId,
                    targetEditorGroup.dockRegion,
                    targetEditorGroup.dockGroupId,
                    "",
                    false,
                    targetEditorGroup.dockDropWidth,
                    targetEditorGroup.height
                )
                dragState.finishDrop(accepted, "Drop rejected: the target group is too small")
                return
            }

            let targetRegion = ""
            let targetWidth = 0
            let targetHeight = 0
            for (let i = 0; i < root.dropTargets.length; ++i) {
                const target = root.dropTargets[i]
                if (!target || target.dockRegion === root.region || !target.visible)
                    continue
                const localPosition = target.mapFromItem(null, releasePosition)
                if (localPosition.x >= 0 && localPosition.y >= 0 && localPosition.x <= target.width && localPosition.y <= target.height) {
                    targetRegion = target.dockRegion
                    targetWidth = target.width
                    targetHeight = target.height
                    break
                }
            }
            if (targetRegion) {
                const dragState = root.dragState
                dragState.active = false
                const accepted = workbench.moveItemToRegion(root.region, root.itemId, targetRegion, targetWidth, targetHeight)
                dragState.finishDrop(accepted, "Drop rejected: the target region is too small or must keep a tab open")
            } else {
                root.dragState.finishDrop(false, "No valid docking target")
            }
        }
    }

    RowLayout {
        id: tabLayout
        anchors.fill: parent
        spacing: 0

        Button {
            id: tabButton
            Layout.fillWidth: true
            text: root.title
            checkable: true
            checked: root.selected
            font.italic: root.preview
            Accessible.name: root.title
            Accessible.description: root.region + " tab"
            Keys.onPressed: function(event) {
                const vertical = root.region === "sidebar"
                const previousKey = vertical ? Qt.Key_Up : Qt.Key_Left
                const nextKey = vertical ? Qt.Key_Down : Qt.Key_Right
                if (event.key === Qt.Key_W && (event.modifiers & Qt.ControlModifier)) {
                    workbench.closeRegionGroupItem(root.region, root.groupId, root.itemId)
                    event.accepted = true
                    return
                }
                if (event.key === previousKey || event.key === nextKey) {
                    const direction = event.key === previousKey ? -1 : 1
                    if ((event.modifiers & Qt.AltModifier) && !(event.modifiers & Qt.ControlModifier)) {
                        workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index + direction)
                    } else {
                        const nextIndex = root.index + direction
                        for (let i = 0; i < root.dragState.tabTargets.length; ++i) {
                            const candidate = root.dragState.tabTargets[i]
                            if (candidate && candidate.region === root.region && candidate.groupId === root.groupId && candidate.index === nextIndex) {
                                workbench.selectRegionGroupItem(root.region, root.groupId, candidate.itemId)
                                root.dragState.focusTab(root.region, root.groupId, candidate.itemId)
                                break
                            }
                        }
                    }
                    event.accepted = true
                }
            }
            onClicked: workbench.selectRegionGroupItem(root.region, root.groupId, root.itemId)
        }

        ToolButton {
            objectName: "pin-tab-" + root.region + "-" + root.itemId
            visible: root.region === "editor"
            text: root.pinned ? "●" : "○"
            Accessible.name: root.pinned ? "Unpin " + root.title : "Pin " + root.title
            ToolTip.visible: hovered
            ToolTip.text: Accessible.name
            onClicked: workbench.setItemPinned(root.region, root.groupId, root.itemId, !root.pinned)
        }

        ToolButton {
            objectName: "promote-tab-" + root.region + "-" + root.itemId
            visible: root.region === "editor" && root.preview
            text: "P"
            Accessible.name: "Promote preview " + root.title
            ToolTip.visible: hovered
            ToolTip.text: "Keep preview tab"
            onClicked: workbench.promotePreview(root.region, root.groupId, root.itemId)
        }

        ToolButton {
            text: "‹"
            enabled: root.index > 0
            Accessible.name: "Move " + root.title + " left"
            ToolTip.visible: hovered
            ToolTip.text: "Move tab left"
            onClicked: workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index - 1)
        }

        ToolButton {
            text: "›"
            enabled: root.index < root.tabCount - 1
            Accessible.name: "Move " + root.title + " right"
            ToolTip.visible: hovered
            ToolTip.text: "Move tab right"
            onClicked: workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index + 1)
        }

        ToolButton {
            text: "×"
            enabled: root.closable
            Accessible.name: "Close " + root.title
            ToolTip.visible: hovered
            ToolTip.text: enabled ? "Close tab" : "Keep at least one tab open"
            onClicked: workbench.closeRegionGroupItem(root.region, root.groupId, root.itemId)
        }
    }

}
