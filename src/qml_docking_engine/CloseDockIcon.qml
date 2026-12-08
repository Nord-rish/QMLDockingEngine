import QtQuick
import QtQuick.Shapes

Shape {
    id: root
    property color color: "white"
    width: 16
    height: 16
    ShapePath {
        strokeColor: root.color
        strokeWidth: 1.2
        capStyle: ShapePath.RoundCap
        fillColor: "transparent"
        startX: 3; startY: 3
        PathLine { x: 13; y: 13 }
        PathMove { x: 13; y: 3 }
        PathLine { x: 3; y: 13 }
    }
}
