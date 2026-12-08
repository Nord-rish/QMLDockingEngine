"""Repeatable model/restore timing baseline for large workbench layouts."""

import argparse
import json
import os
import platform
import time
from pathlib import Path

import qml_docking_engine
from qml_docking_engine.model import DockItem, DockLayout
from qml_docking_engine.workbench import WorkbenchFeatures, WorkbenchModel


def _measure(action):
    started = time.perf_counter()
    result = action()
    return (time.perf_counter() - started) * 1000.0, result


def _build_tabs(count):
    layout = DockLayout()
    for index in range(count):
        item_id = "tab-{}".format(index)
        layout.add_item(DockItem(item_id, "Tab {}".format(index), min_width=80, min_height=40), "main")
    return layout


def _build_nested_groups(count):
    layout = DockLayout()
    for index in range(count + 1):
        item_id = "group-item-{}".format(index)
        layout.add_item(DockItem(item_id, "Group Item {}".format(index), 80, 40), "main")
    for index in range(count):
        layout.split_group(
            "main",
            "group-item-{}".format(index),
            "group-{}".format(index),
            "horizontal" if index % 2 == 0 else "vertical",
            before=index % 2 == 1,
        )
    return layout


def run_benchmark(tab_count=500, nested_group_count=48):
    tab_build_ms, tabs = _measure(lambda: _build_tabs(tab_count))
    tab_json_ms, tab_state = _measure(tabs.to_json)
    tab_restore_ms, restored_tabs = _measure(lambda: DockLayout.from_json(tab_state))
    tab_minimum_ms, tab_minimum = _measure(tabs.minimum_size)

    workbench = WorkbenchModel(features=WorkbenchFeatures.all_enabled())
    workbench._layouts["editor"] = tabs
    workbench._tab_models["editor"].set_layout(tabs)
    workbench._workbench_layout.regions["editor"] = tabs
    workbench_json_ms, workbench_state = _measure(workbench.serializeLayout)
    workbench_restore_ms, restored_workbench = _measure(
        lambda: _restore_workbench(workbench_state)
    )

    nested_build_ms, nested = _measure(lambda: _build_nested_groups(nested_group_count))
    nested_minimum_ms, nested_minimum = _measure(nested.minimum_size)
    nested_json_ms, nested_state = _measure(nested.to_json)
    nested_restore_ms, restored_nested = _measure(lambda: DockLayout.from_json(nested_state))

    if len(restored_tabs.items) != tab_count:
        raise AssertionError("tab layout restore lost items")
    if len(restored_nested.items) != nested_group_count + 1:
        raise AssertionError("nested layout restore lost items")
    if restored_workbench.tabRows("editor")[-1]["itemId"] != "tab-{}".format(tab_count - 1):
        raise AssertionError("workbench restore lost tab ordering")

    return {
        "python": platform.python_version(),
        "tab_count": tab_count,
        "nested_group_count": nested_group_count,
        "tab_layout": {
            "build_ms": round(tab_build_ms, 3),
            "serialize_ms": round(tab_json_ms, 3),
            "restore_ms": round(tab_restore_ms, 3),
            "minimum_size_ms": round(tab_minimum_ms, 3),
            "minimum_size": list(tab_minimum),
        },
        "workbench": {
            "serialize_ms": round(workbench_json_ms, 3),
            "restore_ms": round(workbench_restore_ms, 3),
        },
        "nested_layout": {
            "build_ms": round(nested_build_ms, 3),
            "serialize_ms": round(nested_json_ms, 3),
            "restore_ms": round(nested_restore_ms, 3),
            "minimum_size_ms": round(nested_minimum_ms, 3),
            "minimum_size": list(nested_minimum),
        },
    }


def _restore_workbench(serialized):
    workbench = WorkbenchModel(features=WorkbenchFeatures.all_enabled())
    if not workbench.restoreLayout(serialized):
        raise AssertionError("workbench layout restore failed")
    return workbench


def run_qml_benchmark(tab_count, nested_group_count):
    """Measure a mounted workbench, including a tab update and drag preview."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QObject, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickItem

    from qml_docking_engine.presentation import DockingPresentation

    app = QGuiApplication.instance() or QGuiApplication([])
    package = Path(qml_docking_engine.__file__).resolve().parent
    results = {}
    for name, layout, selection in (
        ("many_tabs", _build_tabs(tab_count), "tab-0"),
        ("nested_groups", _build_nested_groups(nested_group_count), "group-item-{}".format(nested_group_count)),
    ):
        if name == "nested_groups":
            layout.add_item(DockItem("preview-tab", "Preview tab", 80, 40), "main")
        model = WorkbenchModel(features=WorkbenchFeatures(center_editor=True))
        snapshot = json.loads(model.serializeLayout())
        snapshot["regions"]["editor"] = layout.to_dict()
        if not model.restoreLayout(json.dumps(snapshot)):
            raise AssertionError("benchmark fixture did not restore")

        presentation = DockingPresentation(reduced_motion=True)
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(package.parent))
        engine.rootContext().setContextProperty("workbench", model)
        engine.rootContext().setContextProperty("presentation", presentation)

        def mount():
            engine.load(QUrl.fromLocalFile(str(package / "Main.qml")))
            app.processEvents()
            if not engine.rootObjects():
                raise AssertionError("workbench failed to mount")
            return engine.rootObjects()[0]

        def select():
            if not model.selectRegionGroupItem("editor", "main", selection):
                raise AssertionError("benchmark selection failed")
            app.processEvents()

        mount_ms, window = _measure(mount)
        selection_ms, _ = _measure(select)
        drag_state = window.findChild(QObject, "dock-drag-state")

        def measure_preview():
            drag_state.beginDrag("editor", selection, "main", "Preview", "", ["editor"], 20, 100)
            app.processEvents()
            for offset in range(8):
                drag_state.setProperty("sceneX", 25 + offset * 40)
                app.processEvents()
            drag_state.cancelDrag()

        preview_ms, _ = _measure(measure_preview)
        results[name] = {
            "mount_ms": round(mount_ms, 3),
            "selection_ms": round(selection_ms, 3),
            "preview_ms": round(preview_ms, 3),
            "render_payload_bytes": len(model.editorTreeJson.encode()),
        }
        window.close()
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tabs", type=int, default=500)
    parser.add_argument("--groups", type=int, default=48)
    parser.add_argument("--qml", action="store_true", help="also measure the mounted QML surfaces")
    args = parser.parse_args()
    if args.tabs < 2 or args.groups < 1:
        parser.error("--tabs must be >= 2 and --groups must be >= 1")
    results = run_benchmark(args.tabs, args.groups)
    if args.qml:
        results["qml_workbench"] = run_qml_benchmark(args.tabs, args.groups)
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
