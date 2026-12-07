import argparse
import sys
from importlib.resources import as_file, files

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .workbench import WorkbenchFeatures, WorkbenchModel
from .motion import system_prefers_reduced_motion
from .presentation import DockingPresentation


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    motion_group = parser.add_mutually_exclusive_group()
    motion_group.add_argument("--reduced-motion", dest="reduced_motion", action="store_true")
    motion_group.add_argument("--no-reduced-motion", dest="reduced_motion", action="store_false")
    parser.set_defaults(reduced_motion=None)
    args, qt_args = parser.parse_known_args(sys.argv[1:])
    app = QGuiApplication([sys.argv[0]] + qt_args)
    engine = QQmlApplicationEngine()
    workbench = WorkbenchModel(features=WorkbenchFeatures.all_enabled())
    reduced_motion = (
        system_prefers_reduced_motion()
        if args.reduced_motion is None else args.reduced_motion
    )
    presentation = DockingPresentation(reduced_motion=reduced_motion)

    engine.rootContext().setContextProperty("workbench", workbench)
    engine.rootContext().setContextProperty("presentation", presentation)

    # Keep the extracted resource alive for as long as Qt may need the file.
    with as_file(files("qml_docking_engine").joinpath("Main.qml")) as qml_file:
        engine.load(QUrl.fromLocalFile(str(qml_file)))

        if not engine.rootObjects():
            return 1

        return app.exec()
