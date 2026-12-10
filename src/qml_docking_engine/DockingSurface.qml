import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Shapes

FocusScope {
    id: window
    objectName: "Main"
    required property var workbench
    required property var presentation
    property var hostWindow: Window.window
    property Component contentDelegate: null
    property bool controlsVisible: true
    property real contentMargins: 12
    property string primarySidebarTitle: "PRIMARY SIDEBAR"
    property string secondarySidebarTitle: "SECONDARY SIDEBAR"
    property var tabAppearance: null
    property var regionCloseButtonPlacements: ({})
    property var groupCloseButtonPlacements: ({})
    property var sidebarTabRail: null
    property bool dragGroupsFromTabStrip: false
    property real splitterLineWidth: 0 // zero fills the handle; nonzero leaves a larger hit area
    property real regionCornerRadius: 0
    property color regionGutterColor: "transparent"
    property bool shortcutsEnabled: true
    // Hosts can replace the workbench defaults with their own keymap.
    property var shortcutOverrides: ({})
    readonly property bool shortcutsActive: shortcutsEnabled && visible && enabled &&
                                             hostWindow && (activeFocus || !hostWindow.activeFocusItem ||
                                             hostWindow.activeFocusItem === hostWindow.contentItem)
    focus: true
    property var metrics: presentation ? presentation.metrics : null
    property bool systemReducedMotion: presentation.reducedMotion
    property real overflowScrollbarHeight: 6
    property real insertionLineThickness: 2 / Math.max(1, Screen.devicePixelRatio)
    property real minimumDragPreviewWidth: 128
    property real maximumDragPreviewWidth: 360
    property color editorBackgroundColor: "#1e1e1e"
    property color panelBackgroundColor: "#252526"
    property color sidebarBackgroundColor: panelBackgroundColor
    property color splitterColor: "#3e3e42"
    property color splitterHoverColor: "#666666"
    property color focusAccentColor: "#007acc"
    property color accentColor: "#75a7e8"
    property color headingTextColor: "#bbbbbb"
    property color tabIconTextColor: "#cccccc"
    property color contentTitleColor: "#e5e5e5"
    property color contentTextColor: "#999999"
    property color feedbackBackgroundColor: "#3c3c3c"
    property color feedbackBorderColor: "#75a7e8"
    property color feedbackTextColor: "#ffffff"
    property color dragPreviewBackgroundColor: "#353942"
    property color dragPreviewBorderColor: "#75a7e8"
    property color dragPreviewTextColor: "#f1f1f1"
    property color dropPreviewColor: "#554f81b8"
    property color groupDragHandleColor: "#333333"
    property color scrollbarThumbColor: "#858585"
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

    function shortcutSequence(defaultSequence) {
        return defaultSequence in shortcutOverrides ? shortcutOverrides[defaultSequence] : defaultSequence
    }

    function confirmResetLayout() {
        resetLayoutDialog.open()
    }

    function closeButtonPlacementFor(region, groupId) {
        const groups = groupCloseButtonPlacements[region]
        if (groups && Object.prototype.hasOwnProperty.call(groups, groupId))
            return groups[groupId]
        if (Object.prototype.hasOwnProperty.call(regionCloseButtonPlacements, region))
            return regionCloseButtonPlacements[region]
        return tabAppearance && region === "panel" ? "none" : "tab"
    }

    component CloseActiveTabButton: Basic.ToolButton {
        id: closeButton
        required property string region
        required property string groupId
        required property var nodeData
        readonly property var activeTab: nodeData && nodeData.tabs
                                         ? nodeData.tabs.find(tab => tab.selected) : null
        objectName: "close-active-tab-" + region + "-" + groupId
        padding: 0
        contentItem: Item {
            implicitWidth: 16
            implicitHeight: 16
            CloseDockIcon {
                anchors.centerIn: parent
                color: !window.tabAppearance ? closeButton.palette.buttonText
                       : closeButton.hovered || closeButton.visualFocus
                         ? window.tabAppearance.foreground : window.tabAppearance.inactiveForeground
                opacity: closeButton.enabled ? 1 : 0.45
            }
        }
        background: Item {
            Rectangle {
                anchors.centerIn: parent
                width: 22
                height: 22
                radius: 4
                color: closeButton.hovered || closeButton.visualFocus
                       ? (window.tabAppearance ? window.tabAppearance.hover : closeButton.palette.midlight) : "transparent"
            }
        }
        enabled: !!activeTab && activeTab.closable
        Accessible.name: activeTab ? qsTr("Close %1").arg(activeTab.title) : qsTr("Close active tab")
        ToolTip.visible: hovered && enabled
        ToolTip.text: Accessible.name
        onClicked: if (activeTab) workbench.closeRegionGroupItem(region, groupId, activeTab.itemId)
    }

    function dockGroups(node) {
        if (!node)
            return []
        if (node.type === "group")
            return [node]
        let groups = []
        for (const child of node.children)
            groups = groups.concat(dockGroups(child))
        return groups
    }

    Binding {
        target: window.sidebarTabRail
        property: "groups"
        value: window.dockGroups(window.sidebarTree)
        when: window.sidebarTabRail !== null
    }
    Binding {
        target: window.sidebarTabRail
        property: "dragState"
        value: dockDragState
        when: window.sidebarTabRail !== null
    }

    component GroupDragArea: Item {
        id: area
        property string region
        property string groupId
        property string title
        property bool canDrag: true
        DragHandler {
            target: null
            enabled: area.canDrag
            acceptedButtons: Qt.LeftButton
            cursorShape: active ? Qt.ClosedHandCursor : Qt.ArrowCursor
            onCanceled: dockDragState.cancelDrag()
            onCentroidChanged: if (active) {
                dockDragState.sceneX = centroid.scenePosition.x
                dockDragState.sceneY = centroid.scenePosition.y
            }
            onActiveChanged: {
                if (active)
                    dockDragState.beginGroupDrag(area.region, area.groupId, area.title,
                                                 centroid.scenePosition.x, centroid.scenePosition.y)
                else
                    dockDragState.dropGroup(area.region, area.groupId, centroid.scenePosition)
            }
        }
    }

    component SplitterHandle: Rectangle {
        id: handle
        required property int orientation
        color: window.splitterLineWidth === 0 ? line.color : "transparent"
        Accessible.role: Accessible.Splitter
        Rectangle {
            id: line
            anchors.centerIn: parent
            readonly property real stroke: window.splitterLineWidth > 0 && !hover.hovered && !handle.SplitHandle.pressed
                                            ? window.splitterLineWidth : 0
            width: handle.orientation === Qt.Horizontal && stroke > 0 ? stroke : parent.width
            height: handle.orientation === Qt.Vertical && stroke > 0 ? stroke : parent.height
            color: handle.SplitHandle.pressed ? window.focusAccentColor
                   : hover.hovered ? window.splitterHoverColor : window.splitterColor
        }
        HoverHandler {
            id: hover
            cursorShape: handle.orientation === Qt.Horizontal ? Qt.SizeHorCursor : Qt.SizeVerCursor
        }
    }

    component DockRegionFrame: Item {
        id: frame
        anchors.fill: parent
        visible: window.regionCornerRadius > 0
        readonly property real cornerRadius: Math.min(window.regionCornerRadius, width / 2, height / 2)

        // Paint the gutter outside one continuous rounded outline. Cover the
        // content as well as the background, including the tab strip corners.
        Shape {
            anchors.fill: parent
            ShapePath {
                fillRule: ShapePath.OddEvenFill
                fillColor: window.regionGutterColor
                strokeWidth: -1
                startX: 0; startY: 0
                PathLine { x: frame.width; y: 0 }
                PathLine { x: frame.width; y: frame.height }
                PathLine { x: 0; y: frame.height }
                PathLine { x: 0; y: 0 }
                PathMove { x: frame.cornerRadius; y: 0 }
                PathLine { x: frame.width - frame.cornerRadius; y: 0 }
                PathArc { x: frame.width; y: frame.cornerRadius; radiusX: frame.cornerRadius; radiusY: frame.cornerRadius }
                PathLine { x: frame.width; y: frame.height - frame.cornerRadius }
                PathArc { x: frame.width - frame.cornerRadius; y: frame.height; radiusX: frame.cornerRadius; radiusY: frame.cornerRadius }
                PathLine { x: frame.cornerRadius; y: frame.height }
                PathArc { x: 0; y: frame.height - frame.cornerRadius; radiusX: frame.cornerRadius; radiusY: frame.cornerRadius }
                PathLine { x: 0; y: frame.cornerRadius }
                PathArc { x: frame.cornerRadius; y: 0; radiusX: frame.cornerRadius; radiusY: frame.cornerRadius }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: frame.cornerRadius
            color: "transparent"
            border.color: window.splitterColor
        }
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
        property string focusedEditorGroupId: ""

        function noteEditorGroup(groupId) {
            focusedEditorGroupId = groupId
        }

        function noteTabFocus(region, groupId, itemId) {
            focusedRegion = region
            focusedGroupId = groupId
            focusedItemId = itemId
            if (region === "editor")
                noteEditorGroup(groupId)
        }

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
            if (window.dragGroupsFromTabStrip) {
                for (const group of regionGroupTargets) {
                    if (!group || !group.visible || group.dockRegion !== region || group.dockGroupId === groupId)
                        continue
                    const local = group.mapFromItem(null, releasePosition)
                    if (local.x >= 0 && local.y >= 0 && local.x <= group.width && local.y <= group.height) {
                        const accepted = workbench.swapRegionGroups(region, groupId, group.dockGroupId)
                        finishDrop(accepted, "Group move rejected")
                        return
                    }
                }
            }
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
            const bounds = window.dragGroupsFromTabStrip && window.hostWindow ? window.hostWindow.contentItem : workbenchSplit
            const workbenchPosition = bounds.mapFromItem(null, releasePosition)
            if (workbenchPosition.x < 0 || workbenchPosition.y < 0 ||
                    workbenchPosition.x > bounds.width || workbenchPosition.y > bounds.height) {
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
            focusTab(region, region === "editor" && !workbench.maximizedEditorGroupId
                             ? workbench.editorGroupId : "", "")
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

        function dropWidth(group, orientation) {
            const handle = orientation === "horizontal" ? window.metrics.nestedSplitterThickness : 0
            return Math.max(1, group.dockDropWidth - handle)
        }

        function canDragTab(region, groupId, itemId) {
            // Read all region trees so model-only changes invalidate this binding.
            const trees = {editor: window.editorTree, sidebar: window.sidebarTree,
                           secondary: window.secondaryTree, panel: window.panelTree}
            if (!workbench || !trees[region] || !itemId || !groupId)
                return false
            if (workbench.canReorderTab(region, groupId, itemId))
                return true
            for (const group of regionGroupTargets) {
                if (!group || !group.visible || group.dockDropWidth <= 0 || group.height <= 0)
                    continue
                const targetRegion = group.dockRegion
                const targetId = group.dockGroupId
                const sameGroup = targetRegion === region && targetId === groupId
                const orientations = sameGroup ? ["horizontal", "vertical"] : ["", "horizontal", "vertical"]
                if (orientations.some(orientation => workbench.canDockItemToGroup(
                        region, itemId, targetRegion, targetId, orientation,
                        dropWidth(group, orientation), dropHeight(group, orientation))))
                    return true
            }
            return false
        }

        function dropHeight(group, orientation) {
            // Model entry points use 38px of chrome per group by default.
            // Translate the actual strip and handle space before checking a drop.
            const vertical = orientation === "vertical"
            const chrome = (group.dockTabStripHeight - workbench.defaultTabStripHeight) * (vertical ? 2 : 1)
            const handle = vertical ? window.metrics.nestedSplitterThickness : 0
            return Math.max(1, group.height - chrome - handle)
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
            const itemId = focusedItemId
            const targetGroupId = workbench.baseGroupId(targetRegion)
            const target = regionGroupTargets.find(group => group && group.visible &&
                group.dockRegion === targetRegion && group.dockGroupId === targetGroupId)
            const accepted = workbench.dockItemToGroup(
                focusedRegion, itemId, targetRegion, targetGroupId, "", false,
                target ? dropWidth(target, "") : 0, target ? dropHeight(target, "") : 0
            )
            finishDrop(accepted, "Keyboard move rejected: the target region cannot accept this tab")
            if (accepted) {
                workbench.setRegionVisible(targetRegion, true)
                focusTab(targetRegion, targetGroupId, itemId)
            }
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
                 dropWidth(target, orientation),
                 dropHeight(target, orientation)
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
            const target = regionGroupTargets.find(group => group && group.visible &&
                group.dockRegion === "editor" && group.dockGroupId === targetGroupId)
            const accepted = target && workbench.dockItemToGroup(
                "editor", itemId, "editor", targetGroupId, "", false,
                dropWidth(target, ""), dropHeight(target, ""))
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
                 dropWidth(target, ""),
                 dropHeight(target, "")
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
        sequence: window.shortcutSequence("Escape")
        context: Qt.WindowShortcut
        enabled: window.shortcutsEnabled && window.visible && dockDragState.active
        onActivated: dockDragState.cancelDrag()
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+1")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.centerEditorEnabled
        onActivated: dockDragState.focusRegion("editor")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Shift+E")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.regionEnabled("sidebar")
        onActivated: dockDragState.focusRegion("sidebar")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+2")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.regionEnabled("secondary")
        onActivated: dockDragState.focusRegion("secondary")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+J")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.panelAreaEnabled
        onActivated: dockDragState.focusRegion("panel")
    }
    Shortcut {
        sequence: window.shortcutSequence("F6")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.focusNextRegion()
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+1")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.regionEnabled("sidebar")
        onActivated: dockDragState.moveFocusedItem("sidebar")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+2")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.regionEnabled("secondary")
        onActivated: dockDragState.moveFocusedItem("secondary")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+3")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.panelAreaEnabled
        onActivated: dockDragState.moveFocusedItem("panel")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+0")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive && workbench.centerEditorEnabled
        onActivated: dockDragState.moveFocusedItem("editor")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Left")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.splitFocusedEditor("horizontal", true)
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Right")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.splitFocusedEditor("horizontal", false)
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Up")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.splitFocusedEditor("vertical", true)
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Down")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.splitFocusedEditor("vertical", false)
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Shift+Left")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.moveFocusedEditorToNeighbor("left")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Shift+Right")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.moveFocusedEditorToNeighbor("right")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Shift+Up")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.moveFocusedEditorToNeighbor("up")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Shift+Down")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.moveFocusedEditorToNeighbor("down")
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+Shift+G")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
        onActivated: dockDragState.openMoveToGroupMenu()
    }
    Shortcut {
        sequence: window.shortcutSequence("Ctrl+Alt+R")
        context: Qt.WindowShortcut
        enabled: window.shortcutsActive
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
            visible: window.controlsVisible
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
                    color: window.tabIconTextColor
                    rightPadding: 12
                }
            }
        }

        SplitView {
            id: workbenchSplit
            orientation: Qt.Horizontal
            Layout.fillWidth: true
            Layout.fillHeight: true
            handle: SplitterHandle {
                objectName: "workbench-splitter-handle"
                orientation: workbenchSplit.orientation
                implicitWidth: window.metrics.workbenchSplitterThickness
                implicitHeight: window.metrics.workbenchSplitterThickness
                Accessible.name: "Workbench region splitter"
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
        color: window.feedbackBackgroundColor
        border.color: window.feedbackBorderColor
        Label {
            id: feedbackLabel
            objectName: "dock-feedback-label"
            anchors.centerIn: parent
            text: dockDragState.feedback
            Accessible.name: text
            Accessible.role: Accessible.AlertMessage
            color: window.feedbackTextColor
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
        width: Math.min(
            Math.max(window.minimumDragPreviewWidth, dragPreviewLabelMetrics.width + 58),
            Math.max(0, Math.min(window.maximumDragPreviewWidth, window.width - 16))
        )
        height: 42
        x: Math.max(8, Math.min(window.width - width - 8, pointerPosition.x + 4))
        y: Math.max(8, Math.min(window.height - height - 8, pointerPosition.y + 4))
        radius: 6
        color: window.dragPreviewBackgroundColor
        border.color: window.dragPreviewBorderColor
        border.width: 1
        TextMetrics {
            id: dragPreviewLabelMetrics
            font: dragPreviewLabel.font
            text: dragPreviewLabel.text
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 8
            Label {
                text: "⠿"
                color: window.accentColor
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
                color: window.dragPreviewTextColor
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
            color: region === "secondary" && window.tabAppearance && window.tabAppearance.connected
                   ? window.tabAppearance.connected.surface : window.sidebarBackgroundColor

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
                    visible: sideBarPane.region === "sidebar" ? !window.sidebarTabRail
                             : !(window.tabAppearance && window.tabAppearance.connected)
                    text: sideBarPane.region === "sidebar" ? window.primarySidebarTitle : window.secondarySidebarTitle
                    color: window.headingTextColor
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
            DockRegionFrame { objectName: "dock-region-frame-" + sideBarPane.region }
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
            color: window.tabAppearance && window.tabAppearance.connected ? window.tabAppearance.connected.surface
                   : region === "editor" ? window.editorBackgroundColor : window.panelBackgroundColor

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
            DockRegionFrame { objectName: "dock-region-frame-" + regionPane.region }
        }
    }

    Component {
        id: centerSplitComponent
        SplitView {
            id: centerSplit
            objectName: "center-split"
            property string region: "center"
            orientation: window.panelHorizontal ? Qt.Horizontal : Qt.Vertical
            handle: SplitterHandle {
                objectName: "center-splitter-handle"
                orientation: centerSplit.orientation
                implicitWidth: window.metrics.panelSplitterThickness
                implicitHeight: window.metrics.panelSplitterThickness
                Accessible.name: "Editor and panel splitter"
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
                     SplitView.preferredWidth: region === "panel" && centerSplit.orientation === Qt.Horizontal && workbench
                                               ? (workbench.panelMaximized ? centerSplit.width : workbench.panelWidth) : -1
                     SplitView.preferredHeight: region === "panel" && centerSplit.orientation === Qt.Vertical && workbench
                                                ? (workbench.panelMaximized ? centerSplit.height : workbench.panelHeight) : -1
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
             readonly property bool railTabs: !!window.sidebarTabRail && region === "sidebar"
            property int centeredMotionDuration: window.systemReducedMotion ? 0 : 180
            property Item contentFocusItem: groupContentArea
            property bool bottomPanelAlignment: region === "panel" && workbench &&
                                                workbench.panelPosition === "bottom" && !workbench.panelMaximized
            property var dockTabStripItem: railTabs ? null : groupTabStrip.item
             readonly property real dockTabStripHeight: groupTabStrip.height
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
                             dockDragState.dropWidth(editorGroup, orientation),
                             dockDragState.dropHeight(editorGroup, orientation)
                       )
            }
            objectName: region + "-group-" + dockGroupId
            Accessible.name: (region === "editor" ? "Editor" : region === "panel" ? "Panel" : "Sidebar") + " group"
            Accessible.role: Accessible.Grouping
            Accessible.description: workbench && workbench.maximizedEditorGroupId === dockGroupId
                                   ? "Maximized editor group"
                                   : dockGroupLocked ? "Locked dock group" : "Dock group"
             color: window.tabAppearance && window.tabAppearance.connected && region !== "sidebar"
                    ? window.tabAppearance.connected.surface
                    : !window.tabAppearance || region === "editor" ? window.editorBackgroundColor
                   : region === "panel" ? window.panelBackgroundColor : window.sidebarBackgroundColor

             onNodeDataChanged: {
                if (nodeData)
                    dockDragState.registerRegionGroup(editorGroup)
             }
             onActiveFocusChanged: if (activeFocus && region === "editor" && window.tabAppearance)
                 dockDragState.noteEditorGroup(dockGroupId)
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
                     Layout.rightMargin: editorGroup.region === "sidebar" || window.dragGroupsFromTabStrip ? 0 : 40
                     Layout.preferredHeight: editorGroup.railTabs ? 35 : editorGroup.region === "sidebar"
                                             ? (item ? item.implicitHeight : 0)
                                             : window.tabAppearance ? window.tabAppearance.stripHeight(region)
                                                                    : window.metrics.tabStripHeight + 1
                    property var nodeData: editorGroup.nodeData
                    property string region: editorGroup.region
                    property string groupId: editorGroup.dockGroupId
                     property real targetWidth: dockDragState.dropWidth(editorGroup, "horizontal")
                     property real targetHeight: dockDragState.dropHeight(editorGroup, "horizontal")
                    property bool groupLocked: editorGroup.dockGroupLocked
                     sourceComponent: editorGroup.railTabs ? sidebarGroupTitleComponent
                                      : region === "sidebar" ? verticalTabStripComponent : horizontalTabStripComponent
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
                    color: editorGroup.color
                    Accessible.role: Accessible.Pane
                    border.width: activeFocus ? 2 : 0
                    border.color: window.focusAccentColor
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
                            color: window.contentTitleColor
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
                            color: window.contentTextColor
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
                    DockContentLoader {
                        id: hostContentLoader
                        objectName: "host-content-loader-" + editorGroup.region + "-" + editorGroup.dockGroupId
                        anchors.fill: parent
                        anchors.margins: window.contentMargins
                        z: 2
                        visible: !!window.contentDelegate &&
                                 (editorGroup.region !== "editor" || !editorGroup.activeSupportsSplit ||
                                  editorGroup.activeSplitMode === "none")
                        contentDelegate: window.contentDelegate
                        itemId: editorGroup.activeItemId
                        itemData: editorGroup.activeItemData
                        region: editorGroup.region
                        groupId: editorGroup.dockGroupId
                        delegateObjectName: "active-content-" + region + "-" + groupId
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
                                color: window.panelBackgroundColor
                                border.width: activeFocus ? 2 : 1
                                border.color: activeFocus ? window.focusAccentColor : window.splitterColor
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
                                        color: window.contentTitleColor
                                        font.pixelSize: 20
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.activeContent
                                        color: window.contentTextColor
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                    Label {
                                        width: parent.width
                                        text: editorGroup.activeSplitMode === "synchronized"
                                              ? "Synchronized navigation"
                                              : "Independent navigation"
                                        color: window.accentColor
                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                }
                                 DockContentLoader {
                                    anchors.fill: parent
                                    anchors.margins: 12
                                    visible: !!window.contentDelegate
                                     contentDelegate: window.contentDelegate
                                     itemId: editorGroup.activeItemId
                                     itemData: editorGroup.activeItemData
                                     region: editorGroup.region
                                     groupId: editorGroup.dockGroupId
                                     paneIndex: index
                                     delegateObjectName: "active-content-" + region + "-" + groupId + "-pane-" + index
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
                            color: window.dropPreviewColor
                            Label { anchors.centerIn: parent; text: "Split Left"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            objectName: "split-preview-right-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.8
                            width: parent.width * 0.2
                            height: parent.height
                            visible: editorGroup.canSplit("horizontal")
                            color: window.dropPreviewColor
                            Label { anchors.centerIn: parent; text: "Split Right"; color: "white"; wrapMode: Text.Wrap }
                        }
                        Rectangle {
                            objectName: "split-preview-top-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.2
                            width: parent.width * 0.6
                            height: parent.height * 0.2
                            visible: editorGroup.canSplit("vertical")
                            color: window.dropPreviewColor
                            Label { anchors.centerIn: parent; text: "Split Top"; color: "white" }
                        }
                        Rectangle {
                            objectName: "split-preview-bottom-" + editorGroup.region + "-" + editorGroup.dockGroupId
                            x: parent.width * 0.2
                            y: parent.height * 0.8
                            width: parent.width * 0.6
                            height: parent.height * 0.2
                            visible: editorGroup.canSplit("vertical")
                            color: window.dropPreviewColor
                            Label { anchors.centerIn: parent; text: "Split Bottom"; color: "white" }
                        }
                        Label {
                            anchors.centerIn: parent
                            text: "Drop in center to move into " + editorGroup.region
                            color: "white"
                            padding: 8
                            background: Rectangle { color: window.panelBackgroundColor; opacity: 0.9 }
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
                color: window.accentColor
            }
            Item {
                id: horizontalGroupDragHandle
                objectName: editorGroup.region === "sidebar"
                            ? ""
                            : "drag-group-" + editorGroup.region + "-" + editorGroup.dockGroupId
                visible: editorGroup.region !== "sidebar" && !window.dragGroupsFromTabStrip
                x: groupLayout.x + groupLayout.width - width
                y: 0
                z: 200
                width: 40
                height: window.tabAppearance ? window.metrics.tabStripHeight + 1 : 38
                Accessible.name: "Drag " + editorGroup.region + " group"
                HoverHandler { id: groupHandleHover }
                ToolTip.visible: !!window.tabAppearance && groupHandleHover.hovered
                ToolTip.text: qsTr("Drag dock group")
                Rectangle {
                    anchors.fill: parent
                    color: window.tabAppearance && groupHandleHover.hovered
                           ? Qt.lighter(window.groupDragHandleColor, 1.5) : window.groupDragHandleColor
                }
                Label {
                    anchors.centerIn: parent
                    text: window.tabAppearance ? "⋯" : "⋮"
                    color: window.tabIconTextColor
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

    readonly property var floatingGroups: workbench ? JSON.parse(workbench.floatingGroupsJson) : []
    onFloatingGroupsChanged: {
        const ids = floatingGroups.map(group => group.id)
        for (let i = floatingWindowIds.count - 1; i >= 0; --i) {
            if (!ids.includes(floatingWindowIds.get(i).floatingId))
                floatingWindowIds.remove(i)
        }
        for (const id of ids) {
            let found = false
            for (let i = 0; i < floatingWindowIds.count; ++i)
                found = found || floatingWindowIds.get(i).floatingId === id
            if (!found)
                floatingWindowIds.append({floatingId: id})
        }
    }

    ListModel { id: floatingWindowIds }

    Instantiator {
        id: floatingGroupWindows
        model: floatingWindowIds
        delegate: Window {
            id: floatingWindow
            required property string floatingId
            property var floatingData: window.floatingGroups.find(group => group.id === floatingId) || null
            readonly property string region: floatingData ? floatingData.sourceRegion : ""
            readonly property var savedBounds: floatingData
                                             ? [floatingData.x, floatingData.y, floatingData.width, floatingData.height] : []
            property string appliedBounds: ""
            property bool applyingBounds: false
            property bool ready: false
            objectName: "floating-window-" + floatingId
            transientParent: window.hostWindow
            visible: ready && window.visible && !!floatingData
            minimumWidth: Math.min(16000, Math.max(320, floatingData ? floatingData.minimumWidth : 0))
            minimumHeight: Math.min(16000, Math.max(240, floatingData ? floatingData.minimumHeight : 0))
            title: floatingData ? floatingData.title : ""

            function applyBounds() {
                const key = savedBounds.join(":")
                if (!floatingData || key === appliedBounds)
                    return
                appliedBounds = key
                applyingBounds = true
                const bounds = workbench.visibleFloatingBounds(
                    savedBounds[0], savedBounds[1],
                    Math.max(minimumWidth, savedBounds[2]), Math.max(minimumHeight, savedBounds[3]))
                x = bounds[0]
                y = bounds[1]
                width = bounds[2]
                height = bounds[3]
                applyingBounds = false
            }

            function scheduleBoundsSave() {
                if (ready && !applyingBounds && floatingData && visibility === Window.Windowed)
                    boundsSave.restart()
            }

            Component.onCompleted: {
                applyBounds()
                ready = true
            }
            onSavedBoundsChanged: if (ready) applyBounds()
            onXChanged: scheduleBoundsSave()
            onYChanged: scheduleBoundsSave()
            onWidthChanged: scheduleBoundsSave()
            onHeightChanged: scheduleBoundsSave()
            Timer {
                id: boundsSave
                interval: 0
                onTriggered: if (floatingWindow.floatingData) {
                    const bounds = [floatingWindow.x, floatingWindow.y, floatingWindow.width, floatingWindow.height]
                    floatingWindow.appliedBounds = bounds.join(":")
                    workbench.setFloatingGroupBounds(floatingWindow.floatingId, ...bounds)
                }
            }
            onClosing: function(close) {
                close.accepted = !floatingData || workbench.redockFloatingGroup(
                    floatingId,
                    region,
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
                        model: floatingWindow.floatingData ? floatingWindow.floatingData.tabs : []
                        delegate: Button {
                            required property var modelData
                            checkable: true
                            checked: modelData.selected
                            text: modelData.title
                            Accessible.name: modelData.title
                            onClicked: workbench.selectFloatingItem(
                                floatingWindow.floatingId, modelData.itemId
                            )
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Button {
                        objectName: "dock-back-floating-" + floatingWindow.floatingId
                        text: "Dock Back"
                        Accessible.name: "Dock floating group back into " +
                                         floatingWindow.region
                        onClicked: workbench.redockFloatingGroup(
                            floatingWindow.floatingId,
                            floatingWindow.region,
                            floatingWindow.floatingData.sourceGroupId,
                            0,
                            0
                        )
                    }
                }
                Label {
                    visible: !window.contentDelegate
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.Wrap
                    Accessible.name: floatingWindow.title + " content"
                    text: floatingWindow.floatingData ? floatingWindow.floatingData.activeContent : ""
                }
                DockContentLoader {
                    visible: !!window.contentDelegate
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    contentDelegate: window.contentDelegate
                    itemId: floatingWindow.floatingData ? floatingWindow.floatingData.activeItemId : ""
                    itemData: floatingWindow.floatingData ? floatingWindow.floatingData.activeItem : null
                    region: floatingWindow.region
                    groupId: floatingWindow.floatingData ? floatingWindow.floatingData.groupId : ""
                }
            }
        }
    }

    Component {
        id: sidebarGroupTitleComponent
        Item {
            id: sidebarTitle
            property var nodeData
            property string region: "sidebar"
            property string groupId: ""
            property real targetWidth: 0
            property real targetHeight: 0
            property bool groupLocked: false

            Label {
                anchors.left: parent.left
                anchors.leftMargin: 20
                anchors.right: actions.left
                anchors.verticalCenter: parent.verticalCenter
                text: sidebarTitle.nodeData && sidebarTitle.nodeData.activeTitle
                      ? sidebarTitle.nodeData.activeTitle.toUpperCase() : window.primarySidebarTitle
                color: window.headingTextColor
                font.pixelSize: 11
                elide: Text.ElideRight
            }
            GroupDragArea {
                anchors.fill: parent
                anchors.rightMargin: actions.width + (sidebarClose.visible ? sidebarClose.width : 0)
                objectName: "drag-group-sidebar-" + sidebarTitle.groupId
                region: sidebarTitle.region
                groupId: sidebarTitle.groupId
                title: sidebarTitle.nodeData ? sidebarTitle.nodeData.activeTitle || "" : ""
                canDrag: !!(sidebarTitle.nodeData && sidebarTitle.nodeData.tabs && sidebarTitle.nodeData.tabs.length > 0)
            }
            ToolButton {
                id: actions
                anchors.right: sidebarClose.visible ? sidebarClose.left : parent.right
                anchors.rightMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                width: 24
                height: 24
                text: "⋯"
                Accessible.name: qsTr("Sidebar actions")
                onClicked: sidebarActions.open()
                Menu {
                    id: sidebarActions
                    MenuItem {
                        text: qsTr("New View Tab")
                        enabled: !sidebarTitle.groupLocked
                        onTriggered: workbench.addRegionGroupItem("sidebar", sidebarTitle.groupId, "", qsTr("New View"))
                    }
                    MenuItem {
                        text: qsTr("Hide Primary Side Bar")
                        onTriggered: workbench.setRegionVisible("sidebar", false)
                    }
                }
            }
            CloseActiveTabButton {
                id: sidebarClose
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: 28
                height: 24
                region: sidebarTitle.region
                groupId: sidebarTitle.groupId
                nodeData: sidebarTitle.nodeData
                visible: window.closeButtonPlacementFor(region, groupId) === "bar"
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
            readonly property bool activeGroup: region !== "editor" || !workbench || groupId === (
                workbench.maximizedEditorGroupId ||
                (window.nodeContainsGroup(window.editorTree, dockDragState.focusedEditorGroupId)
                 ? dockDragState.focusedEditorGroupId : workbench.editorGroupId))
            readonly property var tabs: nodeData && nodeData.tabs ? nodeData.tabs : []
            readonly property string tabOrder: JSON.stringify(tabs.map(tab => tab.itemId))
            property string activeItemId: nodeData && nodeData.activeItemId
                                         ? nodeData.activeItemId : ""
            property bool overflowRequired: false
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            Rectangle {
                anchors.fill: parent
                visible: !!window.tabAppearance
                color: window.tabAppearance && window.tabAppearance.connected ? window.tabAppearance.connected.strip
                       : window.tabAppearance && horizontalStrip.region === "editor" ? window.tabAppearance.background
                                                                                       : window.panelBackgroundColor
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: window.splitterColor
                }
            }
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
                horizontalWheelScroll.stop()
                if (!horizontalStrip.nodeData || !horizontalStrip.nodeData.tabs)
                    return
                const index = tabs.findIndex(tab => tab.itemId === itemId)
                const row = index < 0 ? null : horizontalGroupTabs.itemAt(index)
                if (!row)
                    return
                if (row.x < horizontalTabsViewport.contentX)
                    horizontalTabsViewport.contentX = row.x
                else if (row.x + row.width > horizontalTabsViewport.contentX + horizontalTabsViewport.width)
                    horizontalTabsViewport.contentX = row.x + row.width - horizontalTabsViewport.width
            }
            property string pendingVisibleItemId: ""
            function scheduleActiveTabReveal() {
                pendingVisibleItemId = activeItemId
                horizontalWheelScroll.stop()
                horizontalRevealTimer.restart()
            }
            onActiveItemIdChanged: scheduleActiveTabReveal()
            onNodeDataChanged: {
                scheduleActiveTabReveal()
                scheduleOverflowUpdate()
            }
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
            TabStripScrollBar {
                id: horizontalTabScrollBar
                objectName: "tab-scrollbar-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                thumbObjectName: "tab-scrollbar-thumb-" + horizontalStrip.region + "-" + horizontalStrip.groupId
                viewport: horizontalTabsViewport
                overflowRequired: horizontalStrip.overflowRequired
                accessibleLabel: "Horizontal tab strip scrollbar"
                thumbColor: window.scrollbarThumbColor
                barHeight: window.overflowScrollbarHeight
                onInteractionStarted: horizontalWheelScroll.stop()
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
                        horizontalWheelScroll.stop()
                        contentX = clampContentX(contentX)
                        horizontalStrip.scheduleOverflowUpdate()
                    }
                    onWidthChanged: {
                        horizontalWheelScroll.stop()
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
                            model: JSON.parse(horizontalStrip.tabOrder)
                            delegate: Item {
                                id: horizontalTabDelegate
                                required property string modelData
                                required property int index
                                property var tabData: horizontalStrip.tabs[index] || ({})
                                implicitWidth: window.tabAppearance ? tab.fittedWidth : horizontalStrip.tabWidth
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
                                    appearance: window.tabAppearance
                                    inlineCloseVisible: window.closeButtonPlacementFor(region, groupId) === "tab"
                                    previousTabSelected: index > 0 && !!(horizontalStrip.tabs[index - 1] &&
                                                                         horizontalStrip.tabs[index - 1].selected)
                                    activeGroup: horizontalStrip.activeGroup
                                    focusTracked: !!window.tabAppearance
                                    closeBehavior: tabData.closeBehavior
                                    selected: tabData.selected
                                    closable: tabData.closable
                                    pinned: tabData.pinned
                                    index: horizontalTabDelegate.index
                                    tabCount: horizontalGroupTabs.count
                                    dragState: dockDragState
                                    dropTargets: dockDragState.dockRegionTargets
                                    groupTargets: dockDragState.regionGroupTargets
                                    maximumTabWidth: window.tabAppearance ? Infinity : horizontalStrip.tabWidth
                                }
                            }
                        }
                    }
                    WheelHandler {
                        enabled: horizontalTabsViewport.contentWidth > horizontalTabsViewport.width
                        target: null
                        onWheel: function(event) {
                            const pixelDelta = event.pixelDelta.x !== 0 ? event.pixelDelta.x
                                               : event.pixelDelta.y
                            const angleDelta = event.angleDelta.x !== 0 ? event.angleDelta.x
                                               : event.angleDelta.y
                            const delta = pixelDelta !== 0
                                          ? pixelDelta * 0.6 : angleDelta * 0.2
                            horizontalWheelScroll.stop()
                            horizontalWheelScroll.from = horizontalTabsViewport.contentX
                            horizontalWheelScroll.to = horizontalTabsViewport.clampContentX(
                                horizontalTabsViewport.contentX - delta
                            )
                            horizontalWheelScroll.start()
                            event.accepted = true
                        }
                    }
                    NumberAnimation {
                        id: horizontalWheelScroll
                        target: horizontalTabsViewport
                        property: "contentX"
                         duration: window.systemReducedMotion ? 0 : 110
                        easing.type: Easing.OutCubic
                    }
                    DragHandler {
                        acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                        target: null
                        onActiveChanged: if (active) {
                            horizontalWheelScroll.stop()
                            horizontalTabsViewport.touchStartContentX = horizontalTabsViewport.contentX
                        }
                        onTranslationChanged: if (active)
                            horizontalTabsViewport.contentX = horizontalTabsViewport.clampContentX(
                                horizontalTabsViewport.touchStartContentX - translation.x
                            )
                    }
                    GroupDragArea {
                        visible: window.dragGroupsFromTabStrip
                        x: Math.max(0, horizontalTabsViewport.contentWidth - horizontalTabsViewport.contentX)
                        width: Math.max(0, parent.width - x)
                        height: parent.height
                        canDrag: width > 0 && horizontalStrip.tabs.length > 0
                        objectName: window.dragGroupsFromTabStrip ? "drag-group-" + region + "-" + groupId : ""
                        region: horizontalStrip.region
                        groupId: horizontalStrip.groupId
                        title: horizontalStrip.nodeData ? horizontalStrip.nodeData.activeTitle || "" : ""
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
                            model: JSON.parse(horizontalStrip.tabOrder)
                            delegate: MenuItem {
                                required property string modelData
                                required property int index
                                property var tabData: horizontalStrip.tabs[index] || ({})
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
                    Layout.preferredWidth: window.tabAppearance ? 28 : -1
                    Layout.fillHeight: true
                    Accessible.name: "Add tab to " + horizontalStrip.region + " group"
                    Accessible.description: horizontalStrip.groupLocked
                                             ? "Group locked; new dock items cannot be added"
                                             : "Add a new dock tab to this group"
                    ToolTip.visible: hovered
                    ToolTip.text: horizontalStrip.groupLocked ? "Group is locked" : "Add a tab"
                    onClicked: horizontalAddTabMenu.popup()
                }
                CloseActiveTabButton {
                    region: horizontalStrip.region
                    groupId: horizontalStrip.groupId
                    nodeData: horizontalStrip.nodeData
                    Layout.preferredWidth: 28
                    Layout.fillHeight: true
                    visible: window.closeButtonPlacementFor(region, groupId) === "bar"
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
            readonly property real groupControlHeight: window.tabAppearance ? 26 : 0
            readonly property var tabs: nodeData && nodeData.tabs ? nodeData.tabs : []
            readonly property string tabOrder: JSON.stringify(tabs.map(tab => tab.itemId))
            property string activeItemId: nodeData && nodeData.activeItemId
                                         ? nodeData.activeItemId : ""
            property bool overflowRequired: false
            Accessible.name: region + " tabs"
            Accessible.role: Accessible.PageTabList
            spacing: window.metrics.verticalTabSpacing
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
            function ensureTabVisible(itemId) {
                verticalWheelScroll.stop()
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
            property string pendingVisibleItemId: ""
            function scheduleActiveTabReveal() {
                pendingVisibleItemId = activeItemId
                verticalWheelScroll.stop()
                verticalRevealTimer.restart()
            }
            onActiveItemIdChanged: scheduleActiveTabReveal()
            onNodeDataChanged: {
                scheduleActiveTabReveal()
                scheduleOverflowUpdate()
            }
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
                    verticalWheelScroll.stop()
                    contentY = clampContentY(contentY)
                    verticalStrip.scheduleOverflowUpdate()
                }
                onHeightChanged: {
                    verticalWheelScroll.stop()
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
                        model: JSON.parse(verticalStrip.tabOrder)
                        delegate: Item {
                            id: verticalTabDelegate
                            required property string modelData
                            required property int index
                            property var tabData: verticalStrip.tabs[index] || ({})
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
                                appearance: window.tabAppearance
                                inlineCloseVisible: window.closeButtonPlacementFor(region, groupId) === "tab"
                                closeBehavior: tabData.closeBehavior
                                selected: tabData.selected
                                closable: tabData.closable
                                pinned: tabData.pinned
                                index: verticalTabDelegate.index
                                tabCount: verticalGroupTabs.count
                                dragState: dockDragState
                                dropTargets: dockDragState.dockRegionTargets
                                groupTargets: dockDragState.regionGroupTargets
                            }
                        }
                    }
                }
                WheelHandler {
                    enabled: verticalTabsViewport.contentHeight > verticalTabsViewport.height
                    target: null
                    onWheel: function(event) {
                        const delta = event.pixelDelta.y !== 0
                                      ? event.pixelDelta.y * 0.6 : event.angleDelta.y * 0.15
                        verticalWheelScroll.stop()
                        verticalWheelScroll.from = verticalTabsViewport.contentY
                        verticalWheelScroll.to = verticalTabsViewport.clampContentY(
                            verticalTabsViewport.contentY - delta
                        )
                        verticalWheelScroll.start()
                        event.accepted = true
                    }
                }
                NumberAnimation {
                    id: verticalWheelScroll
                    target: verticalTabsViewport
                    property: "contentY"
                     duration: window.systemReducedMotion ? 0 : 110
                    easing.type: Easing.OutCubic
                }
                DragHandler {
                    acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                    target: null
                    onActiveChanged: if (active) {
                        verticalWheelScroll.stop()
                        verticalTabsViewport.touchStartContentY = verticalTabsViewport.contentY
                    }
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
                        model: JSON.parse(verticalStrip.tabOrder)
                        delegate: MenuItem {
                            required property string modelData
                            required property int index
                            property var tabData: verticalStrip.tabs[index] || ({})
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
            GridLayout {
                Layout.fillWidth: true
                readonly property bool closeAtEnd: window.closeButtonPlacementFor(verticalStrip.region, verticalStrip.groupId) === "bar"
                columns: (window.tabAppearance ? 3 : 1) + (closeAtEnd && window.tabAppearance ? 1 : 0)
                rowSpacing: verticalStrip.spacing
                columnSpacing: 0
                Item { visible: !!window.tabAppearance; Layout.fillWidth: true }
                ToolButton {
                    objectName: "add-tab-" + verticalStrip.region + "-" + verticalStrip.groupId
                    Layout.fillWidth: !window.tabAppearance
                    Layout.preferredWidth: window.tabAppearance ? 28 : -1
                    Layout.preferredHeight: window.tabAppearance ? verticalStrip.groupControlHeight
                                                                 : window.metrics.addTabButtonHeight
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
                    Layout.fillWidth: !window.tabAppearance
                    Layout.preferredWidth: window.tabAppearance ? 32 : -1
                    Layout.preferredHeight: window.tabAppearance ? verticalStrip.groupControlHeight : 40
                    Accessible.name: "Drag " + verticalStrip.region + " group"
                    Label {
                        anchors.centerIn: parent
                        text: window.tabAppearance ? "⋯" : "⋮"
                        color: window.tabIconTextColor
                    }
                    HoverHandler { id: sidebarHandleHover }
                    ToolTip.visible: !!window.tabAppearance && sidebarHandleHover.hovered
                    ToolTip.text: qsTr("Drag dock group")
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
                CloseActiveTabButton {
                    region: verticalStrip.region
                    groupId: verticalStrip.groupId
                    nodeData: verticalStrip.nodeData
                    visible: parent.closeAtEnd
                    Layout.alignment: Qt.AlignRight
                    Layout.preferredWidth: 28
                    Layout.preferredHeight: 26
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
            handle: SplitterHandle {
                objectName: "splitter-handle-" + editorSplit.region + "-" +
                             (editorSplit.nodeData ? editorSplit.nodeData.id : "")
                orientation: editorSplit.orientation
                implicitWidth: window.metrics.nestedSplitterThickness
                implicitHeight: window.metrics.nestedSplitterThickness
                Accessible.name: editorSplit.region + " group splitter"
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
                model: editorSplit.nodeData && editorSplit.nodeData.type === "split"
                       ? editorSplit.nodeData.children.length : 0
                delegate: Loader {
                    required property int index
                    property var childNode: editorSplit.nodeData && editorSplit.nodeData.children
                                            ? editorSplit.nodeData.children[index] : null
                    property real ratio: editorSplit.nodeData && editorSplit.nodeData.sizes
                                         ? editorSplit.nodeData.sizes[index] || 0 : 0
                    property string region: editorSplit.region
                    visible: region !== "editor" || !workbench || !workbench.maximizedEditorGroupId ||
                             window.nodeContainsGroup(childNode, workbench.maximizedEditorGroupId)
                    sourceComponent: editorNodeComponent
                    SplitView.preferredWidth: editorSplit.orientation === Qt.Horizontal
                                              ? editorSplit.width * ratio : -1
                    SplitView.preferredHeight: editorSplit.orientation === Qt.Vertical
                                               ? editorSplit.height * ratio : -1
                    SplitView.minimumWidth: childNode ? Math.max(120, childNode.minimumWidth) : 120
                    SplitView.minimumHeight: childNode ? Math.max(100, childNode.minimumHeight) : 100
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
