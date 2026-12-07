import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Item {
    id: root
    objectName: "dock-layout-view"

    property var adapter: null
    property Component contentDelegate: defaultContent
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
    implicitWidth: minimumDockWidth
    implicitHeight: minimumDockHeight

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
        if (!area || !group.nodeData || group.nodeData.items.length === 0)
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
        return dropEdge(group, Qt.point(dragSceneX, dragSceneY))
    }

    function finishTabDrag(itemId, sourceGroupId, sourceIndex, scenePosition) {
        const tabDrop = tabAt(scenePosition, "")
        if (tabDrop) {
            const targetGroupId = tabDrop.tab.dockGroupId
            const after = tabDrop.after
            let index = tabDrop.tab.dockIndex + (after ? 1 : 0)
            if (sourceGroupId === targetGroupId && sourceIndex < index)
                index -= 1
            tabDragging = false
            draggedItemId = ""
            draggedGroupId = ""
            draggedIndex = -1
            adapter.moveItem(itemId, targetGroupId, index)
            return
        }

        const tailTarget = tabStripTailAt(scenePosition)
        if (tailTarget) {
            tabDragging = false
            draggedItemId = ""
            draggedGroupId = ""
            draggedIndex = -1
            adapter.moveItem(itemId, tailTarget.nodeData.id, -1)
            return
        }

        const target = groupAt(scenePosition)
        tabDragging = false
        draggedItemId = ""
        draggedGroupId = ""
        draggedIndex = -1
        if (!target || !adapter)
            return

        const edge = dropEdge(target, scenePosition)
        if (edge !== "center") {
            const horizontal = edge === "left" || edge === "right"
            adapter.splitItem(
                itemId,
                target.nodeData.id,
                horizontal ? "horizontal" : "vertical",
                edge === "left" || edge === "top"
            )
            return
        }

        adapter.moveItem(itemId, target.nodeData.id, -1)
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
        width: Math.min(Math.max(180, dragLabel.implicitWidth + 58), root.width - 16)
        height: 40
        x: Math.max(8, Math.min(root.width - width - 8, pointerPosition.x + 4))
        y: Math.max(8, Math.min(root.height - height - 8, pointerPosition.y + 4))
        radius: 6
        color: "#353942"
        border.color: root.accentColor
        border.width: 1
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
            sourceComponent: nodeData && nodeData.type === "group"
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
                implicitWidth: splitView.orientation === Qt.Horizontal ? 5 : 1
                implicitHeight: splitView.orientation === Qt.Vertical ? 5 : 1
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
                    const pane = childPanes.itemAt(i)
                    const size = orientation === Qt.Horizontal ? pane.width : pane.height
                    sizes.push(size)
                    extent += size
                }
                if (extent > 0)
                    root.adapter.resizeSplit(nodeData.id, sizes, extent)
            }
            Repeater {
                id: childPanes
                model: splitView.nodeData ? splitView.nodeData.children : []
                delegate: Loader {
                    required property var modelData
                    required property int index
                    property real ratio: splitView.nodeData.sizes[index]
                    property var minimum: root.adapter.minimumSize(modelData.id)
                    SplitView.minimumWidth: minimum[0]
                    SplitView.minimumHeight: minimum[1]
                    SplitView.fillWidth: splitView.orientation === Qt.Horizontal &&
                                         index === splitView.nodeData.children.length - 1
                    SplitView.fillHeight: splitView.orientation === Qt.Vertical &&
                                          index === splitView.nodeData.children.length - 1
                    SplitView.preferredWidth: splitView.orientation === Qt.Horizontal
                                               ? Math.max(minimum[0], splitView.width * ratio) : -1
                    SplitView.preferredHeight: splitView.orientation === Qt.Vertical
                                                ? Math.max(minimum[1], splitView.height * ratio) : -1
                    sourceComponent: nodeComponent
                    onLoaded: item.nodeData = modelData
                    onModelDataChanged: if (item) item.nodeData = modelData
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
            property string activeItemId: nodeData ? nodeData.active_item || "" : ""
            property bool overflowRequired: false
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
            function ensureActiveTabVisible() {
                if (!dockGroup.nodeData)
                    return
                for (let i = 0; i < dockTabsRepeater.count; ++i) {
                    const tab = dockTabsRepeater.itemAt(i)
                    if (!tab || tab.dockItemId !== dockGroup.activeItemId)
                        continue
                    const position = tab.x
                    if (position < dockTabsViewport.contentX)
                        dockTabsViewport.contentX = position
                    else if (position + tab.width >
                             dockTabsViewport.contentX + dockTabsViewport.width)
                        dockTabsViewport.contentX = position + tab.width - dockTabsViewport.width
                    break
                }
            }
            onActiveItemIdChanged: dockGroup.ensureActiveTabVisible()
            onNodeDataChanged: {
                dockGroup.ensureActiveTabVisible()
                dockGroup.scheduleTabOverflowUpdate()
            }
            Component.onCompleted: {
                root.registerGroup(dockGroup)
                dockGroup.ensureActiveTabVisible()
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
                    height: 36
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
                    height: 36
                    color: root.tabStripColor
                    Item {
                        anchors.fill: parent
                        Item {
                            id: dockTabScrollBar
                            objectName: "dock-tab-scrollbar-" +
                                        (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                            x: dockTabsViewport.x
                            y: 0
                            width: dockTabsViewport.width
                            height: 6
                            z: 20
                            visible: true
                            enabled: dockGroup.overflowRequired
                            opacity: dockGroup.overflowRequired ? 1 : 0
                            Accessible.ignored: !dockGroup.overflowRequired
                            property real size: dockTabsViewport.contentWidth > 0
                                                ? Math.min(1, dockTabsViewport.width /
                                                           dockTabsViewport.contentWidth) : 1
                            property real position: {
                                const scrollRange = dockTabsViewport.contentWidth - dockTabsViewport.width
                                return scrollRange > 0 ? dockTabsViewport.contentX / scrollRange : 0
                            }
                            property real thumbWidth: Math.min(width, Math.max(24, width * size))
                            Accessible.name: "Horizontal tab strip scrollbar"

                            Rectangle {
                                id: dockTabScrollThumb
                                objectName: "dock-tab-scrollbar-thumb-" +
                                            (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                                visible: dockGroup.overflowRequired
                                x: dockTabScrollBar.position * Math.max(0, dockTabScrollBar.width - width)
                                anchors.verticalCenter: parent.verticalCenter
                                width: dockTabScrollBar.thumbWidth
                                height: 4
                                radius: 2
                                color: root.mutedTextColor
                                opacity: dockScrollArea.pressed || dockScrollArea.containsMouse
                                         ? 0.85 : 0.5
                            }
                            MouseArea {
                                id: dockScrollArea
                                anchors.fill: parent
                                acceptedButtons: Qt.LeftButton
                                hoverEnabled: true
                                preventStealing: true
                                cursorShape: Qt.SizeHorCursor
                                property real startContentX: 0
                                property real startMouseX: 0
                                onPressed: function(mouse) {
                                    mouse.accepted = true
                                    startContentX = dockTabsViewport.contentX
                                    startMouseX = mouse.x
                                    if (mouse.x < dockTabScrollThumb.x ||
                                            mouse.x > dockTabScrollThumb.x + dockTabScrollThumb.width) {
                                        const trackTravel = dockTabScrollBar.width - dockTabScrollThumb.width
                                        const contentTravel = dockTabsViewport.contentWidth -
                                                              dockTabsViewport.width
                                        if (trackTravel > 0) {
                                            startContentX = dockTabsViewport.clampContentX(
                                                (mouse.x - dockTabScrollThumb.width / 2) *
                                                contentTravel / trackTravel
                                            )
                                            dockTabsViewport.contentX = startContentX
                                        }
                                    }
                                }
                                onPositionChanged: function(mouse) {
                                    if (!pressed)
                                        return
                                    const trackTravel = dockTabScrollBar.width - dockTabScrollThumb.width
                                    const contentTravel = dockTabsViewport.contentWidth -
                                                          dockTabsViewport.width
                                    if (trackTravel > 0)
                                        dockTabsViewport.contentX = dockTabsViewport.clampContentX(
                                            startContentX + (mouse.x - startMouseX) *
                                            contentTravel / trackTravel
                                        )
                                }
                            }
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
                                contentX = clampContentX(contentX)
                                dockGroup.scheduleTabOverflowUpdate()
                            }
                            onWidthChanged: {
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
                                Repeater {
                                    id: dockTabsRepeater
                                    model: dockGroup.nodeData ? dockGroup.nodeData.items : []
                                    delegate: Item {
                                        id: tabItem
                                        required property string modelData
                                        required property int index
                                        property string dockItemId: modelData
                                        property string dockGroupId: dockGroup.nodeData
                                                                      ? dockGroup.nodeData.id : ""
                                        property int dockIndex: index
                                        property int dockTabCount: dockGroup.nodeData
                                                                  ? dockGroup.nodeData.items.length : 0
                                        property var dockGroupItem: dockGroup
                                        objectName: "dock-tab-" + dockGroupId + "-" + dockItemId
                                        property var itemInfo: root.layoutData.items[modelData]
                                        property bool selected: dockGroup.nodeData.active_item === modelData
                                        implicitWidth: Math.min(220, tabLabel.implicitWidth + 34)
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
                                            const position = tabItem.x
                                            if (position < dockTabsViewport.contentX)
                                                dockTabsViewport.contentX = position
                                            else if (position + width >
                                                     dockTabsViewport.contentX + dockTabsViewport.width)
                                                dockTabsViewport.contentX = position + width - dockTabsViewport.width
                                        }
                                        onSelectedChanged: if (selected)
                                            ensureVisible()

                                        DragHandler {
                                            id: tabDrag
                                            target: null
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
                                            onCanceled: {
                                                root.tabDragging = false
                                                root.draggedItemId = ""
                                                root.draggedGroupId = ""
                                                root.draggedIndex = -1
                                            }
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
                                        }
                                        Row {
                                            anchors.centerIn: parent
                                            spacing: 7
                                            Label {
                                                text: tabItem.itemInfo ? tabItem.itemInfo.icon : ""
                                                color: tabItem.selected ? root.accentColor : root.mutedTextColor
                                            }
                                            Label {
                                                id: tabLabel
                                                text: tabItem.itemInfo ? tabItem.itemInfo.title : ""
                                                width: Math.max(0, tabItem.width - 34)
                                                color: tabItem.selected ? root.textColor : root.mutedTextColor
                                                font.pixelSize: 12
                                                elide: Text.ElideRight
                                            }
                                        }
                                        TapHandler {
                                            acceptedButtons: Qt.LeftButton
                                            onTapped: if (root.adapter && dockGroup.nodeData)
                                                root.adapter.selectItem(dockGroup.nodeData.id, tabItem.dockItemId)
                                        }
                                    }
                                }
                            }

                                WheelHandler {
                                    enabled: dockTabsViewport.contentWidth > dockTabsViewport.width
                                    target: null
                                    onWheel: function(event) {
                                        const delta = event.pixelDelta.x !== 0 ? event.pixelDelta.x
                                                      : event.pixelDelta.y !== 0 ? event.pixelDelta.y
                                                      : event.angleDelta.x !== 0 ? event.angleDelta.x
                                                      : event.angleDelta.y
                                    dockTabsViewport.contentX = Math.max(
                                        0, Math.min(
                                            dockTabsViewport.contentWidth - dockTabsViewport.width,
                                            dockTabsViewport.contentX - delta
                                        )
                                    )
                                    event.accepted = true
                                }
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
                                    model: dockGroup.nodeData ? dockGroup.nodeData.items : []
                                    delegate: MenuItem {
                                        required property string modelData
                                        required property int index
                                        property var itemInfo: root.layoutData.items[modelData]
                                        objectName: "dock-tab-overflow-item-" +
                                                    (dockGroup.nodeData ? dockGroup.nodeData.id : "") +
                                                    "-" + modelData
                                        text: itemInfo ? itemInfo.title : modelData
                                        checkable: true
                                        checked: dockGroup.nodeData.active_item === modelData
                                        Accessible.name: text + (checked ? ", selected" : "")
                                        onTriggered: {
                                            for (let i = 0; i < dockTabsRepeater.count; ++i) {
                                                const tab = dockTabsRepeater.itemAt(i)
                                                if (!tab || tab.dockItemId !== modelData)
                                                    continue
                                                const position = tab.x
                                                dockTabsViewport.contentX = Math.max(
                                                    0, Math.min(
                                                        dockTabsViewport.contentWidth - dockTabsViewport.width,
                                                        position < dockTabsViewport.contentX
                                                            ? position : position + tab.width - dockTabsViewport.width
                                                    )
                                                )
                                                break
                                            }
                                            if (root.adapter && dockGroup.nodeData)
                                                root.adapter.selectItem(dockGroup.nodeData.id, modelData)
                                        }
                                    }
                                }
                                DragHandler {
                                    acceptedDevices: PointerDevice.TouchScreen | PointerDevice.TouchPad
                                    target: null
                                    onActiveChanged: if (active)
                                        dockTabsViewport.touchStartContentX = dockTabsViewport.contentX
                                    onTranslationChanged: if (active)
                                        dockTabsViewport.contentX = dockTabsViewport.clampContentX(
                                            dockTabsViewport.touchStartContentX - translation.x
                                        )
                                }
                            }
                            }
                        }
                        }
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 1
                        color: root.splitterColor
                    }
                }

                Loader {
                    id: contentLoader
                    objectName: "dock-group-content-" +
                                (dockGroup.nodeData ? dockGroup.nodeData.id : "")
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    property string activeItemId: dockGroup.nodeData
                                                  ? dockGroup.nodeData.active_item || "" : ""
                    property var itemInfo: root.layoutData.items[activeItemId]
                    sourceComponent: root.contentDelegate
                    onLoaded: assignContent()
                    onActiveItemIdChanged: assignContent()
                    onItemInfoChanged: assignContent()
                    function assignContent() {
                        if (!item)
                            return
                        item.dockItemId = activeItemId
                        item.dockGroupId = dockGroup.nodeData ? dockGroup.nodeData.id : ""
                        item.dockItem = itemInfo || null
                    }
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
