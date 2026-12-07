import QtQuick

Item {
    id: root

    signal interactionStarted()

    required property Item viewport
    required property bool overflowRequired
    required property string thumbObjectName
    property string accessibleLabel: "Horizontal tab strip scrollbar"
    property color thumbColor: "#858585"
    property real barHeight: 6

    x: viewport.x
    y: 0
    width: viewport.width
    height: barHeight
    z: 20
    visible: true
    enabled: overflowRequired
    opacity: overflowRequired ? 1 : 0
    Accessible.ignored: !overflowRequired
    Accessible.name: accessibleLabel

    property real size: viewport.contentWidth > 0
                        ? Math.min(1, viewport.width / viewport.contentWidth) : 1
    property real position: {
        const scrollRange = viewport.contentWidth - viewport.width
        return scrollRange > 0 ? viewport.contentX / scrollRange : 0
    }
    property real thumbWidth: Math.min(width, Math.max(24, width * size))

    Rectangle {
        id: thumb
        objectName: root.thumbObjectName
        visible: root.overflowRequired
        x: root.position * Math.max(0, root.width - width)
        anchors.verticalCenter: parent.verticalCenter
        width: root.thumbWidth
        height: 4
        radius: 2
        color: root.thumbColor
        opacity: scrollArea.pressed || scrollArea.containsMouse ? 0.85 : 0.5
    }

    MouseArea {
        id: scrollArea
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.SizeHorCursor
        property real startContentX: 0
        property real startMouseX: 0

        onPressed: function(mouse) {
            mouse.accepted = true
            root.interactionStarted()
            startContentX = root.viewport.contentX
            startMouseX = mouse.x
            if (mouse.x < thumb.x || mouse.x > thumb.x + thumb.width) {
                const trackTravel = root.width - thumb.width
                const contentTravel = root.viewport.contentWidth - root.viewport.width
                if (trackTravel > 0) {
                    startContentX = root.viewport.clampContentX(
                        (mouse.x - thumb.width / 2) * contentTravel / trackTravel
                    )
                    root.viewport.contentX = startContentX
                }
            }
        }

        onPositionChanged: function(mouse) {
            if (!pressed)
                return
            const trackTravel = root.width - thumb.width
            const contentTravel = root.viewport.contentWidth - root.viewport.width
            if (trackTravel > 0)
                root.viewport.contentX = root.viewport.clampContentX(
                    startContentX + (mouse.x - startMouseX) * contentTravel / trackTravel
                )
        }
    }
}
