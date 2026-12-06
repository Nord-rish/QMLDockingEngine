import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    visible: true
    width: 1200
    height: 760
    minimumWidth: Math.max(720,
                            (workbench && workbench.activityBarVisible ? 48 : 0) +
                            (workbench && workbench.sidebarVisible ? workbench.sidebarMinimumWidth : 0) +
                            (workbench && workbench.secondaryVisible ? workbench.secondaryMinimumWidth : 0) + 6 +
                            centerMinimumWidth)
    minimumHeight: Math.max(480,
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
    property bool panelHorizontal: workbench && (workbench.panelPosition === "left" || workbench.panelPosition === "right")
    property real panelAlignmentWidthFactor: workbench && workbench.panelPosition === "bottom" && workbench.panelAlignment !== "justify"
                                             ? 0.7 : 1
    property real centerMinimumWidth: workbench && workbench.panelVisible && workbench.panelMaximized
                                      ? (panelTree ? panelTree.minimumWidth : 0)
                                      : workbench && workbench.panelVisible
                                      ? (panelHorizontal
                                         ? (editorTree ? editorTree.minimumWidth : 0) + (panelTree ? panelTree.minimumWidth : 0) + 2
                                         : Math.max(editorTree ? editorTree.minimumWidth : 0,
                                                    panelTree ? panelTree.minimumWidth / panelAlignmentWidthFactor : 0))
                                      : (editorTree ? editorTree.minimumWidth : 0)
    property real centerMinimumHeight: workbench && workbench.panelVisible && workbench.panelMaximized
                                       ? (panelTree ? panelTree.minimumHeight : 0)
                                       : workbench && workbench.panelVisible
                                       ? (panelHorizontal
                                          ? Math.max(editorTree ? editorTree.minimumHeight : 0,
                                                     panelTree ? panelTree.minimumHeight : 0)
                                          : (editorTree ? editorTree.minimumHeight : 0) + (panelTree ? panelTree.minimumHeight : 0) + 2)
                                       : (editorTree ? editorTree.minimumHeight : 0)

    QtObject {
        id: dockDragState
        property bool active: false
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
            sourceRegion = region
            sourceItemId = itemId
            sourceGroupId = groupId
            sceneX = x
            sceneY = y
            active = true
        }

        function finishDrop(accepted, message) {
            active = false
            feedback = accepted ? "" : message
            if (feedback.length > 0)
                feedbackTimer.restart()
        }

        function cancelDrag() {
            if (!active)
                return
            active = false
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

    Timer {
        id: feedbackTimer
        interval: 2200
        onTriggered: dockDragState.feedback = ""
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ToolBar {
            Layout.fillWidth: true
            RowLayout {
                anchors.fill: parent
                ToolButton {
                    text: workbench && workbench.sidebarVisible ? "Hide Sidebar" : "Show Sidebar"
                    onClicked: workbench.toggleRegion("sidebar")
                }
                ToolButton {
                    text: workbench && workbench.activityBarVisible ? "Hide Activity" : "Show Activity"
                    onClicked: workbench.setActivityBarVisible(!workbench.activityBarVisible)
                }
                ComboBox {
                    model: ["left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.activityBarPosition : "left")
                    Accessible.name: "Activity bar position"
                    onActivated: workbench.setActivityBarPosition(currentText)
                }
                ComboBox {
                    model: ["left", "right"]
                    currentIndex: model.indexOf(workbench ? workbench.sidebarPosition : "left")
                    Accessible.name: "Primary sidebar position"
                    onActivated: workbench.setSidebarPosition(currentText)
                }
                ToolButton {
                    text: workbench && workbench.secondaryVisible ? "Hide Secondary" : "Show Secondary"
                    onClicked: workbench.toggleRegion("secondary")
                }
                ToolButton {
                    text: workbench && workbench.panelVisible ? "Hide Panel" : "Show Panel"
                    onClicked: workbench.toggleRegion("panel")
                }
                ComboBox {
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
                    text: workbench && workbench.panelMaximized ? "Restore Panel" : "Maximize Panel"
                    enabled: workbench && workbench.panelVisible
                    onClicked: workbench.setPanelMaximized(!workbench.panelMaximized)
                }
                ToolButton {
                    objectName: "open-preview-button"
                    text: "Open Preview"
                    onClicked: {
                        window.previewCounter += 1
                        workbench.openPreview(workbench.editorGroupId, "", "Preview " + window.previewCounter)
                    }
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
                visible: workbench && workbench.activityBarVisible && workbench.activityBarPosition === "left"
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
                visible: workbench && workbench.secondaryVisible && workbench.sidebarPosition === "right"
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
                visible: workbench && workbench.sidebarVisible && workbench.sidebarPosition === "left"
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
                visible: workbench && workbench.secondaryVisible && workbench.sidebarPosition === "left"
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
                visible: workbench && workbench.sidebarVisible && workbench.sidebarPosition === "right"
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
                visible: workbench && workbench.activityBarVisible && workbench.activityBarPosition === "right"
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
            Accessible.name: "Status bar"
            Layout.fillWidth: true
            Layout.preferredHeight: 24
            Layout.minimumHeight: 24
            color: "#007acc"
            RowLayout {
                anchors.fill: parent
                spacing: 12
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
            color: "#ffffff"
        }
    }

    Component {
        id: activityBarComponent
        Rectangle {
            id: activityBar
            property string position: "left"
            objectName: "activity-bar-" + position
            color: "#333333"
            ColumnLayout {
                anchors.fill: parent
                spacing: 2
                Repeater {
                    model: workbench ? workbench.sidebarActivities : []
                    delegate: ToolButton {
                        required property string itemId
                        required property string title
                        required property bool active
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48
                        text: title === "Source Control" ? "SC" : title.slice(0, 1)
                        checkable: true
                        checked: active
                        Accessible.name: title
                        objectName: "activity-" + activityBar.position + "-" + itemId
                        ToolTip.visible: hovered
                        ToolTip.text: title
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
                    leftPadding: 14
                    rightPadding: 14
                    topPadding: 14
                    bottomPadding: 10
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
            property bool bottomPanelAlignment: region === "panel" && workbench &&
                                                workbench.panelPosition === "bottom" && !workbench.panelMaximized
            property real contentWidth: bottomPanelAlignment && workbench.panelAlignment !== "justify"
                                        ? width * 0.7 : width
            property real dockDropWidth: bottomPanelAlignment ? contentWidth : width
            property var dockDropArea: groupContentArea
            property real contentX: !bottomPanelAlignment || workbench.panelAlignment === "justify" || workbench.panelAlignment === "left"
                                    ? 0
                                    : workbench.panelAlignment === "right" ? width - contentWidth : (width - contentWidth) / 2
            objectName: region + "-group-" + dockGroupId
            Accessible.name: (region === "editor" ? "Editor" : region === "panel" ? "Panel" : "Sidebar") + " group"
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
                Loader {
                    id: groupTabStrip
                    Layout.fillWidth: true
                    Layout.preferredHeight: editorGroup.region === "sidebar"
                                            ? (item ? item.implicitHeight : 0) : 38
                    property var nodeData: editorGroup.nodeData
                    property string region: editorGroup.region
                    property string groupId: editorGroup.dockGroupId
                    sourceComponent: region === "sidebar" ? verticalTabStripComponent : horizontalTabStripComponent
                    onLoaded: { item.nodeData = nodeData; item.region = region; item.groupId = groupId }
                    onNodeDataChanged: if (item) item.nodeData = nodeData
                    onRegionChanged: if (item) item.region = region
                    onGroupIdChanged: if (item) item.groupId = groupId
                }
                Rectangle {
                    id: groupContentArea
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: "#1e1e1e"
                    Column {
                        anchors.centerIn: parent
                        width: Math.min(parent.width - 48, 640)
                        spacing: 14
                        Label {
                            width: parent.width
                            text: editorGroup.nodeData && editorGroup.nodeData.activeTitle !== undefined
                                  ? (editorGroup.region === "editor"
                                     ? editorGroup.nodeData.activeTitle
                                     : editorGroup.nodeData.activeTitle + " view") : ""
                            color: "#e5e5e5"
                            font.pixelSize: 24
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                        }
                        Label {
                            width: parent.width
                            text: editorGroup.region === "editor" ? "Editor group content" : "Docked view content"
                            color: "#999999"
                            horizontalAlignment: Text.AlignHCenter
                        }
                    }
                    Item {
                        anchors.fill: parent
                        z: 100
                        visible: dockDragState.active
                        Rectangle {
                            width: parent.width * 0.2
                            height: parent.height
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Left"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            x: parent.width * 0.8
                            width: parent.width * 0.2
                            height: parent.height
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Right"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            x: parent.width * 0.2
                            width: parent.width * 0.6
                            height: parent.height * 0.2
                            color: "#554f81b8"
                            Label { anchors.centerIn: parent; text: "Split Top"; color: "white" }
                        }
                        Rectangle {
                            x: parent.width * 0.2
                            y: parent.height * 0.8
                            width: parent.width * 0.6
                            height: parent.height * 0.2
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

        }
    }

    Component {
        id: horizontalTabStripComponent
        RowLayout {
            id: horizontalStrip
            property var nodeData: null
            property string region: "editor"
            property string groupId: ""
            spacing: 1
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
        }
    }

    Component {
        id: verticalTabStripComponent
        ColumnLayout {
            id: verticalStrip
            property var nodeData: null
            property string region: "sidebar"
            property string groupId: ""
            spacing: 0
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
        }
    }

    Component {
        id: editorSplitComponent
        SplitView {
            id: editorSplit
            property var nodeData: null
            property string region: "editor"
            orientation: nodeData && nodeData.orientation === "horizontal" ? Qt.Horizontal : Qt.Vertical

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
