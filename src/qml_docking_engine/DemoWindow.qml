import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import QtQuick.Window
import qml_docking_engine 1.0

ApplicationWindow {
    id: hostWindow
    visible: true
    width: 1280
    height: 790
    title: "Docking Example — QMLDockingEngine"
    color: chromeColor
    flags: Qt.Window | Qt.FramelessWindowHint
    font.pixelSize: 13
    font.family: Qt.platform.os === "windows" ? "Segoe UI" : Qt.application.font.family
    minimumWidth: dockingSurface.minimumWidth + activityRail.width
    minimumHeight: dockingSurface.minimumHeight + titleBar.height + statusBar.height

    readonly property color chromeColor: "#181818"
    readonly property color editorColor: "#131415"
    readonly property color panelColor: "#191a1b"
    readonly property color borderColor: "#2b2b2b"
    readonly property color foreground: "#cccccc"
    readonly property color mutedColor: "#9d9d9d"
    readonly property color accentColor: "#0078d4"
    readonly property string monospace: Qt.platform.os === "windows" ? "Consolas" : "monospace"
    property var workbenchModel: workbench
    property var dockingPresentation: presentation
    property var documentText: Object.create(null)
    readonly property var hiddenItems: JSON.parse(workbenchModel.hiddenViewsJson)
    readonly property var panelPositions: ["top", "bottom", "left", "right"]
    readonly property var panelAlignments: ["left", "center", "right", "justify"]

    palette.window: chromeColor
    palette.windowText: foreground
    palette.base: editorColor
    palette.alternateBase: chromeColor
    palette.text: foreground
    palette.button: chromeColor
    palette.buttonText: foreground
    palette.highlight: accentColor
    palette.highlightedText: "white"
    palette.midlight: "#303031"

    component ChromeButton: Basic.ToolButton {
        id: button
        property string hint: ""
        property color hoverColor: "#2b2b2b"
        implicitWidth: 30
        implicitHeight: 24
        padding: 3
        Accessible.name: hint || text
        ToolTip.visible: hovered && hint !== ""
        ToolTip.text: hint
        ToolTip.delay: 550
        contentItem: Text {
            text: button.text
            font: button.font
            color: button.enabled ? hostWindow.foreground : hostWindow.mutedColor
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 4
            color: button.hovered || button.down || button.checked ? button.hoverColor : "transparent"
            border.width: button.visualFocus ? 1 : 0
            border.color: hostWindow.accentColor
        }
    }

    function toggleMaximized() {
        if (visibility === Window.Maximized)
            showNormal()
        else
            showMaximized()
    }

    function findTabGroup(node, itemId) {
        if (!node)
            return ""
        if (node.type === "group")
            return node.tabs.some(tab => tab.itemId === itemId) ? node.id : ""
        for (const child of node.children) {
            const group = findTabGroup(child, itemId)
            if (group)
                return group
        }
        return ""
    }

    header: Rectangle {
        id: titleBar
        objectName: "editor-example-title-bar"
        implicitHeight: 35
        color: hostWindow.chromeColor

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton
            onPositionChanged: function(mouse) {
                if (pressed && (Math.abs(mouse.x - pressX) > 4 || Math.abs(mouse.y - pressY) > 4))
                    hostWindow.startSystemMove()
            }
            property real pressX: 0
            property real pressY: 0
            onPressed: function(mouse) { pressX = mouse.x; pressY = mouse.y }
            onDoubleClicked: hostWindow.toggleMaximized()
        }

        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(parent.width - 460, 520)
            height: 24
            radius: 5
            color: "#202020"
            border.color: "#353535"
            Text {
                anchors.centerIn: parent
                text: qsTr("Docking Example")
                color: hostWindow.foreground
                font.pixelSize: 12
            }
        }

        Row {
            x: 10
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            Text {
                width: 27
                height: 27
                text: "◈"
                color: "#2fa6ec"
                font.pixelSize: 22
                verticalAlignment: Text.AlignVCenter
                Accessible.ignored: true
            }
            ChromeButton {
                objectName: "editor-example-file-menu-button"
                width: 44
                text: qsTr("File")
                onClicked: fileMenu.open()
                Menu {
                    id: fileMenu
                    y: parent.height
                    MenuItem {
                        text: qsTr("New Editor Tab")
                        onTriggered: workbenchModel.addRegionGroupItem(
                            "editor", workbenchModel.baseGroupId("editor"), "", qsTr("Untitled"))
                    }
                    MenuSeparator {}
                    MenuItem { text: qsTr("Close Window"); onTriggered: hostWindow.close() }
                }
            }
            ChromeButton {
                objectName: "editor-example-view-menu-button"
                width: 48
                text: qsTr("View")
                onClicked: viewMenu.open()
                Menu {
                    id: viewMenu
                    y: parent.height
                    MenuItem {
                        text: qsTr("Primary Side Bar")
                        checkable: true; checked: workbenchModel.sidebarVisible
                        onTriggered: workbenchModel.toggleRegion("sidebar")
                    }
                    MenuItem {
                        text: qsTr("Secondary Side Bar")
                        checkable: true; checked: workbenchModel.secondaryVisible
                        onTriggered: workbenchModel.toggleRegion("secondary")
                    }
                    MenuItem {
                        objectName: "editor-example-panel-visibility-action"
                        text: qsTr("Panel")
                        checkable: true; checked: workbenchModel.panelVisible
                        onTriggered: workbenchModel.toggleRegion("panel")
                    }
                    MenuSeparator {}
                    MenuItem {
                        text: qsTr("Move Primary Side Bar Right")
                        visible: workbenchModel.sidebarPosition === "left"
                        onTriggered: workbenchModel.setSidebarPosition("right")
                    }
                    MenuItem {
                        text: qsTr("Move Primary Side Bar Left")
                        visible: workbenchModel.sidebarPosition === "right"
                        onTriggered: workbenchModel.setSidebarPosition("left")
                    }
                    Menu {
                        title: qsTr("Panel Position")
                        Repeater {
                            model: hostWindow.panelPositions
                            MenuItem {
                                required property string modelData
                                text: modelData[0].toUpperCase() + modelData.slice(1)
                                checkable: true; checked: workbenchModel.panelPosition === modelData
                                onTriggered: workbenchModel.setPanelPosition(modelData)
                            }
                        }
                    }
                    Menu {
                        title: qsTr("Panel Alignment")
                        enabled: workbenchModel.panelPosition === "bottom"
                        Repeater {
                            model: hostWindow.panelAlignments
                            MenuItem {
                                required property string modelData
                                text: modelData[0].toUpperCase() + modelData.slice(1)
                                checkable: true; checked: workbenchModel.panelAlignment === modelData
                                onTriggered: workbenchModel.setPanelAlignment(modelData)
                            }
                        }
                    }
                    MenuItem {
                        text: workbenchModel.panelMaximized ? qsTr("Restore Panel Size") : qsTr("Maximize Panel")
                        enabled: workbenchModel.panelVisible
                        onTriggered: workbenchModel.setPanelMaximized(!workbenchModel.panelMaximized)
                    }
                    MenuItem {
                        text: qsTr("Centered Layout")
                        checkable: true; checked: workbenchModel.centeredEditorLayout
                        onTriggered: workbenchModel.setCenteredEditorLayout(!workbenchModel.centeredEditorLayout)
                    }
                    MenuItem {
                        text: qsTr("Compact Spacing")
                        checkable: true; checked: dockingPresentation.compactMode
                        onTriggered: dockingPresentation.setCompactMode(!dockingPresentation.compactMode)
                    }
                    Menu {
                        title: qsTr("Restore Hidden Tab")
                        enabled: hostWindow.hiddenItems.length > 0
                        Repeater {
                            model: hostWindow.hiddenItems
                            MenuItem {
                                required property var modelData
                                text: modelData.title
                                onTriggered: {
                                    workbenchModel.setItemVisible(modelData.region, modelData.itemId, true)
                                    workbenchModel.setRegionVisible(modelData.region, true)
                                }
                            }
                        }
                    }
                    MenuSeparator {}
                    MenuItem { text: qsTr("Reset Layout…"); onTriggered: dockingSurface.confirmResetLayout() }
                }
            }
        }

        Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            ChromeButton {
                objectName: "editor-example-toggle-sidebar"
                hint: qsTr("Toggle Primary Side Bar")
                checked: workbenchModel.sidebarVisible
                onClicked: workbenchModel.toggleRegion("sidebar")
                LayoutGlyph { position: workbenchModel.sidebarPosition }
            }
            ChromeButton {
                hint: qsTr("Toggle Panel")
                checked: workbenchModel.panelVisible
                onClicked: workbenchModel.toggleRegion("panel")
                LayoutGlyph { position: workbenchModel.panelPosition }
            }
            ChromeButton {
                hint: qsTr("Toggle Secondary Side Bar")
                checked: workbenchModel.secondaryVisible
                onClicked: workbenchModel.toggleRegion("secondary")
                LayoutGlyph { position: workbenchModel.sidebarPosition === "left" ? "right" : "left" }
            }
            Item { width: 8; height: 1 }
            ChromeButton { width: 44; height: titleBar.height; text: "−"; hint: qsTr("Minimize"); onClicked: hostWindow.showMinimized() }
            ChromeButton {
                width: 44; height: titleBar.height
                text: hostWindow.visibility === Window.Maximized ? "❐" : "□"
                hint: qsTr("Maximize or Restore")
                onClicked: hostWindow.toggleMaximized()
            }
            ChromeButton { width: 44; height: titleBar.height; text: "×"; hint: qsTr("Close"); hoverColor: "#c42b1c"; onClicked: hostWindow.close() }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: hostWindow.borderColor }
    }

    component LayoutGlyph: Rectangle {
        property string position
        anchors.centerIn: parent
        width: 15
        height: 12
        radius: 2
        color: "transparent"
        border.color: hostWindow.foreground
        Rectangle {
            x: parent.position === "right" ? parent.width - 5 : 1
            y: parent.position === "bottom" ? parent.height - 4 : 1
            width: parent.position === "bottom" || parent.position === "top" ? parent.width - 2 : 4
            height: parent.position === "bottom" || parent.position === "top" ? 3 : parent.height - 2
            color: parent.parent.checked ? hostWindow.foreground : hostWindow.mutedColor
            opacity: parent.parent.checked ? 0.8 : 0.45
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            id: activityRail
            objectName: "editor-example-dock-rail"
            property var groups: []
            property QtObject dragState: null
            readonly property string region: "sidebar"
            property string lastActiveGroupId: ""
            readonly property string activeGroupId: groups.some(group => group.id === lastActiveGroupId)
                                                     ? lastActiveGroupId : groups.length ? groups[0].id : ""
            readonly property var tabs: {
                const entries = []
                for (const group of groups) {
                    for (const tab of group.tabs)
                        entries.push({tab: tab, group: group})
                }
                return entries
            }
            readonly property string tabOrder: JSON.stringify(tabs.map(entry => entry.tab.itemId))
            Layout.preferredWidth: 48
            Layout.fillHeight: true
            color: hostWindow.chromeColor
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: hostWindow.borderColor }
            Flickable {
                id: railViewport
                anchors.fill: parent
                clip: true
                contentWidth: width
                contentHeight: railItems.implicitHeight
                flickableDirection: Flickable.VerticalFlick
                interactive: false
                WheelHandler {
                    enabled: railViewport.contentHeight > railViewport.height
                    target: null
                    onWheel: function(event) {
                        const delta = event.pixelDelta.y || event.angleDelta.y / 3
                        railViewport.contentY = Math.max(0, Math.min(railViewport.contentHeight - railViewport.height,
                                                                     railViewport.contentY - delta))
                        event.accepted = true
                    }
                }
                Column {
                    id: railItems
                    width: activityRail.width - 1
                    Repeater {
                        model: JSON.parse(activityRail.tabOrder)
                        delegate: DockTab {
                            id: railTab
                            required property string modelData
                            readonly property var entry: activityRail.tabs[index] || {tab: {}, group: {}}
                            readonly property var tab: entry.tab
                            tabStripArea: activityRail
                            width: railItems.width
                            height: 48
                            region: "sidebar"
                            groupId: entry.group.id || ""
                            itemId: modelData
                            title: tab.title || ""
                            icon: tab.icon || ""
                            selected: !!tab.selected
                            showSelection: selected && workbenchModel.sidebarVisible &&
                                           groupId === activityRail.activeGroupId
                            closable: !!tab.closable
                            closeBehavior: tab.closeBehavior || "close"
                            groupLocked: !!tab.groupLocked
                            allowedTargets: tab.allowedTargets || []
                            pinned: !!tab.pinned
                            iconOnly: true
                            focusTracked: workbenchModel.sidebarVisible
                            appearance: dockingSurface.tabAppearance
                            metrics: dockingSurface.metrics
                            dragState: activityRail.dragState
                            dropTargets: dragState ? dragState.dockRegionTargets : []
                            groupTargets: dragState ? dragState.regionGroupTargets : []
                            tabCount: entry.group.tabs ? entry.group.tabs.length : 0
                            onTabSelected: {
                                activityRail.lastActiveGroupId = groupId
                                workbenchModel.setRegionVisible("sidebar", true)
                                dragState.noteTabFocus(region, groupId, itemId)
                            }

                            Rectangle {
                                width: 2
                                height: parent.height
                                color: hostWindow.accentColor
                                visible: railTab.showSelection
                            }
                            ShapeIcon {
                                kind: railTab.itemId === "explorer" ? "files" : railTab.itemId === "outline" ? "outline" : "other"
                                glyph: railTab.icon || railTab.title.charAt(0).toUpperCase()
                                active: railTab.showSelection || railTab.hot
                            }
                        }
                    }
                }
            }
            Rectangle {
                readonly property var insertion: activityRail.dragState
                    ? activityRail.dragState.tabAt(Qt.point(activityRail.dragState.sceneX, activityRail.dragState.sceneY)) : null
                visible: !!insertion && insertion.tab.parent === railItems
                y: visible ? insertion.tab.mapToItem(activityRail, 0, insertion.after ? insertion.tab.height : 0).y : 0
                width: parent.width - 1
                height: 2
                z: 2
                color: hostWindow.accentColor
            }
        }

        DockingSurface {
            id: dockingSurface
            Layout.fillWidth: true
            Layout.fillHeight: true
            workbench: hostWindow.workbenchModel
            presentation: hostWindow.dockingPresentation
            contentDelegate: demoContentDelegate
            controlsVisible: false
            regionCloseButtonPlacements: ({panel: "bar"})
            sidebarTabRail: activityRail
            dragGroupsFromTabStrip: true
            splitterLineWidth: 1
            regionCornerRadius: 8
            regionGutterColor: hostWindow.chromeColor
            contentMargins: 0
            primarySidebarTitle: qsTr("EXPLORER")
            secondarySidebarTitle: qsTr("SECONDARY SIDE BAR")
            editorBackgroundColor: hostWindow.editorColor
            panelBackgroundColor: hostWindow.panelColor
            sidebarBackgroundColor: hostWindow.panelColor
            splitterColor: hostWindow.borderColor
            splitterHoverColor: "#396780"
            focusAccentColor: hostWindow.accentColor
            accentColor: hostWindow.accentColor
            headingTextColor: hostWindow.foreground
            tabIconTextColor: hostWindow.foreground
            contentTitleColor: hostWindow.foreground
            contentTextColor: hostWindow.mutedColor
            groupDragHandleColor: hostWindow.chromeColor
            dropPreviewColor: "#600078d4"
            tabAppearance: ({
                background: hostWindow.chromeColor,
                activeBackground: hostWindow.editorColor,
                activeForeground: "#ffffff",
                foreground: hostWindow.foreground,
                inactiveForeground: hostWindow.mutedColor,
                border: hostWindow.borderColor,
                accent: hostWindow.accentColor,
                hover: "#2b2b2b",
                tabHover: hostWindow.editorColor,
                listSelection: "#37373d",
                connected: {surface: hostWindow.editorColor, strip: "#202122"},
                stripHeight: () => dockingPresentation.compactMode ? 24 : 32
            })
        }
    }

    component ShapeIcon: Item {
        id: glyphItem
        property string kind
        property string glyph
        property bool active: false
        readonly property color stroke: active ? "#d7d7d7" : "#868686"
        anchors.centerIn: parent
        width: 24
        height: 24
        Rectangle {
            visible: parent.kind === "files"
            x: 8; y: 3; width: 13; height: 15
            color: "transparent"
            border.color: parent.stroke
            radius: 1
        }
        Rectangle {
            visible: parent.kind === "files"
            x: 3; y: 7; width: 13; height: 14
            color: hostWindow.chromeColor
            border.color: parent.stroke
            radius: 1
        }
        Rectangle {
            visible: parent.kind === "outline"
            x: 4; y: 4; width: 16; height: 16
            color: "transparent"
            border.color: parent.stroke
            radius: 1
            Column {
                anchors.centerIn: parent
                spacing: 3
                Repeater {
                    model: [8, 6, 8]
                    Rectangle {
                        required property int modelData
                        width: modelData; height: 1
                        color: glyphItem.stroke
                    }
                }
            }
        }
        Text {
            visible: parent.kind === "other"
            anchors.centerIn: parent
            text: parent.glyph
            color: parent.stroke
            font.pixelSize: 20
        }
    }

    component ViewSection: Column {
        id: section
        property string heading
        property bool expanded: true
        property alias rows: sectionBody.data
        width: parent.width

        Basic.ToolButton {
            id: sectionButton
            width: parent.width
            height: 22
            objectName: "editor-example-section-" + section.heading
            text: (section.expanded ? "⌄   " : "›   ") + section.heading.toUpperCase()
            Accessible.name: section.heading
            Accessible.description: section.expanded ? qsTr("Expanded") : qsTr("Collapsed")
            leftPadding: 8
            font.pixelSize: 11
            font.bold: true
            contentItem: Text {
                text: sectionButton.text
                font: sectionButton.font
                color: hostWindow.foreground
                verticalAlignment: Text.AlignVCenter
            }
            onClicked: section.expanded = !section.expanded
            background: Rectangle {
                color: parent.hovered ? "#202020" : hostWindow.chromeColor
                Rectangle { width: parent.width; height: 1; color: hostWindow.borderColor }
            }
        }
        Column {
            id: sectionBody
            width: parent.width
            visible: section.expanded
        }
    }

    footer: Rectangle {
        id: statusBar
        implicitHeight: 22
        color: hostWindow.chromeColor
        Rectangle { width: parent.width; height: 1; color: hostWindow.borderColor }
        RowLayout {
            anchors.fill: parent
            spacing: 9
            ChromeButton {
                Layout.preferredWidth: 34
                Layout.fillHeight: true
                text: "‹›"
                hint: qsTr("Toggle Panel")
                onClicked: workbenchModel.toggleRegion("panel")
                background: Rectangle { color: hostWindow.accentColor }
            }
            Text { text: qsTr("Docking Example"); color: hostWindow.foreground; font.pixelSize: 12 }
            Item { Layout.fillWidth: true }
            Text { text: workbenchModel.activeEditorTitle; color: hostWindow.foreground; font.pixelSize: 12 }
            Text { text: dockingPresentation.compactMode ? qsTr("Compact") : qsTr("Default"); color: hostWindow.foreground; font.pixelSize: 12 }
            Item { Layout.preferredWidth: 4 }
        }
    }

    // Frameless chrome retains native move and resize behavior.
    Item {
        parent: Overlay.overlay
        anchors.fill: parent
        enabled: hostWindow.visibility !== Window.Maximized

        Repeater {
            model: [Qt.TopEdge, Qt.BottomEdge, Qt.LeftEdge, Qt.RightEdge,
                    Qt.TopEdge | Qt.LeftEdge, Qt.TopEdge | Qt.RightEdge,
                    Qt.BottomEdge | Qt.LeftEdge, Qt.BottomEdge | Qt.RightEdge]
            delegate: MouseArea {
                required property int modelData
                readonly property bool leftEdge: Boolean(modelData & Qt.LeftEdge)
                readonly property bool rightEdge: Boolean(modelData & Qt.RightEdge)
                readonly property bool topEdge: Boolean(modelData & Qt.TopEdge)
                readonly property bool bottomEdge: Boolean(modelData & Qt.BottomEdge)
                readonly property bool corner: (leftEdge || rightEdge) && (topEdge || bottomEdge)
                readonly property int edgeSize: 5
                x: rightEdge ? parent.width - width : 0
                y: bottomEdge ? parent.height - height : 0
                width: leftEdge || rightEdge ? edgeSize : parent.width
                height: topEdge || bottomEdge ? edgeSize : parent.height
                cursorShape: corner ? (leftEdge === topEdge ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor)
                                    : leftEdge || rightEdge ? Qt.SizeHorCursor : Qt.SizeVerCursor
                onPressed: hostWindow.startSystemResize(modelData)
            }
        }
    }

    Component {
        id: demoContentDelegate
        Loader {
            id: pane
            property string dockItemId: ""
            property string dockRegion: ""
            property string dockGroupId: ""
            property int dockPaneIndex: -1
            property var dockItem: null
            readonly property string kind: dockItem && dockItem.metadata.demoKind || ""
            sourceComponent: kind === "project-tree" ? projectOutline : kind === "outline" ? outlinePane : kind === "document" ||
                             (kind === "" && dockRegion === "editor") ? documentContent : textPane

            Component {
                id: projectOutline
                ViewSection {
                    heading: qsTr("Docking Example")
                    rows: [Repeater {
                        model: [
                            {id: "layout", icon: "{}", title: "layout.json"},
                            {id: "readme", icon: "ⓘ", title: "README.md"},
                        ]
                        delegate: Basic.ItemDelegate {
                            id: documentLink
                            required property var modelData
                            objectName: "editor-example-select-" + modelData.id
                            width: parent.width
                            height: 22
                            leftPadding: 22
                            topPadding: 0
                            bottomPadding: 0
                            text: modelData.icon + "  " + modelData.title
                            contentItem: Text {
                                text: documentLink.text
                                color: documentLink.enabled ? hostWindow.foreground : hostWindow.mutedColor
                                font: documentLink.font
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            highlighted: workbenchModel.activeEditorTitle === modelData.title
                            readonly property var locations: ({
                                editor: hostWindow.findTabGroup(dockingSurface.editorTree, modelData.id),
                                sidebar: hostWindow.findTabGroup(dockingSurface.sidebarTree, modelData.id),
                                panel: hostWindow.findTabGroup(dockingSurface.panelTree, modelData.id),
                                secondary: hostWindow.findTabGroup(dockingSurface.secondaryTree, modelData.id)
                            })
                            enabled: Object.values(locations).some(group => group !== "")
                            background: Rectangle {
                                color: documentLink.highlighted ? "#37373d"
                                       : documentLink.hovered ? "#2b2b2b" : "transparent"
                            }
                            onClicked: {
                                const region = Object.keys(locations).find(key => locations[key] !== "")
                                if (region && workbenchModel.selectRegionGroupItem(region, locations[region], modelData.id))
                                    workbenchModel.setRegionVisible(region, true)
                            }
                        }
                    }]
                }
            }

            Component {
                id: outlinePane
                Column {
                    ViewSection {
                        heading: qsTr("Dock groups")
                        rows: [Label {
                            width: parent.width
                            height: 22
                            leftPadding: 22
                            verticalAlignment: Text.AlignVCenter
                            text: qsTr("Editor · %1 group(s)").arg(dockingSurface.dockGroups(dockingSurface.editorTree).length)
                        }, Label {
                            width: parent.width
                            height: 22
                            leftPadding: 22
                            verticalAlignment: Text.AlignVCenter
                            text: qsTr("Panel · %1 group(s)").arg(dockingSurface.dockGroups(dockingSurface.panelTree).length)
                        }]
                    }
                    ViewSection {
                        heading: qsTr("Floating groups")
                        expanded: false
                        rows: [Label {
                            width: parent.width
                            height: 22
                            leftPadding: 22
                            verticalAlignment: Text.AlignVCenter
                            text: qsTr("%1 floating group(s)").arg(JSON.parse(workbenchModel.floatingGroupsJson).length)
                        }]
                    }
                }
            }

            Component {
                id: textPane
                Label {
                    leftPadding: 12
                    rightPadding: 12
                    topPadding: pane.dockRegion === "panel" ? 26 : 14
                    bottomPadding: 14
                    text: pane.dockItem ? pane.dockItem.content : qsTr("Drop a tab here")
                    color: hostWindow.foreground
                    font.family: hostWindow.monospace
                    wrapMode: Text.Wrap
                    verticalAlignment: Text.AlignTop
                }
            }

            Component {
                id: documentContent
                ColumnLayout {
                    spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 22
                        Layout.leftMargin: 16
                        spacing: 5
                        Label { text: qsTr("Docking Example"); color: hostWindow.mutedColor; font.pixelSize: 13 }
                        Label { text: "›"; color: hostWindow.mutedColor; font.pixelSize: 16 }
                        Label {
                            visible: text !== ""
                            text: pane.dockItem ? pane.dockItem.icon : ""
                            color: pane.dockItemId === "layout" ? "#e8ab53" : "#519aba"
                            font.pixelSize: 16
                        }
                        Label {
                            Layout.fillWidth: true
                            text: pane.dockItem ? pane.dockItem.title : ""
                            color: hostWindow.mutedColor
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    Basic.ScrollView {
                        id: scroll
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentWidth: availableWidth
                        clip: true
                        Basic.TextArea {
                            id: editor
                            objectName: "editor-example-document-" + pane.dockItemId
                            leftPadding: 64
                            rightPadding: 18
                            topPadding: 2
                            font.family: hostWindow.monospace
                            font.pixelSize: 14
                            color: hostWindow.foreground
                            selectByMouse: true
                            wrapMode: TextEdit.NoWrap
                            text: pane.dockItemId in hostWindow.documentText
                                  ? hostWindow.documentText[pane.dockItemId] : pane.dockItem ? pane.dockItem.content : ""
                            onTextChanged: if (activeFocus && pane.dockItemId !== "")
                                hostWindow.documentText[pane.dockItemId] = text
                            background: Rectangle { color: hostWindow.editorColor }
                            Column {
                                x: 14
                                y: editor.topPadding
                                Repeater {
                                    model: editor.lineCount
                                    delegate: Text {
                                        required property int index
                                        width: 30
                                        height: lineMetrics.height
                                        text: index + 1
                                        font: editor.font
                                        color: "#6e7681"
                                        horizontalAlignment: Text.AlignRight
                                        verticalAlignment: Text.AlignVCenter
                                        Accessible.ignored: true
                                    }
                                }
                            }
                            FontMetrics { id: lineMetrics; font: editor.font }
                        }
                    }
                }
            }
        }
    }
}
