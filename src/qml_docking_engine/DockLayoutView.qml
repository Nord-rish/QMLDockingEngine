import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Item {
    id: root
    objectName: "dock-layout-view"

    property var adapter: null
    property Component contentDelegate: defaultContent
    property string closeButtonPlacement: "none"
    property var groupCloseButtonPlacements: ({})
    property bool reducedMotion: false
    property var layoutData: adapter
                              ? JSON.parse(adapter.layoutJson)
                              : ({"items": {}, "root": null})

    property color groupColor: "#1e2127"
    property color groupHeaderColor: "#24272e"
    property color tabStripColor: "#202329"
    property color selectedTabColor: "#1e2127"
    property color textColor: "#e6e8ee"
    property color mutedTextColor: "#9097a5"
    property color splitterColor: "#30343d"
    property color splitterHoverColor: "#596073"
    property color accentColor: "#8294ff"
    property real edgeDropFraction: 0.24
    property real insertionLineThickness: 2 / Math.max(1, Screen.devicePixelRatio)
    property real minimumDragPreviewWidth: 128
    property real maximumDragPreviewWidth: 360
    readonly property real groupChromeHeight: 72
    readonly property real splitterThickness: 5
    signal dropRejected(string message)

    property var dockGroupTargets: []
    property var dockTabTargets: []
    property bool tabDragging: false
    property string draggedItemId: ""
    property string draggedGroupId: ""
    property int draggedIndex: -1
    property real dragSceneX: 0
    property real dragSceneY: 0

    property real minimumDockWidth: layoutData.root && adapter
                                    ? adapter.minimumSize(layoutData.root.id)[0] : 0
    property real minimumDockHeight: layoutData.root && adapter
                                     ? adapter.minimumSize(layoutData.root.id)[1] : 0
    readonly property var viewMinimum: layoutData.root && adapter
                                       ? adapter.viewMinimumSize(layoutData.root.id, groupChromeHeight, splitterThickness)
                                       : [0, 0]
    implicitWidth: viewMinimum[0]
    implicitHeight: viewMinimum[1]

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut
        enabled: root.visible && root.tabDragging
        onActivated: root.cancelTabDrag()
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

    HoverHandler {
        objectName: "dock-drag-cursor-handler"
        enabled: root.tabDragging
        cursorShape: Qt.ClosedHandCursor
    }

    function registerGroup(group) {
        dockGroupTargets = dockGroupTargets.concat([group])
    }

    function unregisterGroup(group) {
        dockGroupTargets = dockGroupTargets.filter(function(candidate) {
            return candidate !== group
        })
    }

    function registerTab(tab) {
        dockTabTargets = dockTabTargets.concat([tab])
    }

    function unregisterTab(tab) {
        dockTabTargets = dockTabTargets.filter(function(candidate) {
            return candidate !== tab
        })
    }

    function groupAt(scenePosition) {
        for (let i = dockGroupTargets.length - 1; i >= 0; --i) {
            const target = dockGroupTargets[i]
            const area = target ? target.contentDropArea : null
            if (!target || !target.nodeData || !target.visible ||
                    !area || area.width <= 0 || area.height <= 0)
                continue
            const position = area.mapFromItem(null, scenePosition)
            if (position.x >= 0 && position.y >= 0 &&
                    position.x <= area.width && position.y <= area.height)
                return target
        }
        return null
    }

    function tabAt(scenePosition, groupId) {
        let nearest = null
        let nearestDistance = Number.POSITIVE_INFINITY
        for (let i = dockTabTargets.length - 1; i >= 0; --i) {
            const target = dockTabTargets[i]
            if (!target || !target.visible || (groupId && target.dockGroupId !== groupId))
                continue
            const viewport = target.dockGroupItem.tabViewport
            const viewportPosition = viewport.mapFromItem(null, scenePosition)
            if (viewportPosition.x < 0 || viewportPosition.x > viewport.width ||
                    viewportPosition.y < 0 || viewportPosition.y > viewport.height)
                continue
            const position = target.mapFromItem(null, scenePosition)
            if (position.x >= 0 && position.y >= 0 &&
                    position.x <= target.width && position.y <= target.height)
                return {
                    tab: target,
                    position: position,
                    after: position.x >= target.width / 2,
                }

            const strip = target.dockGroupItem ? target.dockGroupItem.tabStripDropArea : null
            if (!strip || !strip.visible)
                continue
            const stripPosition = strip.mapFromItem(null, scenePosition)
            if (stripPosition.x < 0 || stripPosition.y < 0 ||
                    stripPosition.x > strip.width || stripPosition.y > strip.height)
                continue
            const centerX = target.mapToItem(strip, target.width / 2, target.height / 2).x
            const distance = Math.abs(stripPosition.x - centerX)
            if (distance < nearestDistance) {
                nearestDistance = distance
                nearest = {
                    tab: target,
                    position: position,
                    after: stripPosition.x >= centerX,
                }
            }
        }
        return nearest
    }

    function tabStripTailAt(scenePosition) {
        for (let i = dockGroupTargets.length - 1; i >= 0; --i) {
            const target = dockGroupTargets[i]
            const strip = target ? target.tabStripDropArea : null
            if (!target || !target.nodeData || !target.visible || !strip ||
                    strip.width <= 0 || strip.height <= 0)
                continue
            const position = strip.mapFromItem(null, scenePosition)
            if (position.x < 0 || position.y < 0 ||
                    position.x > strip.width || position.y > strip.height ||
                    tabAt(scenePosition, target.nodeData.id))
                continue
            let lastTab = null
            for (let j = 0; j < dockTabTargets.length; ++j) {
                const candidate = dockTabTargets[j]
                if (candidate && candidate.dockGroupId === target.nodeData.id &&
                        (!lastTab || candidate.dockIndex > lastTab.dockIndex))
                    lastTab = candidate
            }
            const trailingEdge = lastTab
                                 ? lastTab.mapToItem(strip, lastTab.width, lastTab.height / 2).x
                                 : 0
            if (position.x >= trailingEdge)
                return target
        }
        return null
    }

    function tabStripTailX(group) {
        if (!group || !group.nodeData || !group.tabStripDropArea)
            return 0
        let lastTab = null
        for (let i = 0; i < dockTabTargets.length; ++i) {
            const candidate = dockTabTargets[i]
            if (candidate && candidate.dockGroupId === group.nodeData.id &&
                    (!lastTab || candidate.dockIndex > lastTab.dockIndex))
                lastTab = candidate
        }
        return lastTab ? lastTab.mapToItem(group.tabStripDropArea,
                                           lastTab.width, lastTab.height / 2).x : 0
    }

    function tabInsertionPosition(group, scenePosition) {
        if (!tabDragging || !group || !group.nodeData || !group.tabStripDropArea)
            return -1
        const strip = group.tabStripDropArea
        const position = strip.mapFromItem(null, scenePosition)
        if (position.x < 0 || position.y < 0 ||
                position.x > strip.width || position.y > strip.height)
            return -1
        const target = tabAt(scenePosition, group.nodeData.id)
        if (target) {
            const tabPosition = target.tab.mapToItem(strip, 0, 0)
            return tabPosition.x + (target.after ? target.tab.width : 0)
        }
        return tabStripTailAt(scenePosition) === group ? tabStripTailX(group) : -1
    }

    function dropEdge(group, scenePosition) {
        const area = group.contentDropArea
        if (!area || group.tabIds.length === 0)
            return "center"
        const position = area.mapFromItem(null, scenePosition)
        const horizontal = Math.min(position.x / area.width,
                                    (area.width - position.x) / area.width)
        const vertical = Math.min(position.y / area.height,
                                  (area.height - position.y) / area.height)
        if (Math.min(horizontal, vertical) >= edgeDropFraction)
            return "center"
        if (horizontal < vertical)
            return position.x < area.width / 2 ? "left" : "right"
        return position.y < area.height / 2 ? "top" : "bottom"
    }

    function dropPreviewEdge(group) {
        if (!tabDragging || groupAt(Qt.point(dragSceneX, dragSceneY)) !== group)
            return ""
        const edge = dropEdge(group, Qt.point(dragSceneX, dragSceneY))
        return canDock(group, edge) ? edge : ""
    }

    function edgeOrientation(edge) {
        if (edge === "center")
            return ""
        return edge === "left" || edge === "right" ? "horizontal" : "vertical"
    }

    function canDock(group, edge) {
        return adapter && adapter.canDockItem(draggedItemId, group.nodeData.id,
                                              edgeOrientation(edge), group.width, group.height,
                                              groupChromeHeight, splitterThickness)
    }

    function canDragTab(itemId, sourceGroupId) {
        // Read layoutData so eligibility updates when the adapter changes.
        if (!adapter || !layoutData.items[itemId])
            return false
        for (const group of dockGroupTargets) {
            if (!group || !group.visible || !group.nodeData || group.width <= 0 || group.height <= 0)
                continue
            const groupId = group.nodeData.id
            if (groupId === sourceGroupId && adapter.canReorderItem(groupId, itemId))
                return true
            const orientations = groupId === sourceGroupId ? ["horizontal", "vertical"] : ["", "horizontal", "vertical"]
            if (orientations.some(orientation => adapter.canDockItem(itemId, groupId, orientation,
                    group.width, group.height, groupChromeHeight, splitterThickness)))
                return true
        }
        return false
    }

    function cancelTabDrag() {
        tabDragging = false
        draggedItemId = ""
        draggedGroupId = ""
        draggedIndex = -1
    }

    function finishTabDrag(itemId, sourceGroupId, sourceIndex, scenePosition) {
        if (!adapter) {
            cancelTabDrag()
            return
        }
        const tabDrop = tabAt(scenePosition, "")
        let group = null
        let index = -1
        let edge = "center"
        if (tabDrop) {
            group = tabDrop.tab.dockGroupItem
            index = tabDrop.tab.dockIndex + (tabDrop.after ? 1 : 0)
            if (sourceGroupId === group.nodeData.id && sourceIndex < index)
                index -= 1
        } else {
            group = tabStripTailAt(scenePosition)
            if (!group) {
                group = groupAt(scenePosition)
                if (group)
                    edge = dropEdge(group, scenePosition)
            }
        }
        cancelTabDrag()
        if (group && !adapter.dockItem(itemId, group.nodeData.id, edgeOrientation(edge),
                                       edge === "left" || edge === "top", index,
                                       group.width, group.height, groupChromeHeight, splitterThickness))
            dropRejected(qsTr("The target is locked, too small, or cannot accept this tab."))
    }

    Loader {
        anchors.fill: parent
        active: root.layoutData.root !== null
        property var nodeData: root.layoutData.root
        sourceComponent: nodeComponent
        onLoaded: item.nodeData = nodeData
        onNodeDataChanged: if (item) item.nodeData = nodeData
    }

    Rectangle {
        id: tabDragPreview
        objectName: "dock-tab-drag-preview"
        property var dockItem: root.layoutData.items[root.draggedItemId]
        property point pointerPosition: root.mapFromItem(
            null, Qt.point(root.dragSceneX, root.dragSceneY)
        )
        visible: root.tabDragging && !!dockItem
        z: 1000
        width: Math.min(
            Math.max(root.minimumDragPreviewWidth, dragLabelMetrics.width + 58),
            Math.max(0, Math.min(root.maximumDragPreviewWidth, root.width - 16))
        )
        height: 40
        x: Math.max(8, Math.min(root.width - width - 8, pointerPosition.x + 4))
        y: Math.max(8, Math.min(root.height - height - 8, pointerPosition.y + 4))
        radius: 6
        color: "#353942"
        border.color: root.accentColor
        border.width: 1
        TextMetrics {
            id: dragLabelMetrics
            font: dragLabel.font
            text: dragLabel.text
        }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            spacing: 8
            Label {
                text: "⠿"
                color: root.accentColor
                font.pixelSize: 16
            }
            Label {
                id: dragLabel
                objectName: "dock-tab-drag-preview-label"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: tabDragPreview.dockItem
                      ? (tabDragPreview.dockItem.icon
                         ? tabDragPreview.dockItem.icon + "  " : "") +
                        tabDragPreview.dockItem.title
                      : ""
                color: root.textColor
                font.pixelSize: 12
                font.bold: true
            }
        }
    }

    Component {
        id: nodeComponent
        Loader {
            property var nodeData
            sourceComponent: !nodeData ? null : nodeData.type === "group"
                             ? groupComponent : splitComponent
            onLoaded: item.nodeData = nodeData
            onNodeDataChanged: if (item) item.nodeData = nodeData
        }
    }

    Component {
        id: splitComponent
        SplitView {
            id: splitView
            objectName: nodeData ? "dock-split-" + nodeData.id : "dock-split"
            property var nodeData
            orientation: nodeData && nodeData.orientation === "vertical"
                         ? Qt.Vertical : Qt.Horizontal
            handle: Rectangle {
                objectName: splitView.nodeData
                            ? "dock-splitter-" + splitView.nodeData.id : "dock-splitter"
                implicitWidth: splitView.orientation === Qt.Horizontal ? root.splitterThickness : 1
                implicitHeight: splitView.orientation === Qt.Vertical ? root.splitterThickness : 1
                color: SplitHandle.pressed ? root.accentColor
                      : splitHandleHover.hovered ? root.splitterHoverColor : root.splitterColor
                HoverHandler { id: splitHandleHover }
            }
            onResizingChanged: {
                if (resizing || !nodeData || !root.adapter)
                    return
                const sizes = []
                let extent = 0
                for (let i = 0; i < childPanes.count; ++i) {
                    const pane = childPanes.objectAt(i)
                    const size = orientation === Qt.Horizontal ? pane.width : pane.height
                    sizes.push(size)
                    extent += size
                }
                if (extent > 0)
                    root.adapter.resizeSplit(nodeData.id, sizes, extent)
            }
            StableRepeater {
                id: childPanes
                target: splitView
                // Keep each pane delegate alive when the layout object is
                // replaced; the delegate rebinds to the child at its index
                // instead of the whole split rebuilding.
                modelCount: splitView.nodeData && splitView.nodeData.type === "split"
                            ? splitView.nodeData.children.length : 0
                delegate: Component {
                    Loader {
                        required property int index
                        property var childData: splitView.nodeData && splitView.nodeData.children
                                                ? splitView.nodeData.children[index] : null
                        property real ratio: splitView.nodeData && splitView.nodeData.sizes
                                             ? splitView.nodeData.sizes[index] || 0 : 0
                        property var minimum: childData && root.adapter ? root.adapter.viewMinimumSize(
                            childData.id, root.groupChromeHeight, root.splitterThickness) : [0, 0]
                        SplitView.minimumWidth: minimum[0]
                        SplitView.minimumHeight: minimum[1]
                        SplitView.fillWidth: splitView.orientation === Qt.Horizontal && index === childPanes.count - 1
                        SplitView.fillHeight: splitView.orientation === Qt.Vertical && index === childPanes.count - 1
                        SplitView.preferredWidth: splitView.orientation === Qt.Horizontal
                                                   ? Math.max(minimum[0], splitView.width * ratio) : -1
                        SplitView.preferredHeight: splitView.orientation === Qt.Vertical
                                                    ? Math.max(minimum[1], splitView.height * ratio) : -1
                        sourceComponent: nodeComponent
                        onLoaded: item.nodeData = childData
                        onChildDataChanged: if (item) item.nodeData = childData
                    }
                }
            }
        }
    }

    Component {
        id: groupComponent
        Rectangle {
            id: dockGroup
            property var nodeData
            property var contentDropArea: contentLoader
            property var tabStripDropArea: dockTabStrip
            property Item tabViewport: dockTabsViewport
            property bool overflowRequired: false
            // A Loader can publish the replacement split before unloading this group.
            readonly property var tabIds: nodeData && nodeData.type === "group" ? nodeData.items : []
            readonly property string tabOrder: JSON.stringify(tabIds)
            readonly property string activeItemId: nodeData && nodeData.type === "group"
                                                   ? nodeData.active_item || "" : ""
            readonly property string closePlacement: nodeData &&
                Object.prototype.hasOwnProperty.call(root.groupCloseButtonPlacements, nodeData.id)
                ? root.groupCloseButtonPlacements[nodeData.id] : root.closeButtonPlacement
            readonly property var activeItemInfo: root.layoutData.items[activeItemId]
            objectName: nodeData ? "dock-group-" + nodeData.id : "dock-group"
            color: root.groupColor
            border.color: root.splitterColor
            function updateTabOverflow() {
                const buttonWidth = dockTabOverflowButton.visible
                                    ? dockTabOverflowButton.width : 0
                overflowRequired = dockTabsViewport.contentWidth >
                                   dockTabsViewport.width + buttonWidth + 0.5
            }
            function scheduleTabOverflowUpdate() {
                overflowUpdateTimer.restart()
            }
            onNodeDataChanged: dockGroup.scheduleTabOverflowUpdate()
            Component.onCompleted: {
                root.registerGroup(dockGroup)
                dockGroup.scheduleTabOverflowUpdate()
            }
            Component.onDestruction: root.unregisterGroup(dockGroup)
            Timer {
                id: overflowUpdateTimer
                interval: 0
                onTriggered: dockGroup.updateTabOverflow()
            }

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    height: root.groupChromeHeight / 2
                    color: root.groupHeaderColor
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 10
                        Label {
                            text: "DOCK GROUP"
                            color: root.mutedTextColor
                            font.pixelSize: 10
                            font.bold: true
                            font.letterSpacing: 1
                        }
                        Item { Layout.fillWidth: true }
                    }
                }

                Rectangle {
                    id: dockTabStrip
                    objectName: "dock-tab-strip-" +
                                (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                    Layout.fillWidth: true
                    height: root.groupChromeHeight / 2
                    color: root.tabStripColor
                    Item {
                        anchors.fill: parent
                        TabStripScrollBar {
                            id: dockTabScrollBar
                            objectName: "dock-tab-scrollbar-" +
                                        (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                            thumbObjectName: "dock-tab-scrollbar-thumb-" +
                                             (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                            viewport: dockTabsViewport
                            overflowRequired: dockGroup.overflowRequired
                            accessibleLabel: "Horizontal tab strip scrollbar"
                            thumbColor: root.mutedTextColor
                            barHeight: 6
                            onInteractionStarted: dockTabWheelScroll.stop()
                        }
                        RowLayout {
                            id: dockTabControls
                            anchors.fill: parent
                            spacing: 0
                            Item {
                                id: dockTabsViewport
                                objectName: "dock-tab-viewport-" +
                                            (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true
                                property real contentX: 0
                                property real contentWidth: dockTabsRow.implicitWidth
                                function clampContentX(value) {
                                    return Math.max(0, Math.min(contentWidth - width, value))
                                }
                                onContentWidthChanged: {
                                    dockTabWheelScroll.stop()
                                    contentX = clampContentX(contentX)
                                    dockGroup.scheduleTabOverflowUpdate()
                                }
                                onWidthChanged: {
                                    dockTabWheelScroll.stop()
                                    contentX = clampContentX(contentX)
                                    dockGroup.scheduleTabOverflowUpdate()
                                }
                                property real touchStartContentX: 0

                                RowLayout {
                                    id: dockTabsRow
                                    height: dockTabsViewport.height
                                    width: implicitWidth
                                    x: -dockTabsViewport.contentX
                                    spacing: 0
                                    StableRepeater {
                                        id: dockTabsRepeater
                                        target: dockTabsRow
                                        // Reordering or moving a tab rebinds
                                        // this delegate instead of rebuilding
                                        // every tab in the group.
                                        modelCount: dockGroup.tabIds.length
                                        delegate: Component {
                                            Control {
                                                id: tabItem
                                                required property int index
                                                property string dockItemId: index < dockGroup.tabIds.length
                                                    ? dockGroup.tabIds[index] : ""
                                                property string dockGroupId: dockGroup.nodeData
                                                                              ? dockGroup.nodeData.id : ""
                                                property int dockIndex: index
                                                property var dockGroupItem: dockGroup
                                                objectName: "dock-tab-" + dockGroupId + "-" + dockItemId
                                                property var itemInfo: dockItemId !== ""
                                                    ? root.layoutData.items[dockItemId] : null
                                                property bool selected: dockItemId !== ""
                                                    && dockGroup.activeItemId === dockItemId
                                                activeFocusOnTab: true
                                                Accessible.role: Accessible.PageTab
                                                Accessible.name: itemInfo ? itemInfo.title : dockItemId
                                                Accessible.checkable: true
                                                Accessible.checked: selected
                                                implicitWidth: Math.min(220, tabLabel.implicitWidth + 34 + (inlineClose.visible ? inlineClose.width : 0))
                                                Layout.preferredWidth: implicitWidth
                                                Layout.fillHeight: true
                                                opacity: root.tabDragging && root.draggedItemId === dockItemId
                                                         ? 0.55 : 1
                                                Component.onCompleted: {
                                                    root.registerTab(tabItem)
                                                    if (selected)
                                                        ensureVisible()
                                                }
                                                Component.onDestruction: root.unregisterTab(tabItem)

                                                function ensureVisible() {
                                                    dockTabWheelScroll.stop()
                                                    const position = tabItem.x
                                                    if (position < dockTabsViewport.contentX)
                                                        dockTabsViewport.contentX = dockTabsViewport.clampContentX(position)
                                                    else if (position + width >
                                                             dockTabsViewport.contentX + dockTabsViewport.width)
                                                        dockTabsViewport.contentX = dockTabsViewport.clampContentX(
                                                            position + width - dockTabsViewport.width)
                                                }
                                                onSelectedChanged: if (selected)
                                                    ensureVisible()

                                                DragHandler {
                                                    id: tabDrag
                                                    target: null
                                                    enabled: active || root.canDragTab(tabItem.dockItemId, tabItem.dockGroupId)
                                                    acceptedDevices: PointerDevice.Mouse
                                                    acceptedButtons: Qt.LeftButton
                                                    cursorShape: active ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                                                    onCentroidChanged: if (active) {
                                                        root.dragSceneX = centroid.scenePosition.x
                                                        root.dragSceneY = centroid.scenePosition.y
                                                    }
                                                    onActiveChanged: {
                                                        if (active) {
                                                            root.tabDragging = true
                                                            root.draggedItemId = tabItem.dockItemId
                                                            root.draggedGroupId = tabItem.dockGroupId
                                                            root.draggedIndex = tabItem.dockIndex
                                                            root.dragSceneX = centroid.scenePosition.x
                                                            root.dragSceneY = centroid.scenePosition.y
                                                            return
                                                        }
                                                        if (root.tabDragging &&
                                                                root.draggedItemId === tabItem.dockItemId)
                                                            root.finishTabDrag(
                                                                tabItem.dockItemId,
                                                                root.draggedGroupId,
                                                                root.draggedIndex,
                                                                centroid.scenePosition
                                                            )
                                                    }
                                                    onCanceled: root.cancelTabDrag()
                                                }

                                                Rectangle {
                                                    anchors.fill: parent
                                                    color: tabItem.selected ? root.selectedTabColor : "transparent"
                                                    Rectangle {
                                                        anchors.top: parent.top
                                                        anchors.left: parent.left
                                                        anchors.right: parent.right
                                                        height: 2
                                                        color: tabItem.selected ? root.accentColor : "transparent"
                                                    }
                                                    Rectangle {
                                                        anchors.bottom: parent.bottom
                                                        anchors.horizontalCenter: parent.horizontalCenter
                                                        width: Math.min(parent.width, 24)
                                                        height: 2
                                                        color: root.accentColor
                                                        visible: tabItem.visualFocus
                                                    }
                                                }
                                                Row {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    x: inlineClose.visible ? 5 : (parent.width - width) / 2
                                                    spacing: 7
                                                    Label {
                                                        text: tabItem.itemInfo ? tabItem.itemInfo.icon : ""
                                                        color: tabItem.selected ? root.accentColor : root.mutedTextColor
                                                    }
                                                    Label {
                                                        id: tabLabel
                                                        text: tabItem.itemInfo ? tabItem.itemInfo.title : ""
                                                        width: Math.max(0, tabItem.width - 34 - (inlineClose.visible ? inlineClose.width : 0))
                                                        color: tabItem.selected ? root.textColor : root.mutedTextColor
                                                        font.pixelSize: 12
                                                        elide: Text.ElideRight
                                                    }
                                                }
                                                ToolButton {
                                                    id: inlineClose
                                                    objectName: "dock-close-tab-" + tabItem.dockItemId
                                                    anchors.right: parent.right
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: 24
                                                    height: parent.height
                                                    contentItem: Item {
                                                        CloseDockIcon { anchors.centerIn: parent; color: root.textColor }
                                                    }
                                                    visible: dockGroup.closePlacement === "tab" && !!tabItem.itemInfo &&
                                                             tabItem.itemInfo.close_behavior === "close"
                                                    Accessible.name: qsTr("Close %1").arg(tabLabel.text)
                                                    onClicked: root.adapter.closeItem(tabItem.dockItemId)
                                                }
                                                TapHandler {
                                                    acceptedButtons: Qt.LeftButton
                                                    onTapped: if (root.adapter && dockGroup.nodeData) {
                                                        tabItem.forceActiveFocus(Qt.MouseFocusReason)
                                                        root.adapter.selectItem(dockGroup.nodeData.id, tabItem.dockItemId)
                                                    }
                                                }
                                                Keys.onPressed: function(event) {
                                                    if (!root.adapter)
                                                        return
                                                    if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                                        event.accepted = root.adapter.selectItem(dockGroupId, dockItemId)
                                                        return
                                                    }
                                                    if (event.key === Qt.Key_W && (event.modifiers & Qt.ControlModifier)) {
                                                        event.accepted = root.adapter.closeItem(dockItemId)
                                                        return
                                                    }
                                                    if (event.key !== Qt.Key_Left && event.key !== Qt.Key_Right)
                                                        return
                                                    const next = dockTabsRepeater.objectAt(index + (event.key === Qt.Key_Left ? -1 : 1))
                                                    if (next) {
                                                        root.adapter.selectItem(dockGroupId, next.dockItemId)
                                                        next.forceActiveFocus(Qt.TabFocusReason)
                                                        event.accepted = true
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }

                                WheelHandler {
                                    enabled: dockTabsViewport.contentWidth > dockTabsViewport.width
                                    target: null
                                    onWheel: function(event) {
                                        const pixelDelta = event.pixelDelta.x !== 0 ? event.pixelDelta.x
                                                           : event.pixelDelta.y
                                        const angleDelta = event.angleDelta.x !== 0 ? event.angleDelta.x
                                                           : event.angleDelta.y
                                        const delta = pixelDelta !== 0
                                                      ? pixelDelta * 0.6 : angleDelta * 0.2
                                        dockTabWheelScroll.stop()
                                        dockTabWheelScroll.from = dockTabsViewport.contentX
                                        dockTabWheelScroll.to = dockTabsViewport.clampContentX(
                                            dockTabsViewport.contentX - delta
                                        )
                                        dockTabWheelScroll.start()
                                        event.accepted = true
                                    }
                                }
                                NumberAnimation {
                                    id: dockTabWheelScroll
                                    target: dockTabsViewport
                                    property: "contentX"
                                     duration: root.reducedMotion ? 0 : 110
                                    easing.type: Easing.OutCubic
                                }
                                DragHandler {
                                    objectName: "dock-tab-touch-scroll-handler"
                                    acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                                    target: null
                                    onActiveChanged: if (active) {
                                        dockTabWheelScroll.stop()
                                        dockTabsViewport.touchStartContentX = dockTabsViewport.contentX
                                    }
                                    onTranslationChanged: if (active)
                                        dockTabsViewport.contentX = dockTabsViewport.clampContentX(
                                            dockTabsViewport.touchStartContentX - translation.x
                                        )
                                }
                            }

                            ToolButton {
                                id: dockTabOverflowButton
                                objectName: "dock-tab-overflow-" +
                                            (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                visible: dockGroup.overflowRequired
                                text: "⋯"
                                Layout.preferredWidth: 36
                                Layout.fillHeight: true
                                Accessible.name: "Show tabs in " +
                                                 (dockGroup.nodeData ? dockGroup.nodeData.id : "group")
                                ToolTip.visible: hovered
                                ToolTip.text: "Select any open tab"
                                onClicked: dockTabOverflowMenu.popup()
                                Menu {
                                    id: dockTabOverflowMenu
                                    objectName: "dock-tab-overflow-menu-" +
                                                (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                    Repeater {
                                        id: dockTabOverflowItems
                                        objectName: "dock-tab-overflow-items-" +
                                                    (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                        model: JSON.parse(dockGroup.tabOrder)
                                        delegate: MenuItem {
                                            required property string modelData
                                            required property int index
                                            property var itemInfo: root.layoutData.items[modelData]
                                            objectName: "dock-tab-overflow-item-" +
                                                        (dockGroup.nodeData ? dockGroup.nodeData.id : "") +
                                                        "-" + modelData
                                            text: itemInfo ? itemInfo.title : modelData
                                            checkable: true
                                            checked: dockGroup.activeItemId === modelData
                                        Accessible.name: text + (checked ? ", selected" : "")
                                        onTriggered: {
                                            dockTabWheelScroll.stop()
                                            for (let i = 0; i < dockTabsRepeater.count; ++i) {
                                                const tab = dockTabsRepeater.objectAt(i)
                                                if (!tab || tab.dockItemId !== modelData)
                                                    continue
                                                tab.ensureVisible()
                                                break
                                            }
                                            if (root.adapter && dockGroup.nodeData)
                                                root.adapter.selectItem(dockGroup.nodeData.id, modelData)
                                            }
                                        }
                                    }
                                }
                            }
                            ToolButton {
                                id: closeActiveButton
                                objectName: "dock-close-active-" + (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                Layout.preferredWidth: 28
                                Layout.fillHeight: true
                                contentItem: Item {
                                    CloseDockIcon {
                                        anchors.centerIn: parent
                                        color: closeActiveButton.enabled ? root.textColor : root.mutedTextColor
                                    }
                                }
                                visible: dockGroup.closePlacement === "bar"
                                enabled: !!dockGroup.activeItemInfo && dockGroup.activeItemInfo.close_behavior === "close"
                                Accessible.name: qsTr("Close active tab")
                                ToolTip.visible: hovered && enabled
                                ToolTip.text: qsTr("Close %1").arg(dockGroup.activeItemInfo ? dockGroup.activeItemInfo.title : "")
                                onClicked: root.adapter.closeItem(dockGroup.activeItemId)
                            }
                        }
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 1
                        color: root.splitterColor
                    }
                }
            }

                DockContentLoader {
                    id: contentLoader
                    objectName: "dock-group-content-" +
                                (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    itemId: dockGroup.activeItemId
                    groupId: dockGroup.nodeData ? dockGroup.nodeData.id : ""
                    itemData: root.layoutData.items[itemId] || null
                    contentDelegate: root.contentDelegate
                    loadEmpty: true
                }
            }

            Rectangle {
                id: dropPreview
                objectName: "dock-drop-preview-" +
                            (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                property string edge: root.dropPreviewEdge(dockGroup)
                property var contentArea: dockGroup.contentDropArea
                visible: edge !== ""
                z: 5
                x: contentArea.x + (edge === "right" ? contentArea.width * 0.68 : 0)
                y: contentArea.y + (edge === "bottom" ? contentArea.height * 0.68 : 0)
                width: edge === "center" ? contentArea.width
                       : edge === "left" || edge === "right" ? contentArea.width * 0.32
                       : contentArea.width
                height: edge === "center" ? contentArea.height
                        : edge === "top" || edge === "bottom" ? contentArea.height * 0.32
                        : contentArea.height
                color: root.accentColor
                opacity: 0.16
                border.color: root.accentColor
                border.width: 2
                Label {
                    objectName: "dock-drop-preview-label-" +
                                (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                    anchors.centerIn: parent
                    text: dropPreview.edge === "center"
                          ? "Move here" : "Split " + dropPreview.edge
                    color: root.textColor
                    font.pixelSize: 13
                    font.bold: true
                }
            }

            Rectangle {
                id: tabInsertionLine
                objectName: "dock-tab-insertion-indicator-" +
                            (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                property real position: root.tabInsertionPosition(
                    dockGroup, Qt.point(root.dragSceneX, root.dragSceneY)
                )
                property point alignedPosition: root.alignItemPosition(
                    dockGroup, dockTabStrip.x + position - width / 2, dockTabStrip.y
                )
                visible: position >= 0
                x: alignedPosition.x
                y: alignedPosition.y
                width: root.insertionLineThickness
                height: dockTabStrip.height
                z: 15
                color: root.accentColor
            }
    }
    }

    Component {
        id: defaultContent
        Rectangle {
            property string dockItemId: ""
            property string dockGroupId: ""
            property var dockItem: null
            color: root.groupColor
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 12
                Label {
                    text: dockItem ? dockItem.title : "Empty group"
                    color: root.textColor
                    font.pixelSize: 16
                    font.bold: true
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: root.splitterColor }
                Label {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    text: dockItem ? dockItem.content : "Drop a tab here"
                    color: root.mutedTextColor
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
