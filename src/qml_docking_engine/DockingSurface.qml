import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Item {
    id: window
    objectName: "Main"
    required property var workbench
    required property var presentation
    property var hostWindow: Window.window
    property Component contentDelegate: null
    property var metrics: presentation ? presentation.metrics : null
    property bool systemReducedMotion: presentation.reducedMotion
    property real overflowScrollbarHeight: 6
    property real insertionLineThickness: 2 / Math.max(1, Screen.devicePixelRatio)
    property real minimumWidth: Math.max(720,
                            (workbench && workbench.sidebarVisible ? workbench.sidebarMinimumWidth : 0) +
                            (workbench && workbench.secondaryVisible ? workbench.secondaryMinimumWidth : 0) + 6 +
                            centerMinimumWidth)
    property real minimumHeight: Math.max(480,
                            Math.max(Math.max(sidebarTree ? sidebarTree.minimumHeight : 0,
                                              secondaryTree ? secondaryTree.minimumHeight : 0),
                                       centerMinimumHeight + 30))
    implicitWidth: minimumWidth
    implicitHeight: minimumHeight
    property var editorTree: workbench ? JSON.parse(workbench.editorTreeJson) : null
    property var sidebarTree: workbench ? JSON.parse(workbench.sidebarTreeJson) : null
    property var secondaryTree: workbench ? JSON.parse(workbench.secondaryTreeJson) : null
    property var panelTree: workbench ? JSON.parse(workbench.panelTreeJson) : null
    property real centeredEditorMaxWidth: 960
    property bool panelHorizontal: workbench && (workbench.panelPosition === "left" || workbench.panelPosition === "right")
    property real panelAlignmentWidthFactor: workbench && workbench.panelPosition === "bottom" && workbench.panelAlignment !== "justify"
                                             ? 0.7 : 1
    property real centerMinimumWidth: !workbench || !workbench.centerEditorEnabled ? 0
                                      : workbench.panelVisible && workbench.panelMaximized
                                      ? (panelTree ? panelTree.minimumWidth : 0)
                                      : workbench.panelVisible
                                      ? (panelHorizontal
                                          ? (editorTree ? editorTree.minimumWidth : 0) + (panelTree ? panelTree.minimumWidth : 0) + 2
                                          : Math.max(editorTree ? editorTree.minimumWidth : 0,
                                                     panelTree ? panelTree.minimumWidth / panelAlignmentWidthFactor : 0))
                                      : (editorTree ? editorTree.minimumWidth : 0)
    property real centerMinimumHeight: !workbench || !workbench.centerEditorEnabled ? 0
                                       : workbench.panelVisible && workbench.panelMaximized
                                       ? (panelTree ? panelTree.minimumHeight : 0)
                                       : workbench.panelVisible
                                       ? (panelHorizontal
                                          ? Math.max(editorTree ? editorTree.minimumHeight : 0,
                                                     panelTree ? panelTree.minimumHeight : 0)
                                          : (editorTree ? editorTree.minimumHeight : 0) + (panelTree ? panelTree.minimumHeight : 0) + 2)
                                       : (editorTree ? editorTree.minimumHeight : 0)

    function nodeContainsGroup(node, groupId) {
        if (!node)
            return false
        if (node.type === "group")
            return node.id === groupId
        const children = node.children || []
        for (let i = 0; i < children.length; ++i) {
            if (nodeContainsGroup(children[i], groupId))
                return true
        }
        return false
    }

    function assignItemContent(item, itemData, region, groupId, paneIndex) {
        if (!item)
            return
        const dockItem = itemData || ({})
        item.dockItem = itemData
        item.dockItemId = dockItem.id || ""
        item.dockRegion = region
        item.dockGroupId = groupId
        item.dockPaneIndex = paneIndex
        item.objectName = "active-content-" + region + "-" + groupId +
                          (paneIndex >= 0 ? "-pane-" + paneIndex : "")
    }

    function alignToDevicePixel(value) {
        const scale = Math.max(1, Screen.devicePixelRatio)
        return Math.round(value * scale) / scale
    }


    function alignItemPosition(item, x, y) {
        const scenePosition = item.mapToItem(null, x, y)
        const alignedScenePosition = Qt.point(
            alignToDevicePixel(scenePosition.x), alignToDevicePixel(scenePosition.y)
        )
        return item.mapFromItem(null, alignedScenePosition)
    }

    QtObject {
        id: dockDragState
        objectName: "dock-drag-state"
        property bool active: false
        property bool groupDrag: false
        property string sourceRegion: ""
        property string sourceItemId: ""
        property string sourceGroupId: ""
        property string sourceTitle: ""
        property string sourceIcon: ""
        property var sourceAllowedTargets: []
        property real sceneX: 0
        property real sceneY: 0
        property var regionGroupTargets: []
        property var tabTargets: []
        property var dockRegionTargets: []
        property string feedback: ""
        property string focusedRegion: ""
        property string focusedGroupId: ""
        property string focusedItemId: ""

        function beginDrag(region, itemId, groupId, title, icon, allowedTargets, x, y) {
            feedback = ""
            feedbackTimer.stop()
            groupDrag = false
            sourceRegion = region
            sourceItemId = itemId
            sourceGroupId = groupId
            sourceTitle = title
            sourceIcon = icon
            sourceAllowedTargets = allowedTargets || []
            sceneX = x
            sceneY = y
            active = true
        }

        function beginGroupDrag(region, groupId, title, x, y) {
            feedback = ""
            feedbackTimer.stop()
            groupDrag = true
            sourceRegion = region
            sourceItemId = ""
            sourceGroupId = groupId
            sourceTitle = title
            sourceIcon = ""
            sourceAllowedTargets = []
            sceneX = x
            sceneY = y
            active = true
        }

        function tabStripTailDrop(strip, position) {
            if (!active || groupDrag || !strip ||
                    sourceAllowedTargets.indexOf(strip.region) < 0 ||
                    strip.width <= 0 || strip.height <= 0)
                return false
            const local = strip.mapFromItem(null, position)
            const trailingSpace = strip.region === "sidebar" ? 0 : 40
            if (local.x < 0 || local.y < 0 || local.x > strip.width + trailingSpace ||
                    local.y > strip.height)
                return false

            let lastTab = null
            for (let i = 0; i < tabTargets.length; ++i) {
                const candidate = tabTargets[i]
                if (candidate && candidate.visible && candidate.region === strip.region &&
                        candidate.groupId === strip.groupId &&
                        (!lastTab || candidate.index > lastTab.index))
                    lastTab = candidate
            }
            if (!lastTab)
                return true
            const trailingEdge = strip.region === "sidebar"
                                 ? lastTab.mapToItem(strip, lastTab.width, lastTab.height).y
                                 : lastTab.mapToItem(strip, lastTab.width, lastTab.height / 2).x
            return strip.region === "sidebar"
                   ? local.y >= trailingEdge : local.x >= trailingEdge
        }

        function tabAt(scenePosition) {
            if (!active || groupDrag)
                return null
            let nearest = null
            let nearestDistance = Number.POSITIVE_INFINITY
            for (let i = tabTargets.length - 1; i >= 0; --i) {
                const candidate = tabTargets[i]
                if (!candidate || !candidate.visible || candidate.itemId === sourceItemId ||
                        sourceAllowedTargets.indexOf(candidate.region) < 0)
                    continue
                const position = candidate.mapFromItem(null, scenePosition)
                if (position.x >= 0 && position.y >= 0 &&
                        position.x <= candidate.width && position.y <= candidate.height)
                    return {
                        tab: candidate,
                        position: position,
                        after: candidate.region === "sidebar"
                               ? position.y >= candidate.height / 2
                               : position.x >= candidate.width / 2,
                    }

                const strip = candidate.tabStripArea
                if (!strip || !strip.visible)
                    continue
                const stripPosition = strip.mapFromItem(null, scenePosition)
                const trailingSpace = strip.region === "sidebar" ? 0 : 40
                if (stripPosition.x < 0 || stripPosition.y < 0 ||
                        stripPosition.x > strip.width + trailingSpace ||
                        stripPosition.y > strip.height)
                    continue
                const center = candidate.mapToItem(
                    strip, candidate.width / 2, candidate.height / 2
                )
                const coordinate = strip.region === "sidebar" ? stripPosition.y : stripPosition.x
                const centerCoordinate = strip.region === "sidebar" ? center.y : center.x
                const distance = Math.abs(coordinate - centerCoordinate)
                if (distance < nearestDistance) {
                    nearestDistance = distance
                    nearest = {
                        tab: candidate,
                        position: position,
                        after: coordinate >= centerCoordinate,
                    }
                }
            }
            return nearest
        }

        function tabInsertionAt(strip, scenePosition) {
            if (!active || groupDrag || !strip ||
                    sourceAllowedTargets.indexOf(strip.region) < 0)
                return null
            const target = tabAt(scenePosition)
            const targetTab = target && target.tab.region === strip.region &&
                              target.tab.groupId === strip.groupId ? target : null
            const vertical = strip.region === "sidebar"
            if (targetTab) {
                const tabPosition = targetTab.tab.mapToItem(strip, 0, 0)
                return {
                    region: strip.region,
                    groupId: strip.groupId,
                    vertical: vertical,
                    position: vertical
                               ? tabPosition.y + (targetTab.after ? targetTab.tab.height : 0)
                               : tabPosition.x + (targetTab.after ? targetTab.tab.width : 0),
                }
            }
            if (!tabStripTailDrop(strip, scenePosition))
                return null
            let lastTab = null
            for (let i = 0; i < tabTargets.length; ++i) {
                const candidate = tabTargets[i]
                if (candidate && candidate.visible && candidate.region === strip.region &&
                        candidate.groupId === strip.groupId &&
                        (!lastTab || candidate.index > lastTab.index))
                    lastTab = candidate
            }
            if (!lastTab)
                return {region: strip.region, groupId: strip.groupId, vertical: vertical, position: 0}
            const tabPosition = lastTab.mapToItem(strip, 0, 0)
            return {
                region: strip.region,
                groupId: strip.groupId,
                vertical: vertical,
                position: vertical ? tabPosition.y + lastTab.height
                                   : tabPosition.x + lastTab.width,
            }
        }

        function dropGroup(region, groupId, releasePosition) {
            if (!active || !groupDrag || sourceRegion !== region || sourceGroupId !== groupId)
                return
            for (let i = 0; i < dockRegionTargets.length; ++i) {
                const target = dockRegionTargets[i]
                if (!target || target.dockRegion === region || !target.visible)
                    continue
                const local = target.mapFromItem(null, releasePosition)
                if (local.x < 0 || local.y < 0 || local.x > target.width || local.y > target.height)
                    continue
                let targetWidth = target.width
                if (target.dockRegion === "panel" && workbench.panelPosition === "bottom")
                    targetWidth *= window.panelAlignmentWidthFactor
                const accepted = workbench.moveRegionGroupToRegion(
                    region, groupId, target.dockRegion, targetWidth, target.height
                )
                finishDrop(accepted, "Group move rejected: the target region is too small")
                return
            }
            const workbenchPosition = workbenchSplit.mapFromItem(null, releasePosition)
            if (workbenchPosition.x < 0 || workbenchPosition.y < 0 ||
                    workbenchPosition.x > workbenchSplit.width ||
                    workbenchPosition.y > workbenchSplit.height) {
                const floatingId = workbench.detachRegionGroup(
                    region,
                    groupId,
                    (window.hostWindow ? window.hostWindow.x : 0) + releasePosition.x,
                    (window.hostWindow ? window.hostWindow.y : 0) + releasePosition.y
                )
                finishDrop(floatingId !== "", "Floating drop rejected: this group cannot be detached")
                return
            }
            finishDrop(false, "No valid group docking target")
        }

        function finishDrop(accepted, message) {
            active = false
            groupDrag = false
            feedback = accepted ? "" : message
            if (feedback.length > 0)
                feedbackTimer.restart()
        }

        function cancelDrag() {
            if (!active)
                return
            active = false
            groupDrag = false
            feedback = "Drag cancelled"
            feedbackTimer.restart()
        }

        function focusRegion(region) {
            if (!workbench || !workbench.regionEnabled(region))
                return
            if (region === "sidebar" && !workbench.sidebarVisible)
                workbench.setRegionVisible("sidebar", true)
            else if (region === "secondary" && !workbench.secondaryVisible)
                workbench.setRegionVisible("secondary", true)
            else if (region === "panel" && !workbench.panelVisible)
                workbench.setRegionVisible("panel", true)
            focusedRegion = region
            focusTab(region, "", "")
        }

        function focusTab(region, groupId, itemId) {
            focusedRegion = region
            focusedGroupId = groupId
            focusedItemId = itemId
            Qt.callLater(function() {
                for (let i = 0; i < dockDragState.tabTargets.length; ++i) {
                    const tab = dockDragState.tabTargets[i]
                    if (tab && tab.region === region && (!groupId || tab.groupId === groupId) &&
                            (!itemId || tab.itemId === itemId) && (itemId || tab.selected) &&
                            tab.focusItem && tab.focusItem.visible) {
                        focusedGroupId = tab.groupId
                        focusedItemId = tab.itemId
                        tab.focusItem.forceActiveFocus(Qt.OtherFocusReason)
                        focusedRegion = region
                        return
                    }
                }
            })
        }

        function focusGroupContent(region, groupId) {
            for (let i = 0; i < regionGroupTargets.length; ++i) {
                const group = regionGroupTargets[i]
                if (group && group.dockRegion === region && group.dockGroupId === groupId &&
                        group.visible && group.contentFocusItem) {
                    focusedRegion = region
                    focusedGroupId = groupId
                    group.contentFocusItem.forceActiveFocus(Qt.TabFocusReason)
                    return true
                }
            }
            return false
        }

        function focusGroupTab(region, groupId) {
            for (let i = 0; i < tabTargets.length; ++i) {
                const tab = tabTargets[i]
                if (tab && tab.region === region && tab.groupId === groupId && tab.selected &&
                        tab.focusItem && tab.focusItem.visible) {
                    focusedRegion = region
                    focusedGroupId = groupId
                    focusedItemId = tab.itemId
                    tab.focusItem.forceActiveFocus(Qt.TabFocusReason)
                    return true
                }
            }
            return false
        }

        function moveFocusedItem(targetRegion) {
            if (!focusedItemId || !focusedRegion) {
                finishDrop(false, "Focus a tab before moving it")
                return
            }
            if (!workbench.regionEnabled(targetRegion)) {
                finishDrop(false, "The destination region is disabled")
                return
            }
            if (targetRegion === "sidebar" && !workbench.sidebarVisible)
                workbench.setRegionVisible("sidebar", true)
            else if (targetRegion === "secondary" && !workbench.secondaryVisible)
                workbench.setRegionVisible("secondary", true)
            else if (targetRegion === "panel" && !workbench.panelVisible)
                workbench.setRegionVisible("panel", true)
            Qt.callLater(function() {
                for (let i = 0; i < dockDragState.regionGroupTargets.length; ++i) {
                    const target = dockDragState.regionGroupTargets[i]
                    if (!target || target.dockRegion !== targetRegion || !target.visible)
                        continue
                    const accepted = workbench.dockItemToGroup(
                        focusedRegion,
                        focusedItemId,
                        targetRegion,
                        target.dockGroupId,
                        "",
                        false,
                        target.dockDropWidth,
                        target.height
                    )
                    finishDrop(accepted, "Keyboard move rejected: the target region cannot accept this tab")
                    if (accepted)
                        focusTab(targetRegion, target.dockGroupId, focusedItemId)
                    return
                }
                finishDrop(false, "No visible target group for keyboard move")
            })
        }

        function splitFocusedEditor(orientation, before) {
            if (!workbench.centerEditorEnabled || focusedRegion !== "editor" ||
                    !focusedGroupId || !focusedItemId) {
                finishDrop(false, "Focus an editor tab before splitting")
                return
            }
            const target = regionGroupTargets.find(function(group) {
                return group.dockRegion === "editor" && group.dockGroupId === focusedGroupId && group.visible
            })
            if (!target) {
                finishDrop(false, "No visible editor group to split")
                return
            }
            const accepted = workbench.dockItemToGroup(
                "editor",
                focusedItemId,
                "editor",
                focusedGroupId,
                orientation,
                before,
                target.dockDropWidth,
                target.height
            )
            finishDrop(accepted, "Keyboard split rejected: the group is too small or has one tab")
            if (accepted)
                focusTab("editor", "", focusedItemId)
        }

        function moveFocusedEditorToNeighbor(direction) {
            if (!workbench.centerEditorEnabled || focusedRegion !== "editor" ||
                    !focusedGroupId || !focusedItemId) {
                finishDrop(false, "Focus an editor tab before moving it to a group")
                return
            }
            const sourceGroupId = focusedGroupId
            const itemId = focusedItemId
            const targetGroupId = workbench.neighboringGroup("editor", sourceGroupId, direction)
            if (!targetGroupId) {
                finishDrop(false, "No editor group " + direction + " of the focused group")
                return
            }
            const accepted = workbench.moveRegionItemToGroup(
                "editor", sourceGroupId, itemId, targetGroupId
            )
            finishDrop(accepted, "Keyboard group move was rejected")
            if (accepted)
                Qt.callLater(function() { dockDragState.focusTab("editor", targetGroupId, itemId) })
        }

        function openMoveToGroupMenu() {
            if (!focusedItemId || !focusedRegion) {
                finishDrop(false, "Focus a tab before choosing a destination group")
                return
            }
            keyboardMoveToGroupMenu.open()
        }

        function moveFocusedItemToGroup(targetRegion, targetGroupId) {
            if (!focusedItemId || !focusedRegion || !targetRegion || !targetGroupId) {
                finishDrop(false, "Focus a tab and choose a destination group")
                return
            }
            if (!workbench.regionEnabled(targetRegion)) {
                finishDrop(false, "The destination region is disabled")
                return
            }
            const sourceRegion = focusedRegion
            const sourceGroupId = focusedGroupId
            const itemId = focusedItemId
            const target = regionGroupTargets.find(function(group) {
                return group && group.dockRegion === targetRegion &&
                       group.dockGroupId === targetGroupId && group.visible
            })
            if (!target) {
                finishDrop(false, "The destination group is not visible")
                return
            }
            const accepted = workbench.dockItemToGroup(
                sourceRegion,
                itemId,
                targetRegion,
                targetGroupId,
                "",
                false,
                target.dockDropWidth,
                target.height
            )
            finishDrop(accepted, "Keyboard move to group was rejected")
            if (accepted)
                Qt.callLater(function() { dockDragState.focusTab(targetRegion, targetGroupId, itemId) })
        }

        function focusNextRegion() {
            const order = ["sidebar", "editor", "secondary", "panel"]
            const current = order.indexOf(focusedRegion)
            for (let offset = 1; offset <= order.length; ++offset) {
                const next = order[(current + offset + order.length) % order.length]
                if (workbench.regionEnabled(next) &&
                        ((next === "sidebar" && workbench.sidebarVisible) ||
                         (next === "secondary" && workbench.secondaryVisible) ||
                         (next === "panel" && workbench.panelVisible) ||
                         (next === "editor" && workbench.centerEditorEnabled))) {
                    focusRegion(next)
                    return
                }
            }
        }

        function registerRegionGroup(group) {
            let groups = regionGroupTargets.slice()
            if (groups.indexOf(group) < 0) {
                groups.push(group)
                regionGroupTargets = groups
            }
        }

        function unregisterRegionGroup(group) {
            let groups = regionGroupTargets.slice()
            const index = groups.indexOf(group)
            if (index >= 0) {
                groups.splice(index, 1)
                regionGroupTargets = groups
            }
        }

        function registerTab(tab) {
            let tabs = tabTargets.slice()
            if (tabs.indexOf(tab) < 0) {
                tabs.push(tab)
                tabTargets = tabs
            }
        }

        function unregisterTab(tab) {
            let tabs = tabTargets.slice()
            const index = tabs.indexOf(tab)
            if (index >= 0) {
                tabs.splice(index, 1)
                tabTargets = tabs
            }
        }

        function registerRegionPane(pane) {
            let panes = dockRegionTargets.slice()
            if (panes.indexOf(pane) < 0) {
                panes.push(pane)
                dockRegionTargets = panes
            }
        }

        function unregisterRegionPane(pane) {
            let panes = dockRegionTargets.slice()
            const index = panes.indexOf(pane)
            if (index >= 0) {
                panes.splice(index, 1)
                dockRegionTargets = panes
            }
        }

        function regionPane(region) {
            for (let i = 0; i < dockRegionTargets.length; ++i) {
                if (dockRegionTargets[i] && dockRegionTargets[i].dockRegion === region && dockRegionTargets[i].visible)
                    return dockRegionTargets[i]
            }
            return null
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.cancelDrag()
    }
    Shortcut {
        sequence: "Ctrl+1"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.focusRegion("editor")
    }
    Shortcut {
        sequence: "Ctrl+Shift+E"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.focusRegion("sidebar")
    }
    Shortcut {
        sequence: "Ctrl+2"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.focusRegion("secondary")
    }
    Shortcut {
        sequence: "Ctrl+J"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.focusRegion("panel")
    }
    Shortcut {
        sequence: "F6"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.focusNextRegion()
    }
    Shortcut {
        sequence: "Ctrl+Alt+1"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedItem("sidebar")
    }
    Shortcut {
        sequence: "Ctrl+Alt+2"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedItem("secondary")
    }
    Shortcut {
        sequence: "Ctrl+Alt+3"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedItem("panel")
    }
    Shortcut {
        sequence: "Ctrl+Alt+0"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedItem("editor")
    }
    Shortcut {
        sequence: "Ctrl+Alt+Left"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.splitFocusedEditor("horizontal", true)
    }
    Shortcut {
        sequence: "Ctrl+Alt+Right"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.splitFocusedEditor("horizontal", false)
    }
    Shortcut {
        sequence: "Ctrl+Alt+Up"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.splitFocusedEditor("vertical", true)
    }
    Shortcut {
        sequence: "Ctrl+Alt+Down"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.splitFocusedEditor("vertical", false)
    }
    Shortcut {
        sequence: "Ctrl+Alt+Shift+Left"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedEditorToNeighbor("left")
    }
    Shortcut {
        sequence: "Ctrl+Alt+Shift+Right"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedEditorToNeighbor("right")
    }
    Shortcut {
        sequence: "Ctrl+Alt+Shift+Up"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedEditorToNeighbor("up")
    }
    Shortcut {
        sequence: "Ctrl+Alt+Shift+Down"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.moveFocusedEditorToNeighbor("down")
    }
    Shortcut {
        sequence: "Ctrl+Alt+Shift+G"
        context: Qt.ApplicationShortcut
        onActivated: dockDragState.openMoveToGroupMenu()
    }
    Shortcut {
        sequence: "Ctrl+Alt+R"
        context: Qt.ApplicationShortcut
        onActivated: resetLayoutDialog.open()
    }

    Timer {
        id: feedbackTimer
        interval: 2200
        onTriggered: dockDragState.feedback = ""
    }

    Dialog {
        id: resetLayoutDialog
        objectName: "reset-layout-dialog"
        title: "Reset Layout"
        modal: true
        width: 360
        standardButtons: Dialog.NoButton
        onAccepted: workbench.resetLayout()
        contentItem: ColumnLayout {
            spacing: 16
            Label {
                Layout.fillWidth: true
                text: "Restore the default workbench layout?"
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    objectName: "cancel-layout-reset"
                    text: "Cancel"
                    Accessible.name: "Cancel layout reset"
                    onClicked: resetLayoutDialog.reject()
                }
                Button {
                    objectName: "confirm-layout-reset"
                    text: "Reset"
                    Accessible.name: "Confirm layout reset"
                    onClicked: resetLayoutDialog.accept()
                }
            }
        }
    }

    Menu {
        id: keyboardMoveToGroupMenu
        objectName: "keyboard-move-to-group-menu"
        title: "Move Focused Tab to Group"
        Repeater {
            model: dockDragState.regionGroupTargets
            delegate: MenuItem {
                required property var modelData
                objectName: "keyboard-move-to-group-" + modelData.dockRegion + "-" +
                            modelData.dockGroupId
                visible: modelData && modelData.visible
                enabled: visible && !(modelData.dockRegion === dockDragState.focusedRegion &&
                                      modelData.dockGroupId === dockDragState.focusedGroupId) &&
                         !modelData.dockGroupLocked
                text: modelData.dockRegion + " — " +
                      (modelData.nodeData && modelData.nodeData.activeTitle
                       ? modelData.nodeData.activeTitle : modelData.dockGroupId)
                Accessible.name: "Move focused tab to " + text
                Accessible.description: modelData.dockGroupLocked ? "Destination group is locked" : ""
                onTriggered: dockDragState.moveFocusedItemToGroup(
                    modelData.dockRegion, modelData.dockGroupId
                )
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ToolBar {
            Layout.fillWidth: true
            Accessible.name: "Workbench controls"
            RowLayout {
                anchors.fill: parent
                spacing: window.metrics.toolbarSpacing
                ToolButton {
                    objectName: "toggle-sidebar-button"
                    visible: workbench && workbench.regionEnabled("sidebar")
                    text: workbench && workbench.sidebarVisible ? "Hide Sidebar" : "Show Sidebar"
                    checkable: true
                    checked: workbench && workbench.sidebarVisible
                    Accessible.name: workbench && workbench.sidebarVisible
                                     ? "Hide primary sidebar" : "Show primary sidebar"
                    onClicked: workbench.toggleRegion("sidebar")
                }
                ToolButton {
                    id: restoreHiddenViewsButton
                    objectName: "restore-hidden-view-button"
                    visible: workbench && JSON.parse(workbench.hiddenViewsJson).some(
                        function(entry) { return workbench.regionEnabled(entry.region) }
                    )
                    text: "Restore Item"
                    Accessible.name: "Restore hidden dock item"
                    onClicked: restoreHiddenViewsMenu.popup()
                    Menu {
                        id: restoreHiddenViewsMenu
                        Repeater {
                            model: workbench ? JSON.parse(workbench.hiddenViewsJson) : []
                            delegate: MenuItem {
                                required property var modelData
                                objectName: "restore-view-" + modelData.region + "-" + modelData.itemId
                                text: modelData.title + " (" + modelData.region + ")"
                                Accessible.name: "Restore " + modelData.title + " in " + modelData.region
                                enabled: workbench.regionEnabled(modelData.region)
                                onTriggered: workbench.setItemVisible(
                                    modelData.region, modelData.itemId, true
                                )
                            }
                        }
                    }
                }
                ComboBox {
                    objectName: "sidebar-position-control"
                    visible: workbench && workbench.leftAreaEnabled && workbench.rightAreaEnabled
                    model: ["left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.sidebarPosition : "left")
                    Accessible.name: "Primary sidebar position"
                    onActivated: workbench.setSidebarPosition(currentText)
                }
                ToolButton {
                    objectName: "toggle-secondary-sidebar-button"
                    visible: workbench && workbench.regionEnabled("secondary")
                    text: workbench && workbench.secondaryVisible ? "Hide Secondary" : "Show Secondary"
                    checkable: true
                    checked: workbench && workbench.secondaryVisible
                    Accessible.name: workbench && workbench.secondaryVisible
                                     ? "Hide secondary sidebar" : "Show secondary sidebar"
                    onClicked: workbench.toggleRegion("secondary")
                }
                ToolButton {
                    objectName: "toggle-panel-button"
                    visible: workbench && workbench.panelAreaEnabled
                    text: workbench && workbench.panelVisible ? "Hide Panel" : "Show Panel"
                    checkable: true
                    checked: workbench && workbench.panelVisible
                    Accessible.name: workbench && workbench.panelVisible
                                     ? "Hide panel" : "Show panel"
                    onClicked: workbench.toggleRegion("panel")
                }
                ComboBox {
                    objectName: "panel-position-control"
                    visible: workbench && workbench.panelAreaEnabled
                    model: ["bottom", "top", "left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.panelPosition : "bottom")
                    Accessible.name: "Panel position"
                    onActivated: workbench.setPanelPosition(currentText)
                }
                ComboBox {
                    id: panelAlignmentControl
                    objectName: "panel-alignment-control"
                    visible: workbench && workbench.panelAreaEnabled && workbench.panelPosition === "bottom"
                    model: ["center", "justify", "left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.panelAlignment : "center")
                    Accessible.name: "Panel alignment"
                    onActivated: workbench.setPanelAlignment(currentText)
                }
                ToolButton {
                    objectName: "toggle-panel-maximize-button"
                    visible: workbench && workbench.panelAreaEnabled
                    text: workbench && workbench.panelMaximized ? "Restore Panel" : "Maximize Panel"
                    checkable: true
                    checked: workbench && workbench.panelMaximized
                    Accessible.name: workbench && workbench.panelMaximized
                                     ? "Restore panel" : "Maximize panel"
                    enabled: workbench && workbench.panelVisible
                    onClicked: workbench.setPanelMaximized(!workbench.panelMaximized)
                }
                ToolButton {
                    objectName: "centered-editor-layout-button"
                    visible: workbench && workbench.centerEditorEnabled
                    text: "Centered Editor"
                    checkable: true
                    checked: workbench && workbench.centeredEditorLayout
                    Accessible.name: "Centered editor layout"
                    Accessible.description: checked
                                             ? "Editor content is width-constrained and centered"
                                             : "Editor content fills its dock group"
                    onClicked: workbench.setCenteredEditorLayout(!workbench.centeredEditorLayout)
                }
                ToolButton {
                    objectName: "compact-mode-toggle-button"
                    text: "Compact Mode"
                    checkable: true
                    checked: presentation.compactMode
                    Accessible.name: "Compact workbench spacing"
                    Accessible.description: checked ? "Compact spacing enabled" : "Default spacing enabled"
                    onClicked: presentation.setCompactMode(!presentation.compactMode)
                }
                ToolButton {
                    objectName: "reset-layout-button"
                    visible: workbench && workbench.centerEditorEnabled
                    text: "Reset Layout"
                    Accessible.name: "Reset workbench layout"
                    onClicked: resetLayoutDialog.open()
                }
                Item { Layout.fillWidth: true }
                Label {
                    text: "QMLDockingEngine"
                    color: "#cccccc"
                    rightPadding: 12
                }
            }
        }

        SplitView {
            id: workbenchSplit
            orientation: Qt.Horizontal
            Layout.fillWidth: true
            Layout.fillHeight: true
            handle: Rectangle {
                objectName: "workbench-splitter-handle"
                implicitWidth: window.metrics.workbenchSplitterThickness
                implicitHeight: window.metrics.workbenchSplitterThickness
                color: SplitHandle.pressed ? "#007acc" : splitterHover.hovered ? "#666666" : "#3e3e42"
                Accessible.name: "Workbench region splitter"
                Accessible.role: Accessible.Splitter
                HoverHandler {
                    id: splitterHover
                    cursorShape: Qt.SizeHorCursor
                }
            }
            onResizingChanged: {
                if (!resizing && workbench) {
                    const sidebar = dockDragState.regionPane("sidebar")
                    const secondary = dockDragState.regionPane("secondary")
                    if (sidebar && sidebar.visible)
                        workbench.setRegionSize("sidebar", sidebar.width)
                    if (secondary && secondary.visible)
                        workbench.setRegionSize("secondary", secondary.width)
                }
            }

            Loader {
                id: secondaryLeftLoader
                property string region: "secondary"
                visible: workbench && workbench.leftAreaEnabled && workbench.secondaryVisible &&
                         workbench.sidebarPosition === "right"
                active: visible
                SplitView.preferredWidth: workbench ? workbench.secondaryWidth : 250
                SplitView.minimumWidth: workbench ? Math.max(120, workbench.secondaryMinimumWidth) : 120
                SplitView.minimumHeight: workbench ? workbench.secondaryMinimumHeight : 0
                SplitView.fillHeight: true
                sourceComponent: sideBarPaneComponent
                onLoaded: { item.region = region; item.active = visible }
                onVisibleChanged: if (item) item.active = visible
            }

            Loader {
                id: primaryLeftLoader
                property string region: "sidebar"
                visible: workbench && workbench.leftAreaEnabled && workbench.sidebarVisible &&
                         workbench.sidebarPosition === "left"
                active: visible
                SplitView.preferredWidth: workbench ? workbench.sidebarWidth : 250
                SplitView.minimumWidth: workbench ? Math.max(120, workbench.sidebarMinimumWidth) : 180
                SplitView.minimumHeight: workbench ? workbench.sidebarMinimumHeight : 0
                SplitView.fillHeight: true
                sourceComponent: sideBarPaneComponent
                onLoaded: { item.region = region; item.active = visible }
                onVisibleChanged: if (item) item.active = visible
            }

            Loader {
                id: centerLayoutLoader
                visible: workbench && workbench.centerEditorEnabled
                active: visible
                SplitView.minimumWidth: window.centerMinimumWidth
                SplitView.minimumHeight: window.centerMinimumHeight
                SplitView.fillWidth: true
                SplitView.fillHeight: true
                sourceComponent: centerSplitComponent
            }

            Loader {
                id: secondaryRightLoader
                property string region: "secondary"
                visible: workbench && workbench.rightAreaEnabled && workbench.secondaryVisible &&
                         workbench.sidebarPosition === "left"
                active: visible
                SplitView.preferredWidth: workbench ? workbench.secondaryWidth : 250
                SplitView.minimumWidth: workbench ? Math.max(120, workbench.secondaryMinimumWidth) : 120
                SplitView.minimumHeight: workbench ? workbench.secondaryMinimumHeight : 0
                SplitView.fillHeight: true
                sourceComponent: sideBarPaneComponent
                onLoaded: { item.region = region; item.active = visible }
                onVisibleChanged: if (item) item.active = visible
            }

            Loader {
                id: primaryRightLoader
                property string region: "sidebar"
                visible: workbench && workbench.rightAreaEnabled && workbench.sidebarVisible &&
                         workbench.sidebarPosition === "right"
                active: visible
                SplitView.preferredWidth: workbench ? workbench.sidebarWidth : 250
                SplitView.minimumWidth: workbench ? Math.max(120, workbench.sidebarMinimumWidth) : 180
                SplitView.minimumHeight: workbench ? workbench.sidebarMinimumHeight : 0
                SplitView.fillHeight: true
                sourceComponent: sideBarPaneComponent
                onLoaded: { item.region = region; item.active = visible }
                onVisibleChanged: if (item) item.active = visible
            }

        }

    }

    Rectangle {
        id: dockFeedback
        objectName: "dock-feedback"
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 20
        z: 200
        visible: dockDragState.feedback.length > 0
        width: feedbackLabel.implicitWidth + 32
        height: feedbackLabel.implicitHeight + 20
        radius: 4
        color: "#3c3c3c"
        border.color: "#75a7e8"
        Label {
            id: feedbackLabel
            objectName: "dock-feedback-label"
            anchors.centerIn: parent
            text: dockDragState.feedback
            Accessible.name: text
            Accessible.role: Accessible.AlertMessage
            color: "#ffffff"
        }
    }

    HoverHandler {
        objectName: "dock-drag-cursor-handler"
        enabled: dockDragState.active
        cursorShape: Qt.ClosedHandCursor
    }

    Rectangle {
        id: dockDragPreview
        objectName: "dock-tab-drag-preview"
        property point pointerPosition: window.mapFromItem(
            null, Qt.point(dockDragState.sceneX, dockDragState.sceneY)
        )
        visible: dockDragState.active
        z: 1000
        width: Math.min(Math.max(190, dragPreviewLabel.implicitWidth + 58), window.width - 16)
        height: 42
        x: Math.max(8, Math.min(window.width - width - 8, pointerPosition.x + 4))
        y: Math.max(8, Math.min(window.height - height - 8, pointerPosition.y + 4))
        radius: 6
        color: "#353942"
        border.color: "#75a7e8"
        border.width: 1
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 8
            Label {
                text: "⠿"
                color: "#75a7e8"
                font.pixelSize: 16
            }
            Label {
                id: dragPreviewLabel
                objectName: "dock-tab-drag-preview-label"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: (dockDragState.groupDrag ? "Group · " : "") +
                      (dockDragState.sourceIcon ? dockDragState.sourceIcon + "  " : "") +
                      (dockDragState.sourceTitle || dockDragState.sourceItemId)
                color: "#f1f1f1"
                font.pixelSize: 12
                font.bold: true
            }
        }
    }

    Component {
        id: sideBarPaneComponent
        Rectangle {
            id: sideBarPane
            property string region: "sidebar"
            property bool active: true
            property string dockRegion: region
            property var nodeData: region === "sidebar" ? window.sidebarTree : window.secondaryTree
            objectName: "region-" + region
            Accessible.name: region === "sidebar" ? "Primary Sidebar" : "Secondary Sidebar"
            Accessible.role: Accessible.Pane
            visible: active && workbench &&
                     (region === "sidebar" ? workbench.sidebarVisible : workbench.secondaryVisible)
            color: "#252526"

            Component.onCompleted: dockDragState.registerRegionPane(sideBarPane)
            Component.onDestruction: dockDragState.unregisterRegionPane(sideBarPane)
            onRegionChanged: {
                dockDragState.unregisterRegionPane(sideBarPane)
                dockDragState.registerRegionPane(sideBarPane)
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                Label {
                    text: sideBarPane.region === "sidebar" ? "PRIMARY SIDEBAR" : "SECONDARY SIDEBAR"
                    color: "#bbbbbb"
                    font.bold: true
                    font.pixelSize: window.metrics.sidebarHeadingFontSize
                    leftPadding: window.metrics.sidebarHeadingLeftPadding
                    rightPadding: window.metrics.sidebarHeadingRightPadding
                    topPadding: window.metrics.sidebarHeadingTopPadding
                    bottomPadding: window.metrics.sidebarHeadingBottomPadding
                }
                Loader {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    property string region: sideBarPane.region
                    property var nodeData: sideBarPane.nodeData
                    sourceComponent: editorNodeComponent
                    onLoaded: { item.region = region; item.nodeData = nodeData }
                    onRegionChanged: if (item) item.region = region
                    onNodeDataChanged: if (item) item.nodeData = nodeData
                }
            }
        }
    }

    Component {
        id: dockRegionPaneComponent
        Rectangle {
            id: regionPane
            property string region: "editor"
            property string dockRegion: region
            property var nodeData: region === "editor" ? window.editorTree : window.panelTree
            objectName: "region-" + region
            Accessible.name: region === "editor" ? "Editor Area" : "Panel"
            Accessible.role: Accessible.Pane
            visible: region !== "panel" || !workbench || workbench.panelVisible
            color: region === "editor" ? "#1e1e1e" : "#252526"

            Component.onCompleted: dockDragState.registerRegionPane(regionPane)
            Component.onDestruction: dockDragState.unregisterRegionPane(regionPane)
            onRegionChanged: {
                dockDragState.unregisterRegionPane(regionPane)
                dockDragState.registerRegionPane(regionPane)
            }

            Loader {
                anchors.fill: parent
                property string region: regionPane.region
                property var nodeData: regionPane.nodeData
                sourceComponent: editorNodeComponent
                onLoaded: { item.region = region; item.nodeData = nodeData }
                onRegionChanged: if (item) item.region = region
                onNodeDataChanged: if (item) item.nodeData = nodeData
            }
        }
    }

    Component {
        id: centerSplitComponent
        SplitView {
            id: centerSplit
            objectName: "center-split"
            property string region: "center"
            orientation: window.panelHorizontal ? Qt.Horizontal : Qt.Vertical
            handle: Rectangle {
                objectName: "center-splitter-handle"
                implicitWidth: window.metrics.panelSplitterThickness
                implicitHeight: window.metrics.panelSplitterThickness
                color: SplitHandle.pressed ? "#007acc" : splitterHover.hovered ? "#666666" : "#3e3e42"
                Accessible.name: "Editor and panel splitter"
                Accessible.role: Accessible.Splitter
                HoverHandler {
                    id: splitterHover
                    cursorShape: centerSplit.orientation === Qt.Horizontal ? Qt.SizeHorCursor : Qt.SizeVerCursor
                }
            }

            onResizingChanged: {
                if (!resizing && workbench && workbench.panelVisible) {
                    const panelPane = dockDragState.regionPane("panel")
                    if (panelPane)
                        workbench.setPanelExtent(orientation === Qt.Vertical ? "height" : "width",
                                                 orientation === Qt.Vertical ? panelPane.height : panelPane.width)
                }
            }

            Repeater {
                id: centerRegions
                model: workbench ? workbench.centerRegions : []
                delegate: Loader {
                    required property string modelData
                    property string region: modelData
                    visible: region === "panel"
                             ? (workbench ? workbench.panelVisible : true)
                             : (!workbench || !workbench.panelMaximized)
                    sourceComponent: dockRegionPaneComponent
                    SplitView.preferredWidth: region === "panel" && centerSplit.orientation === Qt.Horizontal &&
                                              workbench && !workbench.panelMaximized ? workbench.panelWidth : -1
                    SplitView.preferredHeight: region === "panel" && centerSplit.orientation === Qt.Vertical &&
                                               workbench && !workbench.panelMaximized ? workbench.panelHeight : -1
                    SplitView.minimumWidth: Math.max(120, region === "editor"
                                                      ? (window.editorTree ? window.editorTree.minimumWidth : 0)
                                                      : (window.panelTree ? window.panelTree.minimumWidth / window.panelAlignmentWidthFactor : 0))
                    SplitView.minimumHeight: Math.max(100, region === "editor"
                                                       ? (window.editorTree ? window.editorTree.minimumHeight : 0)
                                                       : (window.panelTree ? window.panelTree.minimumHeight : 0))
                    SplitView.fillWidth: workbench && workbench.panelMaximized ||
                                         centerSplit.orientation === Qt.Vertical || region === "editor"
                    SplitView.fillHeight: workbench && workbench.panelMaximized ||
                                          centerSplit.orientation === Qt.Horizontal || region === "editor"
                    onLoaded: item.region = region
                    onRegionChanged: if (item) item.region = region
                }
            }
        }
    }

    Component {
        id: editorNodeComponent
        Loader {
            property var nodeData: null
            property string region: "editor"
            sourceComponent: !nodeData ? null : nodeData.type === "group" ? editorGroupComponent : editorSplitComponent
            onLoaded: { item.region = region; item.nodeData = nodeData }
            onNodeDataChanged: if (item) item.nodeData = nodeData
            onRegionChanged: if (item) item.region = region
        }
    }

    Component {
        id: editorGroupComponent
        Rectangle {
            id: editorGroup
            property var nodeData: null
            property string region: "editor"
            property string dockGroupId: nodeData ? nodeData.id : ""
            property string dockRegion: region
            property bool dockGroupLocked: !!(nodeData && nodeData.locked)
            property string activeTitle: nodeData && typeof nodeData.activeTitle === "string"
                                         ? nodeData.activeTitle : ""
            property string activeContent: nodeData && typeof nodeData.activeContent === "string"
                                           ? nodeData.activeContent : ""
            property string activeItemId: nodeData && typeof nodeData.activeItemId === "string"
                                          ? nodeData.activeItemId : ""
            property var activeItemData: nodeData && nodeData.activeItem ? nodeData.activeItem : null
            property bool activeSupportsSplit: !!(nodeData && nodeData.activeSupportsSplit)
            property string activeSplitMode: nodeData && typeof nodeData.activeSplitMode === "string"
                                             ? nodeData.activeSplitMode : "none"
            property var activeActions: nodeData && Array.isArray(nodeData.activeActions)
                                        ? nodeData.activeActions : []
            property bool centeredContent: region === "editor" && workbench &&
                                           workbench.centeredEditorLayout
            property int centeredMotionDuration: window.systemReducedMotion ? 0 : 180
            property Item contentFocusItem: groupContentArea
            property bool bottomPanelAlignment: region === "panel" && workbench &&
                                                workbench.panelPosition === "bottom" && !workbench.panelMaximized
            property var dockTabStripItem: groupTabStrip.item
            property real contentWidth: bottomPanelAlignment && workbench.panelAlignment !== "justify"
                                        ? width * 0.7
                                        : centeredContent ? Math.min(width, window.centeredEditorMaxWidth) : width
            property real dockDropWidth: bottomPanelAlignment ? contentWidth : width
            property var dockDropArea: groupContentArea
            property real contentX: bottomPanelAlignment
                                    ? workbench.panelAlignment === "justify" || workbench.panelAlignment === "left"
                                      ? 0
                                      : workbench.panelAlignment === "right"
                                        ? width - contentWidth : (width - contentWidth) / 2
                                    : centeredContent ? (width - contentWidth) / 2 : 0
            function canSplit(orientation) {
                return workbench && dockDragState.active && !dockDragState.groupDrag &&
                       dockDragState.sourceItemId !== "" && workbench.canDockItemToGroup(
                           dockDragState.sourceRegion,
                           dockDragState.sourceItemId,
                           editorGroup.region,
                           editorGroup.dockGroupId,
                           orientation,
                           editorGroup.dockDropWidth,
                           editorGroup.height
                       )
            }
            objectName: region + "-group-" + dockGroupId
            Accessible.name: (region === "editor" ? "Editor" : region === "panel" ? "Panel" : "Sidebar") + " group"
            Accessible.role: Accessible.Grouping
            Accessible.description: workbench && workbench.maximizedEditorGroupId === dockGroupId
                                   ? "Maximized editor group"
                                   : dockGroupLocked ? "Locked dock group" : "Dock group"
            color: "#1e1e1e"

            onNodeDataChanged: {
                if (nodeData)
                    dockDragState.registerRegionGroup(editorGroup)
            }
            Component.onDestruction: dockDragState.unregisterRegionGroup(editorGroup)

            ColumnLayout {
                id: groupLayout
                objectName: "dock-content-" + editorGroup.region + "-" + editorGroup.dockGroupId
                x: editorGroup.contentX
                y: 0
                width: editorGroup.contentWidth
                height: editorGroup.height
                spacing: 0
                states: State {
                    name: "centered"
                    when: editorGroup.centeredContent
                    PropertyChanges {
                        target: groupLayout
                        x: editorGroup.contentX
                        width: editorGroup.contentWidth
                    }
                }
                transitions: Transition {
                    reversible: true
                    NumberAnimation {
                        properties: "x,width"
                        duration: editorGroup.centeredMotionDuration
                        easing.type: Easing.OutCubic
                    }
                }
                Loader {
                    id: groupTabStrip
                    Layout.fillWidth: true
                    Layout.rightMargin: editorGroup.region === "sidebar" ? 0 : 40
                    Layout.preferredHeight: editorGroup.region === "sidebar"
                                            ? (item ? item.implicitHeight : 0)
                                            : window.metrics.tabStripHeight + 1
                    property var nodeData: editorGroup.nodeData
                    property string region: editorGroup.region
                    property string groupId: editorGroup.dockGroupId
                    property real targetWidth: editorGroup.dockDropWidth
                    property real targetHeight: editorGroup.height
                    property bool groupLocked: editorGroup.dockGroupLocked
                    sourceComponent: region === "sidebar" ? verticalTabStripComponent : horizontalTabStripComponent
                    onLoaded: {
                        item.nodeData = nodeData
                        item.region = region
                        item.groupId = groupId
                        item.targetWidth = targetWidth
                        item.targetHeight = targetHeight
                        item.groupLocked = groupLocked
                    }
                    onNodeDataChanged: if (item) item.nodeData = nodeData
                    onRegionChanged: if (item) item.region = region
                    onGroupIdChanged: if (item) item.groupId = groupId
                    onTargetWidthChanged: if (item) item.targetWidth = targetWidth
                    onTargetHeightChanged: if (item) item.targetHeight = targetHeight
                    onGroupLockedChanged: if (item) item.groupLocked = groupLocked
                }
                Rectangle {
                    id: groupContentArea
                    objectName: "group-content-focus-" + editorGroup.region + "-" + editorGroup.dockGroupId
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    activeFocusOnTab: true
                    color: "#1e1e1e"
                    Accessible.role: Accessible.Pane
                    border.width: activeFocus ? 2 : 0
                    border.color: "#007acc"
                    Accessible.name: editorGroup.region + " group content"
                    Column {
                        visible: (editorGroup.region !== "editor" || !editorGroup.nodeData ||
                                  !editorGroup.activeSupportsSplit ||
                                  editorGroup.activeSplitMode === "none") && !window.contentDelegate
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 48, 640)
                        spacing: window.metrics.contentCardSpacing
                        Label {
                            width: parent.width
                            text: editorGroup.activeTitle.length > 0
                                  ? (editorGroup.region === "editor"
                                     ? editorGroup.activeTitle
                                     : editorGroup.activeTitle + " view") : ""
                            color: "#e5e5e5"
                            font.pixelSize: window.metrics.contentTitleFontSize
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                        }
                        Label {
                            objectName: "active-content-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            width: parent.width
                            text: editorGroup.activeContent.length > 0
                                  ? editorGroup.activeContent
                                  : editorGroup.region === "editor" ? "Editor group content" : "Docked view content"
                            color: "#999999"
                            horizontalAlignment: Text.AlignHCenter
                        }
                        RowLayout {
                            objectName: "item-toolbar-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            width: parent.width
                            spacing: window.metrics.itemToolbarSpacing
                            Repeater {
                                model: editorGroup.activeActions.filter(function(action) {
                                    return action.placement === "toolbar"
                                })
                                delegate: ToolButton {
                                    required property var modelData
                                    objectName: "dock-action-" + editorGroup.region + "-" +
                                                editorGroup.dockGroupId + "-" + modelData.id
                                    text: modelData.icon ? modelData.icon : modelData.title
                                    Accessible.name: modelData.title
                                    onClicked: workbench.triggerItemAction(
                                        editorGroup.region, editorGroup.activeItemId, modelData.id
                                    )
                                }
                            }
                            ToolButton {
                                objectName: "dock-action-overflow-" + editorGroup.region + "-" +
                                            editorGroup.dockGroupId
                                visible: editorGroup.activeActions.some(function(action) {
                                    return action.placement === "overflow"
                                })
                                text: "⋯"
                                Accessible.name: "More actions for " +
                                                (editorGroup.activeTitle.length > 0
                                                 ? editorGroup.activeTitle : "item")
                                Menu {
                                    id: itemActionsMenu
                                    Repeater {
                                        model: editorGroup.activeActions.filter(function(action) {
                                            return action.placement === "overflow"
                                        })
                                        delegate: MenuItem {
                                            required property var modelData
                                            objectName: "dock-action-menu-" + editorGroup.region + "-" +
                                                        editorGroup.dockGroupId + "-" + modelData.id
                                            text: modelData.title
                                            Accessible.name: modelData.title
                                            onTriggered: workbench.triggerItemAction(
                                                editorGroup.region,
                                                editorGroup.activeItemId,
                                                modelData.id
                                            )
                                        }
                                    }
                                }
                                onClicked: itemActionsMenu.popup()
                            }
                        }
                    }
                    Loader {
                        id: hostContentLoader
                        objectName: "host-content-loader-" + editorGroup.region + "-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        anchors.margins: 12
                        z: 2
                        visible: !!window.contentDelegate &&
                                 (editorGroup.region !== "editor" || !editorGroup.activeSupportsSplit ||
                                  editorGroup.activeSplitMode === "none")
                        active: visible
                        sourceComponent: window.contentDelegate
                        property var itemData: editorGroup.activeItemData
                        onLoaded: window.assignItemContent(
                            item, itemData, editorGroup.region, editorGroup.dockGroupId, -1
                        )
                        onItemDataChanged: if (item) window.assignItemContent(
                            item, itemData, editorGroup.region, editorGroup.dockGroupId, -1
                        )
                    }
                    RowLayout {
                        objectName: "item-split-panes-" + editorGroup.region + "-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        anchors.margins: 12
                        visible: editorGroup.region === "editor" &&
                                 editorGroup.activeSupportsSplit &&
                                 editorGroup.activeSplitMode !== "none"
                        spacing: 6
                        Repeater {
                            model: 2
                            delegate: Rectangle {
                                required property int index
                                objectName: "item-split-pane-" + editorGroup.region + "-" +
                                            editorGroup.dockGroupId + "-" + index
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                activeFocusOnTab: true
                                color: "#252526"
                                border.width: activeFocus ? 2 : 1
                                border.color: activeFocus ? "#007acc" : "#3e3e42"
                                Accessible.role: Accessible.Pane
                                Accessible.name: (editorGroup.activeTitle.length > 0
                                                   ? editorGroup.activeTitle : "Item") +
                                                  " pane " + (index + 1)
                                Accessible.description: editorGroup.activeSplitMode === "synchronized"
                                                        ? "Synchronized item pane"
                                                        : "Independently navigable item pane"
                                Keys.onPressed: function(event) {
                                    let direction = ""
                                    if (event.key === Qt.Key_Up)
                                        direction = "up"
                                    else if (event.key === Qt.Key_Down)
                                        direction = "down"
                                    else if (event.key === Qt.Key_Left)
                                        direction = "left"
                                    else if (event.key === Qt.Key_Right)
                                        direction = "right"
                                    else if (event.key === Qt.Key_PageUp)
                                        direction = "page-up"
                                    else if (event.key === Qt.Key_PageDown)
                                        direction = "page-down"
                                    if (direction !== "")
                                        event.accepted = workbench.navigateItemPane(
                                            editorGroup.region,
                                            editorGroup.activeItemId,
                                            index,
                                            direction
                                        )
                                }
                                Column {
                                    visible: !window.contentDelegate
                                    anchors.centerIn: parent
                                    width: Math.min(parent.width - 32, 560)
                                    spacing: 12
                                    Label {
                                        width: parent.width
                                        text: (editorGroup.activeTitle.length > 0
                                               ? editorGroup.activeTitle : "Item") +
                                              " — Pane " + (index + 1)
                                        color: "#e5e5e5"
                                        font.pixelSize: 20
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.activeContent
                                        color: "#999999"
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.activeSplitMode === "synchronized"
                                              ? "Synchronized navigation"
                                              : "Independent navigation"
                                        color: "#75a7e8"
                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                }
                                Loader {
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    visible: !!window.contentDelegate
                                    active: visible
                                    sourceComponent: window.contentDelegate
                                    property var itemData: editorGroup.activeItemData
                                    onLoaded: window.assignItemContent(
                                        item, itemData, editorGroup.region,
                                        editorGroup.dockGroupId, index
                                    )
                                    onItemDataChanged: if (item) window.assignItemContent(
                                        item, itemData, editorGroup.region,
                                        editorGroup.dockGroupId, index
                                    )
                                }
                            }
                        }
                    }
                    Item {
                        anchors.fill: parent
                        z: 100
                        visible: dockDragState.active && !dockDragState.groupDrag
                        Rectangle {
                            objectName: "split-preview-left-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            width: parent.width * 0.2
                            height: parent.height
                            visible: editorGroup.canSplit("horizontal")
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Left"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            objectName: "split-preview-right-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.8
                            width: parent.width * 0.2
                            height: parent.height
                            visible: editorGroup.canSplit("horizontal")
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Right"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            objectName: "split-preview-top-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.2
                            width: parent.width * 0.6
                            height: parent.height * 0.2
                            visible: editorGroup.canSplit("vertical")
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Top"; color: "white" }
                        }
                        Rectangle {
                            objectName: "split-preview-bottom-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.2
                            y: parent.height * 0.8
                            width: parent.width * 0.6
                            height: parent.height * 0.2
                            visible: editorGroup.canSplit("vertical")
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Bottom"; color: "white" }
                        }
                        Label {
                            anchors.centerIn: parent
                            text: "Drop in center to move into " + editorGroup.region
                            color: "white"
                            padding: 8
                            background: Rectangle { color: "#252526"; opacity: 0.9 }
                        }
                    }
                }
            }
            Rectangle {
                id: tabInsertionLine
                objectName: "tab-insertion-indicator-" +
                            editorGroup.region + "-" + editorGroup.dockGroupId
                property var insertion: dockDragState.tabInsertionAt(
                    editorGroup.dockTabStripItem,
                    Qt.point(dockDragState.sceneX, dockDragState.sceneY)
                )
                property point alignedPosition: window.alignItemPosition(
                    editorGroup,
                    groupLayout.x + groupTabStrip.x +
                    (insertion && !insertion.vertical ? insertion.position - width / 2 : 0),
                    groupLayout.y + groupTabStrip.y +
                    (insertion && insertion.vertical ? insertion.position - height / 2 : 0)
                )
                visible: insertion && insertion.region === editorGroup.region &&
                         insertion.groupId === editorGroup.dockGroupId
                x: alignedPosition.x
                y: alignedPosition.y
                width: insertion && insertion.vertical
                       ? window.alignToDevicePixel(groupTabStrip.width)
                       : window.insertionLineThickness
                height: insertion && insertion.vertical
                        ? window.insertionLineThickness
                        : window.alignToDevicePixel(groupTabStrip.height)
                z: 150
                color: "#75a7e8"
            }
            Item {
                id: horizontalGroupDragHandle
                objectName: editorGroup.region === "sidebar"
                            ? ""
                            : "drag-group-" + editorGroup.region + "-" + editorGroup.dockGroupId
                visible: editorGroup.region !== "sidebar"
                x: groupLayout.x + groupLayout.width - width
                y: 0
                z: 200
                width: 40
                height: 38
                Accessible.name: "Drag " + editorGroup.region + " group"
                Rectangle {
                    anchors.fill: parent
                    color: "#333333"
                }
                Label {
                    anchors.centerIn: parent
                    text: "⋮"
                    color: "#cccccc"
                }
                DragHandler {
                    target: null
                    acceptedButtons: Qt.LeftButton
                    cursorShape: active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    onCanceled: dockDragState.cancelDrag()
                    onCentroidChanged: {
                        if (active) {
                            dockDragState.sceneX = centroid.scenePosition.x
                            dockDragState.sceneY = centroid.scenePosition.y
                        }
                    }
                    onActiveChanged: {
                        if (active) {
                            dockDragState.beginGroupDrag(
                                editorGroup.region,
                                editorGroup.dockGroupId,
                                editorGroup.activeTitle,
                                centroid.scenePosition.x,
                                centroid.scenePosition.y
                            )
                        } else {
                            dockDragState.dropGroup(
                                editorGroup.region,
                                editorGroup.dockGroupId,
                                centroid.scenePosition
                            )
                        }
                    }
                }
            }

            DropArea {
                objectName: "external-drop-" + editorGroup.region + "-" + editorGroup.dockGroupId
                anchors.fill: parent
                z: 250
                keys: ["text/uri-list"]
                onEntered: function(drag) {
                    drag.accepted = workbench && workbench.regionEnabled(editorGroup.region)
                }
                onDropped: function(drop) {
                    const accepted = workbench.routeExternalDrop(
                        editorGroup.region, editorGroup.dockGroupId, drop.urls
                    )
                    drop.accepted = accepted
                    dockDragState.finishDrop(
                        accepted,
                        accepted ? "External payload forwarded to host" : "External drop target unavailable"
                    )
                }
            }
        }
    }

    Instantiator {
        id: floatingGroupWindows
        model: workbench ? JSON.parse(workbench.floatingGroupsJson) : []
        delegate: Window {
            id: floatingWindow
            required property var modelData
            property var floatingData: modelData
            objectName: "floating-window-" + floatingData.id
            visible: true
            width: floatingData.width
            height: floatingData.height
            x: floatingData.x
            y: floatingData.y
            minimumWidth: 320
            minimumHeight: 240
            title: floatingData.title
            onXChanged: workbench.setFloatingGroupBounds(floatingData.id, x, y, width, height)
            onYChanged: workbench.setFloatingGroupBounds(floatingData.id, x, y, width, height)
            onWidthChanged: workbench.setFloatingGroupBounds(floatingData.id, x, y, width, height)
            onHeightChanged: workbench.setFloatingGroupBounds(floatingData.id, x, y, width, height)
            onClosing: function(close) {
                close.accepted = workbench.redockFloatingGroup(
                    floatingData.id,
                    floatingData.sourceRegion,
                    floatingData.sourceGroupId,
                    0,
                    0
                )
            }
            ColumnLayout {
                anchors.fill: parent
                spacing: window.metrics.floatingWindowSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Repeater {
                        model: floatingWindow.floatingData.tabs
                        delegate: Button {
                            required property var modelData
                            checkable: true
                            checked: modelData.selected
                            text: modelData.title
                            Accessible.name: modelData.title
                            onClicked: workbench.selectFloatingItem(
                                floatingWindow.floatingData.id, modelData.itemId
                            )
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Button {
                        objectName: "dock-back-floating-" + floatingWindow.floatingData.id
                        text: "Dock Back"
                        Accessible.name: "Dock floating group back into " +
                                         floatingWindow.floatingData.sourceRegion
                        onClicked: workbench.redockFloatingGroup(
                            floatingWindow.floatingData.id,
                            floatingWindow.floatingData.sourceRegion,
                            floatingWindow.floatingData.sourceGroupId,
                            0,
                            0
                        )
                    }
                }
                Label {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.Wrap
                    Accessible.name: floatingWindow.floatingData.activeTitle + " content"
                    text: floatingWindow.floatingData.activeContent
                }
            }
        }
    }

    Component {
        id: horizontalTabStripComponent
        Item {
            id: horizontalStrip
            objectName: "tab-strip-" + region + "-" + groupId
            implicitHeight: window.metrics.tabStripHeight
            property var nodeData: null
            property string region: "editor"
            property string groupId: ""
            property real targetWidth: 0
            property real targetHeight: 0
            property bool groupLocked: false
            property real tabWidth: region === "editor" ? 220 : 120
            property string activeItemId: nodeData && nodeData.activeItemId
                                         ? nodeData.activeItemId : ""
            property bool overflowRequired: false
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            function updateOverflowState() {
                const buttonWidth = horizontalOverflowButton.visible
                                    ? horizontalOverflowButton.width : 0
                overflowRequired = horizontalTabsViewport.contentWidth >
                                   horizontalTabsViewport.width + buttonWidth + 0.5
            }
            function scheduleOverflowUpdate() {
                horizontalOverflowTimer.restart()
            }
            function ensureTabVisible(itemId) {
                if (!horizontalStrip.nodeData || !horizontalStrip.nodeData.tabs)
                    return
                let tabIndex = -1
                for (let i = 0; i < horizontalStrip.nodeData.tabs.length; ++i) {
                    if (JSON.parse(horizontalStrip.nodeData.tabs[i]).itemId === itemId) {
                        tabIndex = i
                        break
                    }
                }
                if (tabIndex < 0)
                    return
                const position = tabIndex * (horizontalStrip.tabWidth + window.metrics.horizontalTabSpacing)
                if (position < horizontalTabsViewport.contentX)
                    horizontalTabsViewport.contentX = position
                else if (position + horizontalStrip.tabWidth >
                         horizontalTabsViewport.contentX + horizontalTabsViewport.width)
                    horizontalTabsViewport.contentX = position + horizontalStrip.tabWidth - horizontalTabsViewport.width
            }
            function ensureActiveTabVisible() {
                ensureTabVisible(activeItemId)
            }
            property string pendingVisibleItemId: ""
            function scheduleActiveTabReveal() {
                pendingVisibleItemId = activeItemId
                horizontalRevealTimer.restart()
            }
            onActiveItemIdChanged: scheduleActiveTabReveal()
            onNodeDataChanged: scheduleActiveTabReveal()
            Component.onCompleted: {
                scheduleActiveTabReveal()
                scheduleOverflowUpdate()
            }
            Timer {
                id: horizontalRevealTimer
                interval: 0
                onTriggered: horizontalStrip.ensureTabVisible(horizontalStrip.pendingVisibleItemId)
            }
            Timer {
                id: horizontalOverflowTimer
                interval: 0
                onTriggered: horizontalStrip.updateOverflowState()
            }
            Item {
                id: horizontalTabScrollBar
                objectName: "tab-scrollbar-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                x: horizontalTabsViewport.x
                y: 0
                width: horizontalTabsViewport.width
                height: window.overflowScrollbarHeight
                z: 20
                visible: true
                enabled: horizontalStrip.overflowRequired
                opacity: horizontalStrip.overflowRequired ? 1 : 0
                Accessible.ignored: !horizontalStrip.overflowRequired
                property real size: horizontalTabsViewport.contentWidth > 0
                                    ? Math.min(1, horizontalTabsViewport.width /
                                               horizontalTabsViewport.contentWidth) : 1
                property real position: {
                    const scrollRange = horizontalTabsViewport.contentWidth - horizontalTabsViewport.width
                    return scrollRange > 0 ? horizontalTabsViewport.contentX / scrollRange : 0
                }
                property real thumbWidth: Math.min(width, Math.max(24, width * size))
                Accessible.name: "Horizontal tab strip scrollbar"

                Rectangle {
                    id: horizontalScrollThumb
                    objectName: "tab-scrollbar-thumb-" +
                                horizontalStrip.region + "-" + horizontalStrip.groupId
                    visible: horizontalStrip.overflowRequired
                    x: horizontalTabScrollBar.position *
                       Math.max(0, horizontalTabScrollBar.width - width)
                    anchors.verticalCenter: parent.verticalCenter
                    width: horizontalTabScrollBar.thumbWidth
                    height: 4
                    radius: 2
                    color: "#858585"
                    opacity: horizontalScrollArea.pressed || horizontalScrollArea.containsMouse
                             ? 0.85 : 0.5
                }
                MouseArea {
                    id: horizontalScrollArea
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton
                    hoverEnabled: true
                    preventStealing: true
                    cursorShape: Qt.SizeHorCursor
                    property real startContentX: 0
                    property real startMouseX: 0
                    onPressed: function(mouse) {
                        mouse.accepted = true
                        startContentX = horizontalTabsViewport.contentX
                        startMouseX = mouse.x
                        if (mouse.x < horizontalScrollThumb.x ||
                                mouse.x > horizontalScrollThumb.x + horizontalScrollThumb.width) {
                            const trackTravel = horizontalTabScrollBar.width - horizontalScrollThumb.width
                            const contentTravel = horizontalTabsViewport.contentWidth - horizontalTabsViewport.width
                            if (trackTravel > 0) {
                                startContentX = horizontalTabsViewport.clampContentX(
                                    (mouse.x - horizontalScrollThumb.width / 2) *
                                    contentTravel / trackTravel
                                )
                                horizontalTabsViewport.contentX = startContentX
                            }
                        }
                    }
                    onPositionChanged: function(mouse) {
                        if (!pressed)
                            return
                        const trackTravel = horizontalTabScrollBar.width - horizontalScrollThumb.width
                        const contentTravel = horizontalTabsViewport.contentWidth - horizontalTabsViewport.width
                        if (trackTravel > 0)
                            horizontalTabsViewport.contentX = horizontalTabsViewport.clampContentX(
                                startContentX + (mouse.x - startMouseX) * contentTravel / trackTravel
                            )
                    }
                }
            }
            RowLayout {
                id: horizontalTabControls
                anchors.fill: parent
                spacing: 0
            Item {
                id: horizontalTabsViewport
                objectName: "tab-viewport-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                property real contentX: 0
                property real contentWidth: horizontalTabsRow.implicitWidth
                function clampContentX(value) {
                    return Math.max(0, Math.min(contentWidth - width, value))
                }
                onContentWidthChanged: {
                    contentX = clampContentX(contentX)
                    horizontalStrip.scheduleOverflowUpdate()
                }
                onWidthChanged: {
                    contentX = clampContentX(contentX)
                    horizontalStrip.scheduleOverflowUpdate()
                }
                property real touchStartContentX: 0
                RowLayout {
                    id: horizontalTabsRow
                    height: horizontalTabsViewport.height
                    width: implicitWidth
                    x: -horizontalTabsViewport.contentX
                    spacing: window.metrics.horizontalTabSpacing
                    Repeater {
                        id: horizontalGroupTabs
                        model: horizontalStrip.nodeData ? horizontalStrip.nodeData.tabs : []
                        delegate: Item {
                            id: horizontalTabDelegate
                            required property string modelData
                            required property int index
                            property var tabData: JSON.parse(modelData)
                            property bool selected: tabData.selected
                            implicitWidth: horizontalStrip.tabWidth
                            Layout.preferredWidth: implicitWidth
                            Layout.fillHeight: true
                            DockTab {
                                id: tab
                                anchors.fill: parent
                                region: horizontalStrip.region
                                groupId: horizontalStrip.groupId
                                itemId: tabData.itemId
                                title: tabData.title
                                icon: tabData.icon
                                content: tabData.content
                                groupLocked: tabData.groupLocked
                                supportsSplit: tabData.supportsSplit
                                allowedTargets: tabData.allowedTargets
                                splitMode: tabData.splitMode
                                metrics: window.metrics
                                closeBehavior: tabData.closeBehavior
                                selected: tabData.selected
                                closable: tabData.closable
                                pinned: tabData.pinned
                                index: horizontalTabDelegate.index
                                tabCount: horizontalGroupTabs.count
                                dragState: dockDragState
                                dropTargets: dockDragState.dockRegionTargets
                                groupTargets: dockDragState.regionGroupTargets
                                overflowViewport: horizontalTabsViewport
                                overflowPosition: horizontalTabDelegate.x
                                maximumTabWidth: horizontalStrip.tabWidth
                            }
                            function ensureVisible() {
                                const position = horizontalTabDelegate.x
                                if (position < horizontalTabsViewport.contentX)
                                    horizontalTabsViewport.contentX = position
                                else if (position + width >
                                         horizontalTabsViewport.contentX + horizontalTabsViewport.width)
                                    horizontalTabsViewport.contentX = position + width - horizontalTabsViewport.width
                            }
                            onSelectedChanged: if (selected)
                                ensureVisible()
                            Component.onCompleted: if (selected)
                                ensureVisible()
                        }
                    }
                }
                WheelHandler {
                    enabled: horizontalTabsViewport.contentWidth > horizontalTabsViewport.width
                    target: null
                    onWheel: function(event) {
                        const delta = event.pixelDelta.x !== 0 ? event.pixelDelta.x
                                      : event.pixelDelta.y !== 0 ? event.pixelDelta.y
                                      : event.angleDelta.x !== 0 ? event.angleDelta.x
                                      : event.angleDelta.y
                        horizontalTabsViewport.contentX = Math.max(
                            0, Math.min(
                                horizontalTabsViewport.contentWidth - horizontalTabsViewport.width,
                                horizontalTabsViewport.contentX - delta
                            )
                        )
                        event.accepted = true
                    }
                }
                DragHandler {
                    acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                    target: null
                    onActiveChanged: if (active)
                        horizontalTabsViewport.touchStartContentX = horizontalTabsViewport.contentX
                    onTranslationChanged: if (active)
                        horizontalTabsViewport.contentX = horizontalTabsViewport.clampContentX(
                            horizontalTabsViewport.touchStartContentX - translation.x
                        )
                }
            }
            ToolButton {
                id: horizontalOverflowButton
                objectName: "tab-overflow-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                visible: horizontalStrip.overflowRequired
                text: "⋯"
                Layout.preferredWidth: 36
                Layout.fillHeight: true
                Accessible.name: "Show tabs in " + horizontalStrip.region + " group"
                Accessible.description: horizontalTabsViewport.contentWidth > horizontalTabsViewport.width
                                        ? "Some tabs are outside the visible strip; select any open tab"
                                        : "Select any open tab"
                ToolTip.visible: hovered
                ToolTip.text: "Select any open tab"
                onClicked: horizontalTabOverflowMenu.popup()
                Menu {
                    id: horizontalTabOverflowMenu
                    objectName: "tab-overflow-menu-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                    Repeater {
                        model: horizontalStrip.nodeData ? horizontalStrip.nodeData.tabs : []
                        delegate: MenuItem {
                            required property string modelData
                            required property int index
                            property var tabData: JSON.parse(modelData)
                            objectName: "tab-overflow-item-" + horizontalStrip.region + "-" +
                                        horizontalStrip.groupId + "-" + tabData.itemId
                            text: (tabData.pinned ? "● " : "") + tabData.title
                            checkable: true
                            checked: tabData.selected
                            Accessible.name: tabData.title + (checked ? ", selected" : "")
                            onTriggered: {
                                horizontalStrip.ensureTabVisible(tabData.itemId)
                                workbench.selectRegionGroupItem(
                                    horizontalStrip.region, horizontalStrip.groupId, tabData.itemId
                                )
                            }
                        }
                    }
                }
            }
            Menu {
                id: horizontalAddTabMenu
                MenuItem {
                    objectName: "add-new-tab-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                    text: "New Tab"
                    enabled: !horizontalStrip.groupLocked
                    onTriggered: workbench.addRegionGroupItem(
                        horizontalStrip.region, horizontalStrip.groupId, "", "New Tab"
                    )
                }
                MenuSeparator { visible: horizontalStrip.region === "editor" }
                MenuItem {
                    objectName: "add-tab-beside-" + horizontalStrip.groupId
                    visible: horizontalStrip.region === "editor"
                    text: "New Tab Beside"
                    Accessible.name: text
                    onTriggered: workbench.addRegionGroupItemBeside(
                            horizontalStrip.region,
                            horizontalStrip.groupId,
                            "",
                            "New Tab",
                            "horizontal",
                            false,
                            horizontalStrip.targetWidth,
                            horizontalStrip.targetHeight
                        )
                }
            }
            ToolButton {
                id: horizontalAddTabButton
                objectName: "add-tab-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                text: "+"
                Layout.fillHeight: true
                Accessible.name: "Add tab to " + horizontalStrip.region + " group"
                Accessible.description: horizontalStrip.groupLocked
                                         ? "Group locked; new dock items cannot be added"
                                         : "Add a new dock tab to this group"
                ToolTip.visible: hovered
                ToolTip.text: horizontalStrip.groupLocked ? "Group is locked" : "Add a tab"
                onClicked: horizontalAddTabMenu.popup()
            }
            }
        }
    }

    Component {
        id: verticalTabStripComponent
        ColumnLayout {
            id: verticalStrip
            objectName: "tab-strip-" + region + "-" + groupId
            property var nodeData: null
            property string region: "sidebar"
            property string groupId: ""
            property real targetWidth: 0
            property real targetHeight: 0
            property bool groupLocked: false
            property real maxTabViewportHeight: 320
            property string activeItemId: nodeData && nodeData.activeItemId
                                         ? nodeData.activeItemId : ""
            property bool overflowRequired: false
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            spacing: window.metrics.verticalTabSpacing
            function ensureTabVisible(itemId) {
                for (let i = 0; i < verticalGroupTabs.count; ++i) {
                    const delegate = verticalGroupTabs.itemAt(i)
                    if (!delegate || delegate.tabData.itemId !== itemId)
                        continue
                    const position = delegate.y
                    if (position < verticalTabsViewport.contentY)
                        verticalTabsViewport.contentY = position
                    else if (position + delegate.height >
                             verticalTabsViewport.contentY + verticalTabsViewport.height)
                        verticalTabsViewport.contentY = position + delegate.height - verticalTabsViewport.height
                    break
                }
            }
            function ensureActiveTabVisible() {
                ensureTabVisible(activeItemId)
            }
            function updateOverflowState() {
                const buttonExtent = verticalOverflowButton.visible
                                     ? verticalOverflowButton.height + verticalStrip.spacing : 0
                const availableWithoutButton = Math.min(
                    verticalStrip.maxTabViewportHeight,
                    verticalTabsViewport.height + buttonExtent
                )
                overflowRequired = verticalTabsViewport.contentHeight >
                                   availableWithoutButton + 0.5
            }
            function scheduleOverflowUpdate() {
                verticalOverflowTimer.restart()
            }
            property string pendingVisibleItemId: ""
            function scheduleActiveTabReveal() {
                pendingVisibleItemId = activeItemId
                verticalRevealTimer.restart()
            }
            onActiveItemIdChanged: scheduleActiveTabReveal()
            onNodeDataChanged: scheduleActiveTabReveal()
            Component.onCompleted: {
                scheduleActiveTabReveal()
                scheduleOverflowUpdate()
            }
            Timer {
                id: verticalRevealTimer
                interval: 0
                onTriggered: verticalStrip.ensureTabVisible(verticalStrip.pendingVisibleItemId)
            }
            Timer {
                id: verticalOverflowTimer
                interval: 0
                onTriggered: verticalStrip.updateOverflowState()
            }
            Item {
                id: verticalTabsViewport
                objectName: "tab-viewport-" + verticalStrip.region + "-" + verticalStrip.groupId
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                implicitHeight: Math.min(contentHeight, verticalStrip.maxTabViewportHeight)
                property real contentY: 0
                property real contentHeight: verticalTabsColumn.implicitHeight
                function clampContentY(value) {
                    return Math.max(0, Math.min(contentHeight - height, value))
                }
                onContentHeightChanged: {
                    contentY = clampContentY(contentY)
                    verticalStrip.scheduleOverflowUpdate()
                }
                onHeightChanged: {
                    contentY = clampContentY(contentY)
                    verticalStrip.scheduleOverflowUpdate()
                }
                property real touchStartContentY: 0
                ColumnLayout {
                    id: verticalTabsColumn
                    width: verticalTabsViewport.width
                    height: implicitHeight
                    y: -verticalTabsViewport.contentY
                    spacing: window.metrics.verticalTabSpacing
                    Repeater {
                        id: verticalGroupTabs
                        model: verticalStrip.nodeData ? verticalStrip.nodeData.tabs : []
                        delegate: Item {
                            id: verticalTabDelegate
                            required property string modelData
                            required property int index
                            property var tabData: JSON.parse(modelData)
                            property bool selected: tabData.selected
                            property Item tabItem: tab
                            Layout.fillWidth: true
                            implicitHeight: tab.implicitHeight
                            Layout.preferredHeight: implicitHeight
                            DockTab {
                                id: tab
                                anchors.fill: parent
                                region: verticalStrip.region
                                groupId: verticalStrip.groupId
                                itemId: tabData.itemId
                                title: tabData.title
                                icon: tabData.icon
                                content: tabData.content
                                groupLocked: tabData.groupLocked
                                supportsSplit: tabData.supportsSplit
                                allowedTargets: tabData.allowedTargets
                                splitMode: tabData.splitMode
                                metrics: window.metrics
                                closeBehavior: tabData.closeBehavior
                                selected: tabData.selected
                                closable: tabData.closable
                                pinned: tabData.pinned
                                index: verticalTabDelegate.index
                                tabCount: verticalGroupTabs.count
                                dragState: dockDragState
                                dropTargets: dockDragState.dockRegionTargets
                                groupTargets: dockDragState.regionGroupTargets
                                overflowViewport: verticalTabsViewport
                                overflowPosition: verticalTabDelegate.y
                            }
                            function ensureVisible() {
                                const position = verticalTabDelegate.y
                                if (position < verticalTabsViewport.contentY)
                                    verticalTabsViewport.contentY = position
                                else if (position + height >
                                         verticalTabsViewport.contentY + verticalTabsViewport.height)
                                    verticalTabsViewport.contentY = position + height - verticalTabsViewport.height
                            }
                            onSelectedChanged: if (selected)
                                ensureVisible()
                            Component.onCompleted: if (selected)
                                ensureVisible()
                        }
                    }
                }
                WheelHandler {
                    enabled: verticalTabsViewport.contentHeight > verticalTabsViewport.height
                    target: null
                    onWheel: function(event) {
                        const delta = event.pixelDelta.y !== 0
                                      ? event.pixelDelta.y : event.angleDelta.y
                        verticalTabsViewport.contentY = Math.max(
                            0, Math.min(
                                verticalTabsViewport.contentHeight - verticalTabsViewport.height,
                                verticalTabsViewport.contentY - delta
                            )
                        )
                        event.accepted = true
                    }
                }
                DragHandler {
                    acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                    target: null
                    onActiveChanged: if (active)
                        verticalTabsViewport.touchStartContentY = verticalTabsViewport.contentY
                    onTranslationChanged: if (active)
                        verticalTabsViewport.contentY = verticalTabsViewport.clampContentY(
                            verticalTabsViewport.touchStartContentY - translation.y
                        )
                }
            }
            ToolButton {
                id: verticalOverflowButton
                objectName: "tab-overflow-" + verticalStrip.region + "-" + verticalStrip.groupId
                visible: verticalStrip.overflowRequired
                Layout.fillWidth: true
                Layout.preferredHeight: window.metrics.addTabButtonHeight
                text: "⋯"
                Accessible.name: "Show tabs in " + verticalStrip.region + " group"
                Accessible.description: verticalTabsViewport.contentHeight > verticalTabsViewport.height
                                        ? "Some tabs are outside the visible strip; select any open tab"
                                        : "Select any open tab"
                ToolTip.visible: hovered
                ToolTip.text: "Select any open tab"
                onClicked: verticalTabOverflowMenu.popup()
                Menu {
                    id: verticalTabOverflowMenu
                    objectName: "tab-overflow-menu-" + verticalStrip.region + "-" + verticalStrip.groupId
                    Repeater {
                        model: verticalStrip.nodeData ? verticalStrip.nodeData.tabs : []
                        delegate: MenuItem {
                            required property string modelData
                            required property int index
                            property var tabData: JSON.parse(modelData)
                            objectName: "tab-overflow-item-" + verticalStrip.region + "-" +
                                        verticalStrip.groupId + "-" + tabData.itemId
                            text: tabData.title
                            checkable: true
                            checked: tabData.selected
                            Accessible.name: tabData.title + (checked ? ", selected" : "")
                            onTriggered: {
                                verticalStrip.ensureTabVisible(tabData.itemId)
                                workbench.selectRegionGroupItem(
                                    verticalStrip.region, verticalStrip.groupId, tabData.itemId
                                )
                            }
                        }
                    }
                }
            }
            Menu {
                id: verticalAddTabMenu
                MenuItem {
                    objectName: "add-new-tab-" + verticalStrip.region + "-" + verticalStrip.groupId
                    text: "New Tab"
                    enabled: !verticalStrip.groupLocked
                    onTriggered: workbench.addRegionGroupItem(
                        verticalStrip.region, verticalStrip.groupId, "", "New Tab"
                    )
                }
            }
            ToolButton {
                objectName: "add-tab-" + verticalStrip.region + "-" + verticalStrip.groupId
                Layout.fillWidth: true
                Layout.preferredHeight: window.metrics.addTabButtonHeight
                text: "+"
                Accessible.name: "Add tab to " + verticalStrip.region + " group"
                Accessible.description: verticalStrip.groupLocked
                                         ? "Group locked; new dock items cannot be added"
                                         : "Add a new dock tab to this group"
                ToolTip.visible: hovered
                ToolTip.text: verticalStrip.groupLocked ? "Group is locked" : "Add a tab"
                onClicked: verticalAddTabMenu.popup()
            }
            Item {
                objectName: "drag-group-" + verticalStrip.region + "-" + verticalStrip.groupId
                Layout.fillWidth: true
                Layout.preferredHeight: 40
                Accessible.name: "Drag " + verticalStrip.region + " group"
                Label {
                    anchors.centerIn: parent
                    text: "⋮"
                    color: "#cccccc"
                }
                DragHandler {
                    target: null
                    acceptedButtons: Qt.LeftButton
                    cursorShape: active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                    onCanceled: dockDragState.cancelDrag()
                    onCentroidChanged: {
                        if (active) {
                            dockDragState.sceneX = centroid.scenePosition.x
                            dockDragState.sceneY = centroid.scenePosition.y
                        }
                    }
                    onActiveChanged: {
                        if (active) {
                            dockDragState.beginGroupDrag(
                                verticalStrip.region,
                                verticalStrip.groupId,
                                verticalStrip.nodeData && verticalStrip.nodeData.activeTitle
                                    ? verticalStrip.nodeData.activeTitle : verticalStrip.groupId,
                                centroid.scenePosition.x,
                                centroid.scenePosition.y
                            )
                            return
                        }
                        dockDragState.dropGroup(
                            verticalStrip.region,
                            verticalStrip.groupId,
                            centroid.scenePosition
                        )
                    }
                }
            }
        }
    }

    Component {
        id: editorSplitComponent
        SplitView {
            id: editorSplit
            objectName: "split-" + editorSplit.region + "-" + (editorSplit.nodeData ? editorSplit.nodeData.id : "")
            property var nodeData: null
            property string region: "editor"
            orientation: nodeData && nodeData.orientation === "horizontal" ? Qt.Horizontal : Qt.Vertical
            handle: Rectangle {
                objectName: "splitter-handle-" + editorSplit.region + "-" +
                            (editorSplit.nodeData ? editorSplit.nodeData.id : "")
                implicitWidth: window.metrics.nestedSplitterThickness
                implicitHeight: window.metrics.nestedSplitterThickness
                color: SplitHandle.pressed ? "#007acc" : splitterHover.hovered ? "#666666" : "#3e3e42"
                Accessible.name: editorSplit.region + " group splitter"
                Accessible.role: Accessible.Splitter
                HoverHandler {
                    id: splitterHover
                    cursorShape: editorSplit.orientation === Qt.Horizontal ? Qt.SizeHorCursor : Qt.SizeVerCursor
                }
            }

            onResizingChanged: {
                if (resizing || !nodeData || !workbench)
                    return
                const total = orientation === Qt.Horizontal ? width : height
                if (total <= 0)
                    return
                let sizes = []
                let extent = 0
                for (let i = 0; i < splitChildren.count; ++i) {
                    const child = splitChildren.itemAt(i)
                    if (child) {
                        const childExtent = orientation === Qt.Horizontal ? child.width : child.height
                        sizes.push(childExtent / total)
                        extent += childExtent
                    }
                }
                if (sizes.length === splitChildren.count)
                    workbench.setRegionSplitSizes(region, nodeData.id, JSON.stringify({"sizes": sizes, "extent": extent}))
            }

            Repeater {
                id: splitChildren
                model: editorSplit.nodeData ? editorSplit.nodeData.children : []
                delegate: Loader {
                    required property string modelData
                    required property int index
                    property var childNode: JSON.parse(modelData)
                    property string region: editorSplit.region
                    visible: region !== "editor" || !workbench || !workbench.maximizedEditorGroupId ||
                             window.nodeContainsGroup(childNode, workbench.maximizedEditorGroupId)
                    sourceComponent: editorNodeComponent
                    SplitView.preferredWidth: editorSplit.orientation === Qt.Horizontal
                                              ? editorSplit.width * editorSplit.nodeData.sizes[index] : -1
                    SplitView.preferredHeight: editorSplit.orientation === Qt.Vertical
                                               ? editorSplit.height * editorSplit.nodeData.sizes[index] : -1
                    SplitView.minimumWidth: Math.max(120, childNode.minimumWidth)
                    SplitView.minimumHeight: Math.max(100, childNode.minimumHeight)
                    SplitView.fillWidth: editorSplit.orientation === Qt.Vertical || index === splitChildren.count - 1
                    SplitView.fillHeight: editorSplit.orientation === Qt.Horizontal || index === splitChildren.count - 1
                    onLoaded: { item.region = region; item.nodeData = childNode }
                    onChildNodeChanged: if (item) item.nodeData = childNode
                    onRegionChanged: if (item) item.region = region
                }
            }
        }
    }
}
