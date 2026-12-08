import argparse
import sys
from importlib.resources import as_file, files
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from .motion import system_prefers_reduced_motion
from .dock_adapter import DockLayoutAdapter
from .minimal import build_layout
from .presentation import DockingPresentation
from .demo import create_editor_example


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--workbench", action="store_true", help="open the optional editor workbench example")
    motion_group = parser.add_mutually_exclusive_group()
    motion_group.add_argument("--reduced-motion", dest="reduced_motion", action="store_true")
    motion_group.add_argument("--no-reduced-motion", dest="reduced_motion", action="store_false")
    parser.set_defaults(reduced_motion=None)
    args, qt_args = parser.parse_known_args(sys.argv[1:])
    if args.workbench:
        # The example uses a consistent dark palette, including its menus.
        QQuickStyle.setStyle("Basic")
    app = QGuiApplication([sys.argv[0]] + qt_args)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(Path(__file__).resolve().parent.parent))
    reduced_motion = (
        system_prefers_reduced_motion()
        if args.reduced_motion is None else args.reduced_motion
    )
    metrics = None
    if args.workbench:
        metrics = {
            "sidebarHeadingTopPadding": {"regular": 10, "compact": 6},
            "sidebarHeadingBottomPadding": {"regular": 8, "compact": 5},
            # VS Code EditorTabsControl.EDITOR_TAB_HEIGHT and fit-tab CSS.
            "tabStripHeight": {"regular": 35, "compact": 22},
            "tabButtonHeight": {"regular": 22},
            "tabButtonHorizontalPadding": {"regular": 10},
            "tabButtonFontSize": {"regular": 13},
            "tabActionButtonWidth": {"regular": 28},
            "tabActionButtonHeight": {"regular": 20},
            "horizontalTabSpacing": {"regular": 0},
            "verticalTabSpacing": {"regular": 0},
            "workbenchSplitterThickness": {"regular": 4},
            "panelSplitterThickness": {"regular": 4},
            "nestedSplitterThickness": {"regular": 4},
        }
    presentation = DockingPresentation(reduced_motion=reduced_motion, metrics=metrics)
    engine.rootContext().setContextProperty("presentation", presentation)

    if args.workbench:
        model = create_editor_example()
        engine.rootContext().setContextProperty("workbench", model)
        example = "DemoWindow.qml"
    else:
        model = DockLayoutAdapter(build_layout())
        engine.rootContext().setContextProperty("dockAdapter", model)
        example = "MinimalWindow.qml"

    # Keep the extracted resource alive for as long as Qt may need the file.
    with as_file(files("qml_docking_engine").joinpath(example)) as qml_file:
        engine.load(QUrl.fromLocalFile(str(qml_file)))

        if not engine.rootObjects():
            return 1

        return app.exec()
