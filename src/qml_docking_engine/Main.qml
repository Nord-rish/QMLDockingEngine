import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: window
    visible: true
    width: 1200
    height: 760
    property bool focusMode: workbench && workbench.focusMode
    property bool compactMode: workbench && workbench.compactMode
    property bool systemReducedMotion: reducedMotionPreference
    onFocusModeChanged: {
        if (focusMode && workbench)
            Qt.callLater(function() {
                const groupId = dockDragState.focusedGroupId || workbench.editorGroupId
                dockDragState.focusGroupContent("editor", groupId)
            })
    }
    minimumWidth: Math.max(720,
                            (focusMode ? 0 :
                             (workbench && workbench.activityBarVisible ? 48 : 0) +
                             (workbench && workbench.sidebarVisible ? workbench.sidebarMinimumWidth : 0) +
                             (workbench && workbench.secondaryVisible ? workbench.secondaryMinimumWidth : 0) + 6) +
                            centerMinimumWidth)
    minimumHeight: focusMode
                    ? Math.max(480, centerMinimumHeight + 30)
                    : Math.max(480,
                            Math.max(Math.max(sidebarTree ? sidebarTree.minimumHeight : 0,
                                              secondaryTree ? secondaryTree.minimumHeight : 0),
                                      centerMinimumHeight + 30))
    title: "QMLDockingEngine"
    color: "#1e1e1e"
    property var editorTree: workbench ? JSON.parse(workbench.editorTreeJson) : null
    property var sidebarTree: workbench ? JSON.parse(workbench.sidebarTreeJson) : null
    property var secondaryTree: workbench ? JSON.parse(workbench.secondaryTreeJson) : null
    property var panelTree: workbench ? JSON.parse(workbench.panelTreeJson) : null
    property int previewCounter: 0
    property real centeredEditorMaxWidth: 960
    property bool panelHorizontal: workbench && (workbench.panelPosition === "left" || workbench.panelPosition === "right")
    property real panelAlignmentWidthFactor: workbench && workbench.panelPosition === "bottom" && workbench.panelAlignment !== "justify"
                                             ? 0.7 : 1
    property real centerMinimumWidth: focusMode
                                      ? (editorTree ? editorTree.minimumWidth : 0)
                                      : workbench && workbench.panelVisible && workbench.panelMaximized
                                      ? (panelTree ? panelTree.minimumWidth : 0)
                                      : workbench && workbench.panelVisible
                                      ? (panelHorizontal
                                         ? (editorTree ? editorTree.minimumWidth : 0) + (panelTree ? panelTree.minimumWidth : 0) + 2
                                         : Math.max(editorTree ? editorTree.minimumWidth : 0,
                                                    panelTree ? panelTree.minimumWidth / panelAlignmentWidthFactor : 0))
                                      : (editorTree ? editorTree.minimumWidth : 0)
    property real centerMinimumHeight: focusMode
                                       ? (editorTree ? editorTree.minimumHeight : 0)
                                       : workbench && workbench.panelVisible && workbench.panelMaximized
                                       ? (panelTree ? panelTree.minimumHeight : 0)
                                       : workbench && workbench.panelVisible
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

    QtObject {
        id: dockDragState
        objectName: "dock-drag-state"
        property bool active: false
        property bool groupDrag: false
        property string sourceRegion: ""
        property string sourceItemId: ""
        property string sourceGroupId: ""
        property real sceneX: 0
        property real sceneY: 0
        property var regionGroupTargets: []
        property var tabTargets: []
        property var dockRegionTargets: []
        property string feedback: ""
        property string focusedRegion: ""
        property string focusedGroupId: ""
        property string focusedItemId: ""

        function beginDrag(region, itemId, groupId, x, y) {
            feedback = ""
            feedbackTimer.stop()
            groupDrag = false
            sourceRegion = region
            sourceItemId = itemId
            sourceGroupId = groupId
            sceneX = x
            sceneY = y
            active = true
        }

        function beginGroupDrag(region, groupId, x, y) {
            feedback = ""
            feedbackTimer.stop()
            groupDrag = true
            sourceRegion = region
            sourceItemId = ""
            sourceGroupId = groupId
            sceneX = x
            sceneY = y
            active = true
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
                    window.x + releasePosition.x,
                    window.y + releasePosition.y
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
            if (focusedRegion !== "editor" || !focusedGroupId || !focusedItemId) {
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
            if (focusedRegion !== "editor" || !focusedGroupId || !focusedItemId) {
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
                if ((next === "sidebar" && workbench.sidebarVisible) ||
                        (next === "secondary" && workbench.secondaryVisible) ||
                        (next === "panel" && workbench.panelVisible) || next === "editor") {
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
        sequence: "Ctrl+Alt+Z"
        context: Qt.ApplicationShortcut
        onActivated: workbench.setFocusMode(!workbench.focusMode)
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
        id: viewCatalogDialog
        objectName: "view-catalog-dialog"
        title: "View Catalog Order"
        modal: true
        width: 420
        height: 300
        standardButtons: Dialog.Close
        contentItem: ColumnLayout {
            spacing: 4
            Repeater {
                id: viewCatalogRepeater
                model: workbench ? JSON.parse(workbench.viewCatalogJson) : []
                delegate: RowLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    Label {
                        Layout.fillWidth: true
                        text: (index + 1) + ". " + modelData.title
                    }
                    ToolButton {
                        objectName: "move-catalog-up-" + modelData.viewId
                        text: "↑"
                        enabled: index > 0
                        Accessible.name: "Move " + modelData.title + " up"
                        onClicked: workbench.moveCatalogView(modelData.viewId, index - 1)
                    }
                    ToolButton {
                        objectName: "move-catalog-down-" + modelData.viewId
                        text: "↓"
                        enabled: index < viewCatalogRepeater.count - 1
                        Accessible.name: "Move " + modelData.title + " down"
                        onClicked: workbench.moveCatalogView(modelData.viewId, index + 1)
                    }
                }
            }
        }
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

    Dialog {
        id: layoutPresetsDialog
        objectName: "layout-presets-dialog"
        title: "Named Layout Presets"
        modal: true
        width: 520
        height: 420
        standardButtons: Dialog.Close
        function saveCurrentPreset() {
            if (presets.savePreset(presetNameField.text, workbench.serializeLayout())) {
                presetStatus.text = "Preset saved"
                presetNameField.clear()
            } else {
                presetStatus.text = "Enter a unique name (up to 64 characters)"
            }
        }
        contentItem: ColumnLayout {
            spacing: 10
            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: presetNameField
                    objectName: "layout-preset-name-field"
                    Layout.fillWidth: true
                    placeholderText: "Preset name"
                    Accessible.name: "New layout preset name"
                    onAccepted: layoutPresetsDialog.saveCurrentPreset()
                }
                Button {
                    id: savePresetButton
                    objectName: "save-layout-preset-button"
                    text: "Save Current Layout"
                    Accessible.name: text
                    onClicked: layoutPresetsDialog.saveCurrentPreset()
                }
            }
            Label {
                id: presetStatus
                objectName: "layout-preset-status"
                Layout.fillWidth: true
                Accessible.name: text
                color: "#75a7e8"
            }
            Label {
                Layout.fillWidth: true
                visible: presetRepeater.count === 0
                text: "No saved presets"
                Accessible.name: text
            }
            Repeater {
                id: presetRepeater
                model: presets ? JSON.parse(presets.presetsJson) : []
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Label {
                        Layout.fillWidth: true
                        text: modelData.name
                        Accessible.name: "Layout preset " + modelData.name
                    }
                    Button {
                        objectName: "restore-layout-preset-" + modelData.name
                        text: "Restore"
                        Accessible.name: "Restore layout preset " + modelData.name
                        onClicked: {
                            const layout = presets.loadPreset(modelData.name)
                            if (layout && workbench.restoreLayout(layout)) {
                                presetStatus.text = "Restored " + modelData.name
                                layoutPresetsDialog.close()
                            } else {
                                presetStatus.text = "Could not restore " + modelData.name
                            }
                        }
                    }
                    Button {
                        objectName: "delete-layout-preset-" + modelData.name
                        text: "Delete"
                        Accessible.name: "Delete layout preset " + modelData.name
                        onClicked: presets.deletePreset(modelData.name)
                    }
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
            visible: !window.focusMode
            Accessible.name: "Workbench controls"
            RowLayout {
                anchors.fill: parent
                spacing: window.compactMode ? 2 : 6
                ToolButton {
                    objectName: "toggle-sidebar-button"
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
                    visible: workbench && JSON.parse(workbench.hiddenViewsJson).length > 0
                    text: "Restore View"
                    Accessible.name: "Restore hidden view"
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
                                onTriggered: workbench.setItemVisible(
                                    modelData.region, modelData.itemId, true
                                )
                            }
                        }
                    }
                }
                ToolButton {
                    objectName: "toggle-activity-bar-button"
                    text: workbench && workbench.activityBarVisible ? "Hide Activity" : "Show Activity"
                    checkable: true
                    checked: workbench && workbench.activityBarVisible
                    Accessible.name: workbench && workbench.activityBarVisible
                                     ? "Hide activity bar" : "Show activity bar"
                    onClicked: workbench.setActivityBarVisible(!workbench.activityBarVisible)
                }
                ComboBox {
                    objectName: "activity-bar-position-control"
                    model: ["left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.activityBarPosition : "left")
                    Accessible.name: "Activity bar position"
                    onActivated: workbench.setActivityBarPosition(currentText)
                }
                ComboBox {
                    objectName: "sidebar-position-control"
                    model: ["left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.sidebarPosition : "left")
                    Accessible.name: "Primary sidebar position"
                    onActivated: workbench.setSidebarPosition(currentText)
                }
                ToolButton {
                    objectName: "toggle-secondary-sidebar-button"
                    text: workbench && workbench.secondaryVisible ? "Hide Secondary" : "Show Secondary"
                    checkable: true
                    checked: workbench && workbench.secondaryVisible
                    Accessible.name: workbench && workbench.secondaryVisible
                                     ? "Hide secondary sidebar" : "Show secondary sidebar"
                    onClicked: workbench.toggleRegion("secondary")
                }
                ToolButton {
                    objectName: "toggle-panel-button"
                    text: workbench && workbench.panelVisible ? "Hide Panel" : "Show Panel"
                    checkable: true
                    checked: workbench && workbench.panelVisible
                    Accessible.name: workbench && workbench.panelVisible
                                     ? "Hide panel" : "Show panel"
                    onClicked: workbench.toggleRegion("panel")
                }
                ComboBox {
                    objectName: "panel-position-control"
                    model: ["bottom", "top", "left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.panelPosition : "bottom")
                    Accessible.name: "Panel position"
                    onActivated: workbench.setPanelPosition(currentText)
                }
                ComboBox {
                    id: panelAlignmentControl
                    objectName: "panel-alignment-control"
                    visible: workbench && workbench.panelPosition === "bottom"
                    model: ["center", "justify", "left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.panelAlignment : "center")
                    Accessible.name: "Panel alignment"
                    onActivated: workbench.setPanelAlignment(currentText)
                }
                ToolButton {
                    objectName: "toggle-panel-maximize-button"
                    text: workbench && workbench.panelMaximized ? "Restore Panel" : "Maximize Panel"
                    checkable: true
                    checked: workbench && workbench.panelMaximized
                    Accessible.name: workbench && workbench.panelMaximized
                                     ? "Restore panel" : "Maximize panel"
                    enabled: workbench && workbench.panelVisible
                    onClicked: workbench.setPanelMaximized(!workbench.panelMaximized)
                }
                ToolButton {
                    objectName: "open-preview-button"
                    text: "Open Preview"
                    Accessible.name: "Open preview tab"
                    onClicked: {
                        window.previewCounter += 1
                        workbench.openPreview(workbench.editorGroupId, "", "Preview " + window.previewCounter)
                    }
                }
                ToolButton {
                    objectName: "toggle-full-screen-button"
                    text: window.visibility === Window.FullScreen ? "Exit Full Screen" : "Full Screen"
                    checkable: true
                    checked: window.visibility === Window.FullScreen
                    Accessible.name: text
                    onClicked: {
                        if (window.visibility === Window.FullScreen)
                            window.showNormal()
                        else
                            window.showFullScreen()
                    }
                }
                ToolButton {
                    objectName: "focus-mode-toggle-button"
                    text: "Focus Mode"
                    checkable: true
                    checked: workbench && workbench.focusMode
                    Accessible.name: "Enter focus mode"
                    onClicked: workbench.setFocusMode(true)
                }
                ToolButton {
                    objectName: "centered-editor-layout-button"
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
                    checked: window.compactMode
                    Accessible.name: "Compact workbench spacing"
                    Accessible.description: checked ? "Compact spacing enabled" : "Default spacing enabled"
                    onClicked: workbench.setCompactMode(!workbench.compactMode)
                }
                ToolButton {
                    objectName: "manage-view-catalog-button"
                    text: "Manage Views"
                    Accessible.name: "Manage view catalog order"
                    onClicked: viewCatalogDialog.open()
                }
                ToolButton {
                    objectName: "manage-layout-presets-button"
                    text: "Layout Presets"
                    Accessible.name: "Manage named layout presets"
                    onClicked: layoutPresetsDialog.open()
                }
                ToolButton {
                    objectName: "reset-layout-button"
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
                implicitWidth: 6
                implicitHeight: 6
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
                id: activityLeftLoader
                property string position: "left"
                visible: !window.focusMode && workbench && workbench.activityBarVisible &&
                         workbench.activityBarPosition === "left"
                active: visible
                SplitView.preferredWidth: 48
                SplitView.minimumWidth: 48
                SplitView.maximumWidth: 48
                SplitView.fillHeight: true
                sourceComponent: activityBarComponent
                onLoaded: item.position = position
            }

            Loader {
                id: secondaryLeftLoader
                property string region: "secondary"
                visible: !window.focusMode && workbench && workbench.secondaryVisible &&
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
                visible: !window.focusMode && workbench && workbench.sidebarVisible &&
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
                visible: true
                SplitView.minimumWidth: window.centerMinimumWidth
                SplitView.minimumHeight: window.centerMinimumHeight
                SplitView.fillWidth: true
                SplitView.fillHeight: true
                sourceComponent: centerSplitComponent
            }

            Loader {
                id: secondaryRightLoader
                property string region: "secondary"
                visible: !window.focusMode && workbench && workbench.secondaryVisible &&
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
                visible: !window.focusMode && workbench && workbench.sidebarVisible &&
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

            Loader {
                id: activityRightLoader
                property string position: "right"
                visible: !window.focusMode && workbench && workbench.activityBarVisible &&
                         workbench.activityBarPosition === "right"
                active: visible
                SplitView.preferredWidth: 48
                SplitView.minimumWidth: 48
                SplitView.maximumWidth: 48
                SplitView.fillHeight: true
                sourceComponent: activityBarComponent
                onLoaded: item.position = position
            }
        }

        Rectangle {
            id: statusBar
            objectName: "status-bar"
            visible: !window.focusMode
            Accessible.name: "Status bar"
            Accessible.role: Accessible.StatusBar
            Layout.fillWidth: true
            Layout.preferredHeight: window.compactMode ? 20 : 24
            Layout.minimumHeight: window.compactMode ? 20 : 24
            color: "#007acc"
            RowLayout {
                anchors.fill: parent
                spacing: window.compactMode ? 6 : 12
                Label {
                    text: "Ready"
                    color: "white"
                    leftPadding: 10
                }
                Item { Layout.fillWidth: true }
                Label {
                    text: "QMLDockingEngine"
                    color: "white"
                    rightPadding: 10
                }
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

    Component {
        id: activityBarComponent
        Rectangle {
            id: activityBar
            property string position: "left"
            objectName: "activity-bar-" + position
            Accessible.name: position === "left" ? "Left activity bar" : "Right activity bar"
            Accessible.role: Accessible.ToolBar
            color: "#333333"
            ColumnLayout {
                anchors.fill: parent
                spacing: window.compactMode ? 1 : 2
                Repeater {
                    model: workbench ? workbench.sidebarActivities : []
                    delegate: ToolButton {
                        required property string itemId
                        required property string title
                        required property string iconGlyph
                        required property bool active
                        required property bool viewVisible
                        Layout.fillWidth: true
                        Layout.preferredHeight: window.compactMode ? 40 : 48
                        opacity: viewVisible ? 1 : 0.45
                        text: iconGlyph ? iconGlyph : title === "Source Control" ? "SC" : title.slice(0, 1)
                        checkable: true
                        checked: active
                        Accessible.name: title
                        Accessible.description: viewVisible ? "Sidebar view" : "Hidden sidebar view; activate to restore"
                        objectName: "activity-" + activityBar.position + "-" + itemId
                        ToolTip.visible: hovered
                        ToolTip.text: viewVisible ? title : title + " (hidden; click to restore)"
                        onClicked: workbench.selectItem("sidebar", itemId)
                    }
                }
                Item { Layout.fillHeight: true }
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
                    text: sideBarPane.region === "sidebar" ? "EXPLORER" : "SECONDARY SIDEBAR"
                    color: "#bbbbbb"
                    font.bold: true
                    font.pixelSize: 11
                    leftPadding: window.compactMode ? 10 : 14
                    rightPadding: window.compactMode ? 10 : 14
                    topPadding: window.compactMode ? 8 : 14
                    bottomPadding: window.compactMode ? 6 : 10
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
                implicitWidth: 6
                implicitHeight: 6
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
                model: workbench ? workbench.centerRegions : ["editor", "panel"]
                delegate: Loader {
                    required property string modelData
                    property string region: modelData
                    visible: window.focusMode
                             ? region === "editor"
                             : region === "panel"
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
        id: explorerContentComponent
        ColumnLayout {
            objectName: "workspace-explorer-content"
            anchors.fill: parent
            anchors.margins: 8
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                Label {
                    Layout.fillWidth: true
                    text: "EXPLORER"
                    color: "#bbbbbb"
                    font.bold: true
                    font.pixelSize: 11
                    elide: Text.ElideMiddle
                    Accessible.name: "Workspace Explorer"
                }
                ToolButton {
                    objectName: "explorer-refresh-button"
                    text: "↻"
                    Accessible.name: "Refresh workspace files"
                    enabled: workspaceExplorer && workspaceExplorer.rootPath.length > 0
                    onClicked: workspaceExplorer.refresh()
                }
            }

            Label {
                objectName: "explorer-root-path"
                Layout.fillWidth: true
                visible: workspaceExplorer && workspaceExplorer.rootPath.length > 0
                text: workspaceExplorer ? workspaceExplorer.rootPath : ""
                color: "#999999"
                font.pixelSize: 10
                elide: Text.ElideMiddle
                Accessible.name: "Workspace root"
                Accessible.description: text
            }

            Label {
                objectName: "explorer-empty-state"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: !workspaceExplorer || workspaceExplorer.rootPath.length === 0
                text: workspaceExplorer && workspaceExplorer.errorMessage.length > 0
                      ? workspaceExplorer.errorMessage
                      : "Open a workspace with --workspace to browse files."
                color: "#999999"
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                Accessible.name: text
            }

            ListView {
                id: explorerEntries
                objectName: "explorer-file-list"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: workspaceExplorer && workspaceExplorer.rootPath.length > 0
                model: workspaceExplorer
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                delegate: ItemDelegate {
                    required property int index
                    required property string entryName
                    required property string relativePath
                    required property bool isDirectory
                    required property int depth
                    required property bool expanded
                    required property string fileUrl
                    width: explorerEntries.width
                    height: 28
                    leftPadding: 8 + depth * 14
                    text: (isDirectory ? (expanded ? "▾ " : "▸ ") : "  ") + entryName
                    Accessible.name: (isDirectory ? "Folder " : "File ") + relativePath
                    objectName: "explorer-entry-" + relativePath.replace(/[^A-Za-z0-9_-]/g, "-")
                    onClicked: {
                        if (isDirectory)
                            workspaceExplorer.toggle(index)
                        else
                            workbench.openDroppedFile(
                                "editor", workbench.editorGroupId, fileUrl
                            )
                    }
                }
            }
        }
    }

    Component {
        id: searchContentComponent
        ColumnLayout {
            objectName: "workspace-search-content"
            anchors.fill: parent
            anchors.margins: 8
            spacing: 6

            Label {
                text: "SEARCH"
                color: "#bbbbbb"
                font.bold: true
                font.pixelSize: 11
                Accessible.name: "Workspace Search"
            }

            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: workspaceSearchQuery
                    objectName: "workspace-search-query"
                    Layout.fillWidth: true
                    placeholderText: "Search workspace"
                    Accessible.name: "Search workspace files"
                    enabled: workspaceSearch && workspaceSearch.rootPath.length > 0
                    onAccepted: workspaceSearch.search(text)
                }
                ToolButton {
                    objectName: "workspace-search-button"
                    text: "⌕"
                    Accessible.name: "Search workspace files"
                    enabled: workspaceSearch && workspaceSearch.rootPath.length > 0 &&
                             workspaceSearchQuery.text.trim().length > 0
                    onClicked: workspaceSearch.search(workspaceSearchQuery.text)
                }
            }

            Label {
                objectName: "workspace-search-status"
                Layout.fillWidth: true
                text: workspaceSearch
                      ? (workspaceSearch.errorMessage.length > 0
                         ? workspaceSearch.errorMessage : workspaceSearch.status)
                      : "Search is unavailable."
                color: "#999999"
                wrapMode: Text.Wrap
                Accessible.name: text
            }

            ListView {
                id: workspaceSearchResults
                objectName: "workspace-search-results"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: workspaceSearch && workspaceSearch.resultCount > 0
                model: workspaceSearch
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                delegate: ItemDelegate {
                    required property int index
                    required property string relativePath
                    required property int lineNumber
                    required property string lineText
                    required property string fileUrl
                    width: workspaceSearchResults.width
                    height: implicitHeight
                    text: relativePath + ":" + lineNumber + "  " + lineText
                    Accessible.name: relativePath + ", line " + lineNumber + ": " + lineText
                    objectName: "workspace-search-result-" + index
                    onClicked: workbench.openSearchResult(fileUrl, lineNumber)
                }
            }
        }
    }

    Component {
        id: sourceControlContentComponent
        ColumnLayout {
            objectName: "workspace-source-control-content"
            anchors.fill: parent
            anchors.margins: 8
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                Label {
                    Layout.fillWidth: true
                    text: "SOURCE CONTROL"
                    color: "#bbbbbb"
                    font.bold: true
                    font.pixelSize: 11
                    Accessible.name: "Source Control"
                }
                ToolButton {
                    objectName: "source-control-refresh-button"
                    text: "↻"
                    Accessible.name: "Refresh source control status"
                    enabled: workspaceGit && workspaceGit.rootPath.length > 0
                    onClicked: workspaceGit.refresh()
                }
            }

            Label {
                objectName: "source-control-status"
                Layout.fillWidth: true
                text: workspaceGit
                      ? (workspaceGit.errorMessage.length > 0
                         ? workspaceGit.errorMessage : workspaceGit.status)
                      : "Source Control is unavailable."
                color: "#999999"
                wrapMode: Text.Wrap
                Accessible.name: text
            }

            ListView {
                id: sourceControlChanges
                objectName: "source-control-changes"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: workspaceGit && workspaceGit.resultCount > 0
                model: workspaceGit
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                delegate: ItemDelegate {
                    required property int index
                    required property string relativePath
                    required property string statusCode
                    required property string summary
                    required property string fileUrl
                    required property bool canOpen
                    width: sourceControlChanges.width
                    height: implicitHeight
                    enabled: canOpen
                    text: summary + "  " + relativePath
                    Accessible.name: summary + " file " + relativePath
                    objectName: "source-control-change-" + index
                    onClicked: workbench.openDroppedFile(
                        "editor", workbench.editorGroupId, fileUrl
                    )
                }
            }
        }
    }

    Component {
        id: outputContentComponent
        ColumnLayout {
            objectName: "workbench-output-content"
            anchors.fill: parent
            anchors.margins: 8
            spacing: 6

            RowLayout {
                Layout.fillWidth: true
                Label {
                    Layout.fillWidth: true
                    text: "OUTPUT"
                    color: "#bbbbbb"
                    font.bold: true
                    font.pixelSize: 11
                    Accessible.name: "Output"
                }
                ToolButton {
                    objectName: "clear-output-button"
                    text: "Clear"
                    Accessible.name: "Clear Output"
                    enabled: workbenchOutputEntries.count > 0
                    onClicked: workbenchOutput.clear()
                }
            }

            Label {
                objectName: "output-empty-state"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: workbenchOutputEntries.count === 0
                text: "Opened files and Search navigation will appear here."
                color: "#999999"
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                Accessible.name: text
            }

            ListView {
                id: workbenchOutputEntries
                objectName: "workbench-output-entries"
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: workbenchOutputEntries.count > 0
                model: workbenchOutput
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                onCountChanged: if (count > 0) positionViewAtEnd()
                delegate: Label {
                    required property string timestamp
                    required property string message
                    width: workbenchOutputEntries.width
                    padding: 4
                    text: timestamp + "  " + message
                    color: "#cccccc"
                    wrapMode: Text.Wrap
                    Accessible.name: text
                }
            }
        }
    }

    Component {
        id: fileEditorContentComponent
        Item {
            id: fileEditorView
            property string filePath: ""
            property string groupId: ""
            property var fileData: ({"text": "", "error": "Loading file…"})

            function loadFile() {
                if (filePath.length > 0 && workspaceFiles)
                    fileData = JSON.parse(workspaceFiles.readFile(filePath))
                else
                    fileData = {"text": "", "error": "No file is selected."}
            }

            function goToLine(lineNumber) {
                if (lineNumber < 1 || fileData.error.length > 0)
                    return
                let lineStart = 0
                for (let line = 1; line < lineNumber; ++line) {
                    const newline = fileArea.text.indexOf("\n", lineStart)
                    if (newline < 0) {
                        lineStart = fileArea.text.length
                        break
                    }
                    lineStart = newline + 1
                }
                let lineEnd = fileArea.text.indexOf("\n", lineStart)
                if (lineEnd < 0)
                    lineEnd = fileArea.text.length
                fileArea.select(lineStart, lineEnd)
                fileArea.forceActiveFocus()
            }

            onFilePathChanged: loadFile()
            Component.onCompleted: loadFile()

            Connections {
                target: workbench
                function onEditorNavigationRequested(path, lineNumber) {
                    if (path === fileEditorView.filePath)
                        Qt.callLater(function() { fileEditorView.goToLine(lineNumber) })
                }
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 0
                Label {
                    objectName: "file-editor-path-" + fileEditorView.groupId
                    Layout.fillWidth: true
                    text: fileEditorView.filePath
                    color: "#999999"
                    elide: Text.ElideMiddle
                    Accessible.name: "Opened file path"
                    Accessible.description: text
                }
                Label {
                    objectName: "file-editor-error-" + fileEditorView.groupId
                    Layout.fillWidth: true
                    visible: fileEditorView.fileData.error.length > 0
                    text: fileEditorView.fileData.error
                    color: "#f48771"
                    wrapMode: Text.Wrap
                    Accessible.name: text
                }
                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: fileEditorView.fileData.error.length === 0
                    clip: true
                    TextArea {
                        id: fileArea
                        objectName: "file-editor-text-" + fileEditorView.groupId
                        width: Math.max(parent.width, implicitWidth)
                        height: Math.max(parent.height, contentHeight)
                        text: fileEditorView.fileData.text
                        readOnly: true
                        selectByMouse: true
                        wrapMode: TextEdit.NoWrap
                        color: "#d4d4d4"
                        selectionColor: "#264f78"
                        selectedTextColor: "#ffffff"
                        font.family: "Consolas"
                        font.pixelSize: 13
                        Accessible.name: "Read-only file content"
                    }
                }
            }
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
            property bool dockGroupLocked: nodeData ? nodeData.locked : false
            property bool centeredContent: region === "editor" && workbench &&
                                           workbench.centeredEditorLayout
            property int centeredMotionDuration: window.systemReducedMotion ? 0 : 180
            property Item contentFocusItem: groupContentArea
            property bool bottomPanelAlignment: region === "panel" && workbench &&
                                                workbench.panelPosition === "bottom" && !workbench.panelMaximized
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
                                            : (window.compactMode ? 30 : 38)
                    property var nodeData: editorGroup.nodeData
                    property string region: editorGroup.region
                    property string groupId: editorGroup.dockGroupId
                    property real targetWidth: editorGroup.dockDropWidth
                    property real targetHeight: editorGroup.height
                    property bool groupLocked: editorGroup.nodeData ? editorGroup.nodeData.locked : false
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
                    Loader {
                        objectName: "file-editor-loader-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        property string filePath: editorGroup.nodeData
                                                    ? editorGroup.nodeData.activeFilePath : ""
                        property string groupId: editorGroup.dockGroupId
                        active: editorGroup.region === "editor" && filePath.length > 0
                        sourceComponent: fileEditorContentComponent
                        onLoaded: {
                            item.filePath = filePath
                            item.groupId = groupId
                        }
                        onFilePathChanged: if (item) item.filePath = filePath
                        onGroupIdChanged: if (item) item.groupId = groupId
                    }
                    Loader {
                        objectName: "explorer-content-loader-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        active: editorGroup.region === "sidebar" && editorGroup.nodeData &&
                                editorGroup.nodeData.activeItemId === "explorer"
                        sourceComponent: explorerContentComponent
                    }
                    Loader {
                        objectName: "search-content-loader-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        active: editorGroup.region === "sidebar" && editorGroup.nodeData &&
                                editorGroup.nodeData.activeItemId === "search"
                        sourceComponent: searchContentComponent
                    }
                    Loader {
                        objectName: "source-control-content-loader-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        active: editorGroup.region === "sidebar" && editorGroup.nodeData &&
                                editorGroup.nodeData.activeItemId === "source-control"
                        sourceComponent: sourceControlContentComponent
                    }
                    Loader {
                        objectName: "output-content-loader-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        active: editorGroup.region === "panel" && editorGroup.nodeData &&
                                editorGroup.nodeData.activeItemId === "output"
                        sourceComponent: outputContentComponent
                    }
                    Column {
                        visible: !(editorGroup.region === "sidebar" && editorGroup.nodeData &&
                                   (editorGroup.nodeData.activeItemId === "explorer" ||
                                    editorGroup.nodeData.activeItemId === "search" ||
                                    editorGroup.nodeData.activeItemId === "source-control")) &&
                                 !(editorGroup.region === "panel" && editorGroup.nodeData &&
                                   editorGroup.nodeData.activeItemId === "output") &&
                                 !(editorGroup.region === "editor" && editorGroup.nodeData &&
                                   editorGroup.nodeData.activeFilePath.length > 0) &&
                                 (editorGroup.region !== "editor" || !editorGroup.nodeData ||
                                  !editorGroup.nodeData.activeSupportsSplit ||
                                  editorGroup.nodeData.activeSplitMode === "none")
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 48, 640)
                        spacing: window.compactMode ? 8 : 14
                        Label {
                            width: parent.width
                            text: editorGroup.nodeData && editorGroup.nodeData.activeTitle !== undefined
                                  ? (editorGroup.region === "editor"
                                     ? editorGroup.nodeData.activeTitle
                                     : editorGroup.nodeData.activeTitle + " view") : ""
                            color: "#e5e5e5"
                            font.pixelSize: window.compactMode ? 20 : 24
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                        }
                        Label {
                            objectName: "active-content-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            width: parent.width
                            text: editorGroup.nodeData && editorGroup.nodeData.activeContent
                                  ? editorGroup.nodeData.activeContent
                                  : editorGroup.region === "editor" ? "Editor group content" : "Docked view content"
                            color: "#999999"
                            horizontalAlignment: Text.AlignHCenter
                        }
                        RowLayout {
                            objectName: "item-toolbar-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            width: parent.width
                            spacing: window.compactMode ? 2 : 4
                            Repeater {
                                model: editorGroup.nodeData && editorGroup.nodeData.activeActions
                                       ? editorGroup.nodeData.activeActions.filter(function(action) {
                                             return action.placement === "toolbar"
                                         }) : []
                                delegate: ToolButton {
                                    required property var modelData
                                    objectName: "dock-action-" + editorGroup.region + "-" +
                                                editorGroup.dockGroupId + "-" + modelData.id
                                    text: modelData.icon ? modelData.icon : modelData.title
                                    Accessible.name: modelData.title
                                    onClicked: workbench.triggerItemAction(
                                        editorGroup.region, editorGroup.nodeData.activeItemId, modelData.id
                                    )
                                }
                            }
                            ToolButton {
                                objectName: "dock-action-overflow-" + editorGroup.region + "-" +
                                            editorGroup.dockGroupId
                                visible: editorGroup.nodeData && editorGroup.nodeData.activeActions &&
                                         editorGroup.nodeData.activeActions.some(function(action) {
                                             return action.placement === "overflow"
                                         })
                                text: "⋯"
                                Accessible.name: "More actions for " +
                                                (editorGroup.nodeData ? editorGroup.nodeData.activeTitle : "view")
                                Menu {
                                    id: itemActionsMenu
                                    Repeater {
                                        model: editorGroup.nodeData && editorGroup.nodeData.activeActions
                                               ? editorGroup.nodeData.activeActions.filter(function(action) {
                                                     return action.placement === "overflow"
                                                 }) : []
                                        delegate: MenuItem {
                                            required property var modelData
                                            objectName: "dock-action-menu-" + editorGroup.region + "-" +
                                                        editorGroup.dockGroupId + "-" + modelData.id
                                            text: modelData.title
                                            Accessible.name: modelData.title
                                            onTriggered: workbench.triggerItemAction(
                                                editorGroup.region,
                                                editorGroup.nodeData.activeItemId,
                                                modelData.id
                                            )
                                        }
                                    }
                                }
                                onClicked: itemActionsMenu.popup()
                            }
                        }
                    }
                    RowLayout {
                        objectName: "item-split-panes-" + editorGroup.region + "-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        anchors.margins: 12
                        visible: editorGroup.region === "editor" && editorGroup.nodeData &&
                                 editorGroup.nodeData.activeSupportsSplit &&
                                 editorGroup.nodeData.activeSplitMode !== "none"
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
                                Accessible.name: (editorGroup.nodeData ? editorGroup.nodeData.activeTitle : "Item") +
                                                  " pane " + (index + 1)
                                Accessible.description: editorGroup.nodeData.activeSplitMode === "synchronized"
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
                                            editorGroup.nodeData.activeItemId,
                                            index,
                                            direction
                                        )
                                }
                                Column {
                                    anchors.centerIn: parent
                                    width: Math.min(parent.width - 32, 560)
                                    spacing: 12
                                    Label {
                                        width: parent.width
                                        text: (editorGroup.nodeData ? editorGroup.nodeData.activeTitle : "Item") +
                                              " — Pane " + (index + 1)
                                        color: "#e5e5e5"
                                        font.pixelSize: 20
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.nodeData ? editorGroup.nodeData.activeContent : ""
                                        color: "#999999"
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.nodeData.activeSplitMode === "synchronized"
                                              ? "Synchronized navigation"
                                              : "Independent navigation"
                                        color: "#75a7e8"
                                        horizontalAlignment: Text.AlignHCenter
                                    }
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
                objectName: "file-drop-" + editorGroup.region + "-" + editorGroup.dockGroupId
                anchors.fill: parent
                z: 250
                keys: ["text/uri-list"]
                onEntered: function(drag) { drag.accepted = true }
                onDropped: function(drop) {
                    let accepted = false
                    for (let i = 0; i < drop.urls.length; ++i) {
                        accepted = workbench.openDroppedFile(
                            editorGroup.region,
                            editorGroup.dockGroupId,
                            drop.urls[i].toString(),
                            editorGroup.dockDropWidth,
                            editorGroup.height
                        ) || accepted
                    }
                    drop.accepted = accepted
                    dockDragState.finishDrop(accepted, "File drop rejected: choose a local file and compatible region")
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
                spacing: window.compactMode ? 0 : 4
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

    ToolButton {
        objectName: "focus-mode-exit-button"
        anchors.top: parent.top
        anchors.right: parent.right
        z: 300
        visible: window.focusMode
        text: "Exit Focus"
        checkable: true
        checked: window.focusMode
        Accessible.name: "Exit focus mode"
        onClicked: workbench.setFocusMode(!workbench.focusMode)
    }

    Component {
        id: horizontalTabStripComponent
        RowLayout {
            id: horizontalStrip
            objectName: "tab-strip-" + region + "-" + groupId
            property var nodeData: null
            property string region: "editor"
            property string groupId: ""
            property real targetWidth: 0
            property real targetHeight: 0
            property bool groupLocked: false
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            spacing: window.compactMode ? 0 : 1
            Repeater {
                id: horizontalGroupTabs
                model: horizontalStrip.nodeData ? horizontalStrip.nodeData.tabs : []
                delegate: Item {
                    required property string modelData
                    required property int index
                    property var tabData: JSON.parse(modelData)
                    implicitWidth: tab.implicitWidth
                    implicitHeight: tab.implicitHeight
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
                        splitMode: tabData.splitMode
                        compactMode: window.compactMode
                        closeBehavior: tabData.closeBehavior
                        selected: tabData.selected
                        closable: tabData.closable
                        pinned: tabData.pinned
                        preview: tabData.preview
                        index: parent.index
                        tabCount: horizontalGroupTabs.count
                        dragState: dockDragState
                        dropTargets: dockDragState.dockRegionTargets
                        groupTargets: dockDragState.regionGroupTargets
                    }
                }
            }
            Menu {
                id: horizontalAddTabMenu
                MenuItem {
                    objectName: "add-new-tab-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                    text: "New View"
                    enabled: !horizontalStrip.groupLocked
                    onTriggered: workbench.addRegionGroupItem(
                        horizontalStrip.region, horizontalStrip.groupId, "", "New View"
                    )
                }
                MenuSeparator {}
                Repeater {
                    model: workbench ? JSON.parse(workbench.viewCatalogJson) : []
                    delegate: MenuItem {
                        required property var modelData
                        objectName: "catalog-view-" + horizontalStrip.region + "-" +
                                    horizontalStrip.groupId + "-" + modelData.viewId
                        text: modelData.title
                        enabled: !horizontalStrip.groupLocked
                        onTriggered: workbench.openCatalogView(
                            horizontalStrip.region, horizontalStrip.groupId, modelData.viewId
                        )
                    }
                }
                MenuSeparator { visible: horizontalStrip.region === "editor" }
                Repeater {
                    model: workbench ? JSON.parse(workbench.viewCatalogJson) : []
                    delegate: MenuItem {
                        required property var modelData
                        objectName: "catalog-view-beside-" + horizontalStrip.groupId + "-" + modelData.viewId
                        visible: horizontalStrip.region === "editor"
                        text: "Open " + modelData.title + " Beside"
                        Accessible.name: text
                        onTriggered: workbench.openCatalogViewBeside(
                            horizontalStrip.region,
                            horizontalStrip.groupId,
                            modelData.viewId,
                            "horizontal",
                            false,
                            horizontalStrip.targetWidth,
                            horizontalStrip.targetHeight
                        )
                    }
                }
            }
            ToolButton {
                objectName: "add-tab-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                text: "+"
                Layout.preferredHeight: window.compactMode ? 28 : -1
                Accessible.name: "Add tab to " + horizontalStrip.region + " group"
                Accessible.description: horizontalStrip.groupLocked
                                         ? "Group locked; new views cannot be added"
                                         : "Add a view to this group"
                ToolTip.visible: hovered
                ToolTip.text: horizontalStrip.groupLocked ? "Group is locked" : "Add a view"
                onClicked: horizontalAddTabMenu.popup()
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
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            spacing: window.compactMode ? 0 : 2
            Repeater {
                id: verticalGroupTabs
                model: verticalStrip.nodeData ? verticalStrip.nodeData.tabs : []
                delegate: Item {
                    required property string modelData
                    required property int index
                    property var tabData: JSON.parse(modelData)
                    Layout.fillWidth: true
                    implicitHeight: tab.implicitHeight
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
                        splitMode: tabData.splitMode
                        compactMode: window.compactMode
                        closeBehavior: tabData.closeBehavior
                        selected: tabData.selected
                        closable: tabData.closable
                        pinned: tabData.pinned
                        preview: tabData.preview
                        index: parent.index
                        tabCount: verticalGroupTabs.count
                        dragState: dockDragState
                        dropTargets: dockDragState.dockRegionTargets
                        groupTargets: dockDragState.regionGroupTargets
                    }
                }
            }
            Menu {
                id: verticalAddTabMenu
                MenuItem {
                    objectName: "add-new-tab-" + verticalStrip.region + "-" + verticalStrip.groupId
                    text: "New View"
                    enabled: !verticalStrip.groupLocked
                    onTriggered: workbench.addRegionGroupItem(
                        verticalStrip.region, verticalStrip.groupId, "", "New View"
                    )
                }
                MenuSeparator {}
                Repeater {
                    model: workbench ? JSON.parse(workbench.viewCatalogJson) : []
                    delegate: MenuItem {
                        required property var modelData
                        objectName: "catalog-view-" + verticalStrip.region + "-" +
                                    verticalStrip.groupId + "-" + modelData.viewId
                        text: modelData.title
                        enabled: !verticalStrip.groupLocked
                        onTriggered: workbench.openCatalogView(
                            verticalStrip.region, verticalStrip.groupId, modelData.viewId
                        )
                    }
                }
            }
            ToolButton {
                objectName: "add-tab-" + verticalStrip.region + "-" + verticalStrip.groupId
                Layout.fillWidth: true
                Layout.preferredHeight: window.compactMode ? 28 : -1
                text: "+"
                Accessible.name: "Add tab to " + verticalStrip.region + " group"
                Accessible.description: verticalStrip.groupLocked
                                         ? "Group locked; new views cannot be added"
                                         : "Add a view to this group"
                ToolTip.visible: hovered
                ToolTip.text: verticalStrip.groupLocked ? "Group is locked" : "Add a view"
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
                implicitWidth: 6
                implicitHeight: 6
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
