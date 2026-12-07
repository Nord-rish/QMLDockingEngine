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
    property string icon: ""
    property string content: ""
    property string closeBehavior: "close"
    required property bool selected
    required property bool closable
    property bool pinned: false
    property bool groupLocked: false
    property bool supportsSplit: false
    property var allowedTargets: []
    property string splitMode: "none"
    required property var metrics
    required property int index
    required property int tabCount
    required property QtObject dragState
    required property var dropTargets
    required property var groupTargets
    property Item overflowViewport: null
    property real overflowPosition: 0
    property real maximumTabWidth: region === "editor" ? 220 : 120
    property Item focusItem: tabButton

    implicitWidth: Math.min(tabLayout.implicitWidth, maximumTabWidth)
    implicitHeight: tabLayout.implicitHeight
    opacity: dragState.active && dragState.sourceItemId === itemId ? 0.65 : 1
    function ensureVisibleInOverflowViewport() {
        if (!selected || !overflowViewport)
            return
        if (region === "sidebar") {
            if (overflowPosition < overflowViewport.contentY)
                overflowViewport.contentY = overflowPosition
            else if (overflowPosition + height >
                     overflowViewport.contentY + overflowViewport.height)
                overflowViewport.contentY = overflowPosition + height - overflowViewport.height
        } else {
            if (overflowPosition < overflowViewport.contentX)
                overflowViewport.contentX = overflowPosition
            else if (overflowPosition + width >
                     overflowViewport.contentX + overflowViewport.width)
                overflowViewport.contentX = overflowPosition + width - overflowViewport.width
        }
    }
    onSelectedChanged: if (selected)
        ensureVisibleInOverflowViewport()
    Component.onCompleted: {
        dragState.registerTab(root)
        if (selected)
            root.ensureVisibleInOverflowViewport()
    }
    Component.onDestruction: dragState.unregisterTab(root)

    DragHandler {
        id: dragHandler
        target: null
        acceptedDevices: PointerDevice.Mouse
        acceptedButtons: Qt.LeftButton
        cursorShape: active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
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
                    root.title,
                    root.icon,
                    root.allowedTargets,
                    centroid.scenePosition.x,
                    centroid.scenePosition.y
                )
                return
            }
            if (!root.dragState.active || root.dragState.sourceItemId !== root.itemId)
                return
            const releasePosition = centroid.scenePosition
            const tabTargetInfo = root.dragState.tabAt(releasePosition)
            const tabTarget = tabTargetInfo ? tabTargetInfo.tab : null
            const sameRegionTarget = tabTarget && tabTarget.region === root.region &&
                                     tabTarget.groupId === root.groupId ? tabTarget : null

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
                dragState.finishDrop(
                    accepted,
                    targetEditorGroup.dockGroupLocked
                        ? "Drop rejected: target group is locked"
                        : "Drop rejected: the target group is too small or cannot be split here"
                )
                return
            }

            if (sameRegionTarget) {
                const after = tabTargetInfo.after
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

            if (tabTarget) {
                let targetGroup = null
                for (let i = 0; i < root.groupTargets.length; ++i) {
                    const candidate = root.groupTargets[i]
                    if (candidate && candidate.visible &&
                            candidate.dockRegion === tabTarget.region &&
                            candidate.dockGroupId === tabTarget.groupId) {
                        targetGroup = candidate
                        break
                    }
                }
                if (targetGroup) {
                    const after = tabTargetInfo.after
                    const insertionIndex = tabTarget.index + (after ? 1 : 0)
                    const dragState = root.dragState
                    dragState.active = false
                    const accepted = root.region === tabTarget.region
                        ? workbench.moveRegionItemToGroup(
                            root.region,
                            root.groupId,
                            root.itemId,
                            tabTarget.groupId,
                            insertionIndex
                        )
                        : workbench.dockItemToGroupAt(
                            root.region,
                            root.itemId,
                            tabTarget.region,
                            tabTarget.groupId,
                            insertionIndex,
                            targetGroup.dockDropWidth,
                            targetGroup.height
                        )
                    dragState.finishDrop(
                        accepted,
                        targetGroup.dockGroupLocked
                            ? "Drop rejected: target group is locked"
                            : "Drop rejected: the target group is too small or cannot accept this tab"
                    )
                    return
                }
            }

            if (targetEditorGroup && targetEditorGroup.dockTabStripItem &&
                    root.dragState.tabStripTailDrop(
                        targetEditorGroup.dockTabStripItem, releasePosition
                    )) {
                const dragState = root.dragState
                dragState.active = false
                const accepted = root.region === targetEditorGroup.dockRegion
                    ? root.groupId === targetEditorGroup.dockGroupId
                      ? workbench.moveRegionGroupItemToEnd(
                            root.region, root.groupId, root.itemId
                        )
                      : workbench.moveRegionItemToGroup(
                            root.region,
                            root.groupId,
                            root.itemId,
                            targetEditorGroup.dockGroupId
                        )
                    : workbench.dockItemToGroupAt(
                        root.region,
                        root.itemId,
                        targetEditorGroup.dockRegion,
                        targetEditorGroup.dockGroupId,
                        -1,
                        targetEditorGroup.dockDropWidth,
                        targetEditorGroup.height
                    )
                dragState.finishDrop(
                    accepted,
                    targetEditorGroup.dockGroupLocked
                        ? "Drop rejected: target group is locked"
                        : "Drop rejected: the target group is too small or cannot accept this tab"
                )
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
                dragState.finishDrop(
                    accepted,
                    targetEditorGroup.dockGroupLocked
                        ? "Drop rejected: target group is locked"
                        : "Drop rejected: the target group is too small"
                )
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

    TapHandler {
        acceptedButtons: Qt.RightButton
        onTapped: tabMenu.popup()
    }

    Menu {
        id: tabMenu

        MenuItem {
            objectName: "close-other-tabs-" + root.region + "-" + root.itemId
            text: "Close Others"
            Accessible.name: text
            enabled: root.tabCount > 1
            onTriggered: workbench.closeOtherRegionGroupItems(root.region, root.groupId, root.itemId)
        }

        MenuItem {
            objectName: "close-tab-group-" + root.region + "-" + root.groupId
            text: "Close Group"
            Accessible.name: text
            onTriggered: workbench.closeRegionGroup(root.region, root.groupId, root.itemId)
        }

        MenuItem {
            objectName: "move-group-to-sidebar-" + root.region + "-" + root.groupId
            text: "Move Group to Primary Sidebar"
            Accessible.name: text
            visible: root.region !== "sidebar"
            onTriggered: workbench.moveRegionGroupToRegion(root.region, root.groupId, "sidebar")
        }

        MenuItem {
            objectName: "move-group-to-secondary-" + root.region + "-" + root.groupId
            text: "Move Group to Secondary Sidebar"
            Accessible.name: text
            visible: root.region !== "secondary"
            onTriggered: workbench.moveRegionGroupToRegion(root.region, root.groupId, "secondary")
        }

        MenuItem {
            objectName: "move-group-to-editor-" + root.region + "-" + root.groupId
            text: "Move Group to Editor"
            Accessible.name: text
            visible: root.region !== "editor"
            onTriggered: workbench.moveRegionGroupToRegion(root.region, root.groupId, "editor")
        }

        MenuItem {
            objectName: "move-group-to-panel-" + root.region + "-" + root.groupId
            text: "Move Group to Panel"
            Accessible.name: text
            visible: root.region !== "panel"
            onTriggered: workbench.moveRegionGroupToRegion(root.region, root.groupId, "panel")
        }

        MenuItem {
            objectName: "hide-view-" + root.region + "-" + root.itemId
            text: "Hide View"
            Accessible.name: text
            onTriggered: workbench.setItemVisible(root.region, root.itemId, false)
        }

        MenuItem {
            objectName: "reset-group-location-" + root.region + "-" + root.groupId
            text: "Reset Location"
            Accessible.name: text
            onTriggered: workbench.resetRegionGroupLocation(root.region, root.groupId)
        }

        MenuItem {
            objectName: "toggle-maximize-group-" + root.region + "-" + root.groupId
            visible: root.region === "editor"
            checkable: true
            checked: workbench && workbench.maximizedEditorGroupId === root.groupId
            Accessible.checkable: true
            Accessible.checked: workbench && workbench.maximizedEditorGroupId === root.groupId
            text: workbench && workbench.maximizedEditorGroupId === root.groupId
                  ? "Restore Group" : "Maximize Group"
            Accessible.name: text
            onTriggered: workbench.toggleEditorGroupMaximized(root.groupId)
        }

        MenuItem {
            objectName: "equalize-group-sizes-" + root.region + "-" + root.groupId
            text: "Equalize Group Sizes"
            Accessible.name: text
            onTriggered: workbench.equalizeRegionGroup(root.region, root.groupId)
        }

        MenuItem {
            objectName: "toggle-lock-group-" + root.region + "-" + root.groupId
            checkable: true
            checked: root.groupLocked
            Accessible.checkable: true
            Accessible.checked: root.groupLocked
            text: root.groupLocked ? "Unlock Group" : "Lock Group"
            Accessible.name: text
            onTriggered: workbench.setRegionGroupLocked(
                root.region, root.groupId, !root.groupLocked
            )
        }

        MenuItem {
            objectName: "split-item-synchronized-" + root.region + "-" + root.itemId
            visible: root.region === "editor" && root.supportsSplit
            checkable: true
            checked: root.splitMode === "synchronized"
            Accessible.checkable: true
            Accessible.checked: root.splitMode === "synchronized"
            text: "Synchronized Panes"
            Accessible.name: "Show " + root.title + " in synchronized panes"
            onTriggered: workbench.setItemSplitMode(
                root.region, root.groupId, root.itemId, "synchronized"
            )
        }

        MenuItem {
            objectName: "split-item-independent-" + root.region + "-" + root.itemId
            visible: root.region === "editor" && root.supportsSplit
            checkable: true
            checked: root.splitMode === "independent"
            Accessible.checkable: true
            Accessible.checked: root.splitMode === "independent"
            text: "Independent Panes"
            Accessible.name: "Show " + root.title + " in independently navigable panes"
            onTriggered: workbench.setItemSplitMode(
                root.region, root.groupId, root.itemId, "independent"
            )
        }

        MenuItem {
            objectName: "split-item-single-" + root.region + "-" + root.itemId
            visible: root.region === "editor" && root.supportsSplit && root.splitMode !== "none"
            text: "Restore Single Pane"
            Accessible.name: "Restore " + root.title + " to a single pane"
            onTriggered: workbench.setItemSplitMode(root.region, root.groupId, root.itemId, "none")
        }
    }

    RowLayout {
        id: tabLayout
        anchors.fill: parent
        spacing: 0

        Button {
            id: tabButton
            Layout.fillWidth: true
            Layout.preferredHeight: root.metrics.tabButtonHeight
            leftPadding: root.metrics.tabButtonHorizontalPadding
            rightPadding: root.metrics.tabButtonHorizontalPadding
            text: root.icon ? root.icon + " " + root.title : root.title
            font.pixelSize: root.metrics.tabButtonFontSize
            contentItem: Label {
                text: tabButton.text
                font: tabButton.font
                color: tabButton.palette.buttonText
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }
            checkable: true
            checked: root.selected
            Accessible.role: Accessible.PageTab
            Accessible.checkable: true
            Accessible.checked: root.selected
            Accessible.name: root.title
            Accessible.description: root.region + " tab" +
                                    (root.groupLocked ? ", locked group" : "") +
                                    (root.selected ? ", selected" : ", not selected")
            Keys.onPressed: function(event) {
                if (event.key === Qt.Key_Menu ||
                        (event.key === Qt.Key_F10 && (event.modifiers & Qt.ShiftModifier))) {
                    tabMenu.popup()
                    event.accepted = true
                    return
                }
                const vertical = root.region === "sidebar"
                const previousKey = vertical ? Qt.Key_Up : Qt.Key_Left
                const nextKey = vertical ? Qt.Key_Down : Qt.Key_Right
                if (event.key === Qt.Key_W && (event.modifiers & Qt.ControlModifier)) {
                    const dragState = root.dragState
                    const region = root.region
                    const groupId = root.groupId
                    const itemId = root.itemId
                    const closed = workbench.closeRegionGroupItem(region, groupId, itemId)
                    event.accepted = true
                    if (closed)
                        Qt.callLater(function() {
                            const hasGroupTab = dragState.tabTargets.some(function(tab) {
                                return tab && tab.region === region && tab.groupId === groupId &&
                                       tab.selected && tab.focusItem && tab.focusItem.visible
                            })
                            if (hasGroupTab) {
                                dragState.focusTab(region, groupId, "")
                                return
                            }
                            const hasRegionTab = dragState.tabTargets.some(function(tab) {
                                return tab && tab.region === region && tab.selected &&
                                       tab.focusItem && tab.focusItem.visible
                            })
                            if (hasRegionTab) {
                                dragState.focusTab(region, "", "")
                                return
                            }
                            for (let i = 0; i < dragState.regionGroupTargets.length; ++i) {
                                const group = dragState.regionGroupTargets[i]
                                if (group && group.dockRegion === region && group.visible &&
                                        dragState.focusGroupContent(region, group.dockGroupId))
                                    break
                            }
                        })
                    return
                }
                if (event.key === previousKey || event.key === nextKey) {
                    const direction = event.key === previousKey ? -1 : 1
                    if ((event.modifiers & Qt.AltModifier) && !(event.modifiers & Qt.ControlModifier)) {
                        const dragState = root.dragState
                        const region = root.region
                        const groupId = root.groupId
                        const itemId = root.itemId
                        const moved = workbench.moveRegionGroupItem(
                            region, groupId, itemId, root.index + direction
                        )
                        if (moved)
                            Qt.callLater(function() {
                                dragState.focusTab(region, groupId, itemId)
                            })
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
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.metrics.tabActionButtonHeight
            checkable: true
            checked: root.pinned
            text: root.pinned ? "●" : "○"
            Accessible.name: root.pinned ? "Unpin " + root.title : "Pin " + root.title
            ToolTip.visible: hovered
            ToolTip.text: Accessible.name
            onClicked: workbench.setItemPinned(root.region, root.groupId, root.itemId, !root.pinned)
        }

        ToolButton {
            objectName: "move-tab-left-" + root.region + "-" + root.itemId
            visible: root.region === "editor"
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.metrics.tabActionButtonHeight
            text: "‹"
            enabled: root.index > 0
            Accessible.name: "Move " + root.title + " left"
            ToolTip.visible: hovered
            ToolTip.text: "Move tab left"
            onClicked: workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index - 1)
        }

        ToolButton {
            objectName: "move-tab-right-" + root.region + "-" + root.itemId
            visible: root.region === "editor"
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.metrics.tabActionButtonHeight
            text: "›"
            enabled: root.index < root.tabCount - 1
            Accessible.name: "Move " + root.title + " right"
            ToolTip.visible: hovered
            ToolTip.text: "Move tab right"
            onClicked: workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index + 1)
        }

        ToolButton {
            objectName: "close-tab-" + root.region + "-" + root.itemId
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.metrics.tabActionButtonHeight
            text: "×"
            enabled: root.closable
            visible: root.closeBehavior !== "none"
            Accessible.name: (root.closeBehavior === "hide" ? "Hide " : "Close ") + root.title
            ToolTip.visible: hovered
            ToolTip.text: root.closeBehavior === "hide"
                          ? "Hide view"
                          : enabled ? "Close tab" : "Keep at least one tab open"
            onClicked: workbench.closeRegionGroupItem(root.region, root.groupId, root.itemId)
        }
    }

}
