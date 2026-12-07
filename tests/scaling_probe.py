"""One-process QML smoke probe for a requested Qt scale factor."""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, QCoreApplication, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from qml_docking_engine.presentation import DockingPresentation

try:
    from .workbench_test_support import full_workbench
except ImportError:
    from workbench_test_support import full_workbench


def find_item(root, object_name):
    def walk(item):
        for child in item.childItems():
            if child.objectName() == object_name:
                return child
            found = walk(child)
            if found is not None:
                return found
        return None

    return walk(root)


def main():
    app = QGuiApplication(sys.argv[:1])
    workbench = full_workbench()
    presentation = DockingPresentation()
    split_id = workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
    main_qml = Path(__file__).resolve().parents[1] / "src" / "qml_docking_engine" / "Main.qml"
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(main_qml.parent.parent))
    engine.rootContext().setContextProperty("workbench", workbench)
    engine.rootContext().setContextProperty("presentation", presentation)
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    roots = engine.rootObjects()
    if not roots:
        raise RuntimeError("Main.qml failed to load")
    window = roots[0]
    window.show()
    QTest.qWait(80)

    content_root = window.contentItem()
    tab = find_item(content_root, "dock-tab-editor-readme")
    add_button = find_item(content_root, "add-tab-editor-main")
    editor_region = find_item(content_root, "region-editor")
    if not tab or not add_button or not editor_region:
        raise RuntimeError("scaled QML controls or editor pane are missing")
    if tab.width() <= 0 or tab.height() <= 0 or add_button.width() <= 0 or editor_region.width() <= 0:
        raise RuntimeError("scaled QML geometry collapsed")

    split = find_item(window.contentItem(), "split-editor-" + split_id)
    if split is None:
        raise RuntimeError("scaled nested SplitView is missing")

    def descendants(item):
        for child in item.childItems():
            yield child
            yield from descendants(child)

    sash = next(
        (
            item for item in descendants(split)
            if "Rectangle" in item.metaObject().className()
            and 0 < item.width() <= 8
            and item.height() > 100
        ),
        None,
    )
    if sash is None:
        raise RuntimeError("scaled editor splitter handle is missing")
    sash_width = sash.width()
    before_sizes = list(workbench._layouts["editor"]._find_split(split_id).sizes)
    start = sash.mapToScene(QPointF(sash.width() / 2, sash.height() / 2))
    end = start + QPointF(30, 0)
    QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start.toPoint())
    QCoreApplication.sendEvent(
        window,
        QMouseEvent(QEvent.MouseMove, end, end, end, Qt.NoButton, Qt.LeftButton, Qt.NoModifier),
    )
    QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, end.toPoint())
    QTest.qWait(40)
    after_sizes = workbench._layouts["editor"]._find_split(split_id).sizes
    if before_sizes == after_sizes:
        raise RuntimeError("scaled editor splitter did not resize")

    tab = find_item(window.contentItem(), "dock-tab-editor-readme")
    add_button = find_item(window.contentItem(), "add-tab-editor-main")
    editor_region = find_item(window.contentItem(), "region-editor")

    print(json.dumps({
        "devicePixelRatio": window.devicePixelRatio(),
        "windowWidth": window.width(),
        "tabWidth": tab.width(),
        "tabHeight": tab.height(),
        "addButtonWidth": add_button.width(),
        "editorWidth": editor_region.width(),
        "splitterWidth": sash_width,
    }))
    window.close()
    engine.deleteLater()
    QCoreApplication.sendPostedEvents(None)
    app.quit()


if __name__ == "__main__":
    main()
