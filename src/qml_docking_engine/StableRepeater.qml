import QtQuick

// Creates and destroys delegates only when the model count changes.
//
// Repeater with a JS array (and even with a numeric model) rebuilds every
// delegate when the model changes, which destroys host content during a
// dock split or tab move. This keeps existing delegates alive and lets their
// bindings follow the node/item at their index.
QtObject {
    id: repeater

    property Component delegate: null
    property Item target: null
    property int modelCount: 0
    property var objects: []
    property int count: 0

    function destroyObjects() {
        for (let index = objects.length - 1; index >= 0; --index) {
            const object = objects[index]
            if (object) {
                object.parent = null
                object.destroy()
            }
        }
        objects = []
        count = 0
    }

    function sync() {
        if (!delegate || !target)
            return
        const wanted = Math.max(0, modelCount)
        while (objects.length > wanted) {
            const object = objects.pop()
            if (object) {
                object.parent = null
                object.destroy()
            }
        }
        while (objects.length < wanted) {
            const object = delegate.createObject(
                target, {"index": objects.length}
            )
            if (!object)
                break
            objects.push(object)
        }
        count = objects.length
    }

    function objectAt(index) {
        return index >= 0 && index < objects.length ? objects[index] : null
    }

    onDelegateChanged: {
        destroyObjects()
        sync()
    }
    onTargetChanged: {
        destroyObjects()
        sync()
    }
    onModelCountChanged: sync()
    Component.onCompleted: sync()
}
