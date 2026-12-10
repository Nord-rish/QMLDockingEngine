import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes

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
    property real maximumTabWidth: region === "editor" ? 220 : 120
    property Item focusItem: tabButton
    property var appearance: null
    property Item tabStripArea: null
    property bool iconOnly: false
    property bool inlineCloseVisible: !root.themed || root.region !== "panel"
    property bool showSelection: selected
    property bool activeGroup: true
    property bool previousTabSelected: false
    property bool focusTracked: false
    readonly property bool themed: !!appearance
    readonly property bool hot: hover.hovered || tabButton.visualFocus
    readonly property bool sidebarTab: region === "sidebar"
    readonly property bool connectedTab: themed && !iconOnly && !sidebarTab && !!appearance.connected
    readonly property color connectedSurface: connectedTab ? appearance.connected.surface : "transparent"
    readonly property bool hasLabelIcon: icon !== "" && (connectedTab || region !== "panel")
    readonly property real labelInset: connectedTab ? 16 : region === "panel" ? 10 : metrics.tabButtonHorizontalPadding
    readonly property real actionWidth: inlineCloseVisible && closeBehavior !== "none" ? metrics.tabActionButtonWidth : 0
    readonly property real fittedWidth: Math.ceil(labelMetrics.advanceWidth) + labelInset + (hasLabelIcon ? 22 : 0) +
                                        (connectedTab ? (actionWidth ? actionWidth + 4 : labelInset) : actionWidth || 10)
    signal tabSelected()

    implicitWidth: Math.min(tabLayout.implicitWidth, maximumTabWidth)
    implicitHeight: tabLayout.implicitHeight
    opacity: dragState && dragState.active && dragState.sourceItemId === itemId ? 0.65 : 1
    Component.onCompleted: if (dragState) dragState.registerTab(root)
    Component.onDestruction: if (dragState) dragState.unregisterTab(root)

    TextMetrics {
        id: labelMetrics
        text: root.title
        font: tabButton.font
    }

    HoverHandler { id: hover }

    Rectangle {
        anchors.fill: parent
        visible: root.themed && !root.iconOnly && !root.connectedTab
        color: !root.themed ? "transparent" : root.sidebarTab
               ? root.selected ? root.appearance.listSelection : root.hot ? root.appearance.hover : "transparent"
               : root.region === "panel" ? "transparent"
               : root.selected ? root.appearance.activeBackground : root.hot ? root.appearance.tabHover : root.appearance.background

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            height: 1
            visible: root.region === "editor" && root.selected
            color: !root.themed ? "transparent" : root.activeGroup ? root.appearance.accent : root.appearance.border
        }
        Rectangle {
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            width: 1
            visible: root.region === "editor"
            color: root.themed ? root.appearance.border : "transparent"
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            visible: root.region === "editor"
            color: !root.themed ? "transparent" : root.selected ? root.appearance.activeBackground : root.appearance.border
        }
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            anchors.bottom: parent.bottom
            height: 1
            visible: root.selected && root.region === "panel"
            color: root.themed ? root.appearance.accent : "transparent"
        }
    }

    Rectangle {
        objectName: "dock-" + root.region + "-tab-cap-" + root.itemId
        anchors.fill: parent
        visible: root.connectedTab && root.selected
        color: root.connectedSurface
        border.color: root.themed ? root.appearance.border : "transparent"
        topLeftRadius: 7
        topRightRadius: 7
        bottomLeftRadius: 0
        bottomRightRadius: 0
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 7
            color: parent.color
        }
        TabShoulder {
            anchors.right: parent.left
            anchors.bottom: parent.bottom
            visible: root.index > 0
        }
        TabShoulder {
            anchors.left: parent.right
            anchors.bottom: parent.bottom
            transform: Scale { origin.x: 3.5; xScale: -1 }
        }
    }

    component TabShoulder: Item {
        width: 7
        height: 7
        Shape {
            anchors.fill: parent
            ShapePath {
                strokeWidth: -1
                fillColor: root.connectedSurface
                startX: 0; startY: 7
                PathArc { x: 7; y: 0; radiusX: 7; radiusY: 7; direction: PathArc.Counterclockwise }
                PathLine { x: 7; y: 7 }
                PathLine { x: 0; y: 7 }
            }
            ShapePath {
                strokeColor: root.themed ? root.appearance.border : "transparent"
                strokeWidth: 1
                fillColor: "transparent"
                startX: 0; startY: 6.5
                PathArc { x: 6.5; y: 0; radiusX: 6.5; radiusY: 6.5; direction: PathArc.Counterclockwise }
            }
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        height: 16
        width: 1
        visible: root.connectedTab && root.index > 0 && !root.selected && !root.previousTabSelected
        color: root.themed ? root.appearance.border : "transparent"
    }

    DragHandler {
        id: dragHandler
        target: null
        enabled: !!root.dragState && (active || root.dragState.canDragTab(root.region, root.groupId, root.itemId))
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
                    dragState.dropWidth(targetEditorGroup, targetOrientation),
                    dragState.dropHeight(targetEditorGroup, targetOrientation)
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
                    const accepted = workbench.dockItemToGroupAt(
                        root.region, root.itemId, tabTarget.region, tabTarget.groupId,
                        insertionIndex, dragState.dropWidth(targetGroup, ""), dragState.dropHeight(targetGroup, "")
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
                const sameGroup = root.region === targetEditorGroup.dockRegion &&
                                  root.groupId === targetEditorGroup.dockGroupId
                const accepted = sameGroup
                    ? workbench.moveRegionGroupItemToEnd(root.region, root.groupId, root.itemId)
                    : workbench.dockItemToGroupAt(
                        root.region,
                        root.itemId,
                        targetEditorGroup.dockRegion,
                        targetEditorGroup.dockGroupId,
                        -1,
                        dragState.dropWidth(targetEditorGroup, ""),
                        dragState.dropHeight(targetEditorGroup, "")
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
                    dragState.dropWidth(targetEditorGroup, ""),
                    dragState.dropHeight(targetEditorGroup, "")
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
            visible: root.themed && root.region === "editor"
            text: root.pinned ? qsTr("Unpin Tab") : qsTr("Pin Tab")
            onTriggered: workbench.setItemPinned(root.region, root.groupId, root.itemId, !root.pinned)
        }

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

        Basic.Button {
            id: tabButton
            Layout.fillWidth: true
            Layout.preferredHeight: root.iconOnly ? root.height : root.themed && !root.sidebarTab
                                    ? root.appearance.stripHeight(root.region) : root.metrics.tabButtonHeight
            leftPadding: root.iconOnly ? 0 : root.themed ? root.labelInset : root.metrics.tabButtonHorizontalPadding
            rightPadding: root.iconOnly ? 0 : root.connectedTab ? (root.actionWidth ? 0 : root.labelInset)
                        : root.themed ? (root.actionWidth ? 0 : 10) : root.metrics.tabButtonHorizontalPadding
            text: root.iconOnly ? "" : root.themed ? root.title
                  : root.icon ? root.icon + "  " + root.title : root.title
            font.pixelSize: root.themed && !root.connectedTab && root.region === "panel" ? 11 : root.metrics.tabButtonFontSize
            font.weight: root.connectedTab && root.selected ? Font.DemiBold : Font.Normal
            ToolTip.text: root.title
            ToolTip.visible: root.iconOnly && hovered
            ToolTip.delay: 500
            background: Rectangle {
                implicitHeight: root.themed ? (root.sidebarTab ? 24 : 32) : 24
                implicitWidth: 30
                radius: root.themed ? 0 : 3
                color: root.themed ? "transparent" : tabButton.down ? tabButton.palette.mid
                       : tabButton.checked || tabButton.hovered ? tabButton.palette.midlight : tabButton.palette.button
                border.width: tabButton.visualFocus ? 1 : 0
                border.color: root.themed ? root.appearance.accent : tabButton.palette.highlight
            }
            contentItem: Item {
                implicitHeight: tabLabel.implicitHeight
                implicitWidth: tabLabel.implicitWidth + (fileIcon.visible ? 22 : 0)
                Label {
                    id: fileIcon
                    visible: root.themed && !root.iconOnly && root.hasLabelIcon
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    text: visible ? root.icon : ""
                    font.pixelSize: 16
                    color: root.title.endsWith(".json") ? "#e8ab53" : "#519aba"
                    horizontalAlignment: Text.AlignHCenter
                }
                Label {
                    id: tabLabel
                    anchors.fill: parent
                    anchors.leftMargin: fileIcon.visible ? 22 : 0
                    text: tabButton.text
                    font: tabButton.font
                    color: !root.themed ? tabButton.palette.buttonText
                           : root.selected && (root.connectedTab || (root.region === "editor" && root.activeGroup)) ? root.appearance.activeForeground
                           : root.selected || root.sidebarTab ? root.appearance.foreground : root.appearance.inactiveForeground
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
            }
            checkable: true
            checked: root.showSelection
            onActiveFocusChanged: if (activeFocus && root.focusTracked && root.dragState)
                root.dragState.noteTabFocus(root.region, root.groupId, root.itemId)
            Accessible.role: Accessible.PageTab
            Accessible.checkable: true
            Accessible.checked: root.showSelection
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
                                candidate.tabSelected()
                                root.dragState.focusTab(root.region, root.groupId, candidate.itemId)
                                break
                            }
                        }
                    }
                    event.accepted = true
                }
            }
            onClicked: {
                if (workbench.selectRegionGroupItem(root.region, root.groupId, root.itemId)) {
                    if (root.themed && root.region === "editor")
                        root.dragState.noteEditorGroup(root.groupId)
                    root.tabSelected()
                }
            }
        }

        ToolButton {
            objectName: "pin-tab-" + root.region + "-" + root.itemId
            visible: root.region === "editor" && !root.themed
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
            visible: root.region === "editor" && !root.themed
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
            visible: root.region === "editor" && !root.themed
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.metrics.tabActionButtonHeight
            text: "›"
            enabled: root.index < root.tabCount - 1
            Accessible.name: "Move " + root.title + " right"
            ToolTip.visible: hovered
            ToolTip.text: "Move tab right"
            onClicked: workbench.moveRegionGroupItem(root.region, root.groupId, root.itemId, root.index + 1)
        }

        Basic.ToolButton {
            id: closeButton
            objectName: "close-tab-" + root.region + "-" + root.itemId
            Layout.preferredWidth: root.metrics.tabActionButtonWidth
            Layout.preferredHeight: root.connectedTab ? 22 : root.metrics.tabActionButtonHeight
            Layout.rightMargin: root.connectedTab ? 4 : 0
            Layout.alignment: Qt.AlignVCenter
            opacity: !root.themed || root.selected || root.hot || visualFocus ? 1 : 0
            text: root.themed && root.pinned && !hovered ? "◆" : ""
            font.pixelSize: root.metrics.tabButtonFontSize
            padding: root.connectedTab ? 0 : 4
            contentItem: Item {
                implicitWidth: 16
                implicitHeight: 16

                CloseDockIcon {
                    anchors.centerIn: parent
                    visible: closeButton.text === ""
                    color: closeButton.palette.buttonText
                }
                Label {
                    anchors.fill: parent
                    visible: closeButton.text !== ""
                    text: closeButton.text
                    font: closeButton.font
                    color: closeButton.palette.buttonText
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
            background: Item {
                implicitWidth: 22
                implicitHeight: 22
                Rectangle {
                    anchors.centerIn: parent
                    width: root.connectedTab ? 22 : parent.width
                    height: root.connectedTab ? 22 : parent.height
                    radius: 4
                    color: closeButton.hovered || closeButton.visualFocus
                           ? (root.themed ? root.appearance.hover : closeButton.palette.midlight) : "transparent"
                }
            }
            enabled: root.closable
            visible: root.closeBehavior !== "none" && !root.iconOnly && root.inlineCloseVisible
            Accessible.name: (root.closeBehavior === "hide" ? "Hide " : "Close ") + root.title
            ToolTip.visible: hovered
            ToolTip.text: root.closeBehavior === "hide"
                          ? "Hide view"
                          : enabled ? "Close tab" : "Keep at least one tab open"
            onClicked: workbench.closeRegionGroupItem(root.region, root.groupId, root.itemId)
        }
    }

}
