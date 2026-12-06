import argparse
import os
import sys
from importlib.resources import as_file, files

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .workbench import WorkbenchModel
from .persistence import restore_layout, save_layout as save_workbench_layout
from .presets import LayoutPresetStore
from .motion import system_prefers_reduced_motion
from .workspace_explorer import WorkspaceExplorerModel
from .workspace_search import WorkspaceSearchModel
from .workspace_git import WorkspaceGitStatusModel
from .workspace_files import WorkspaceFileContentProvider
from .workspace_output import WorkbenchOutputModel, connect_output_sources


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument(
        "--workspace",
        default=os.environ.get("QMLDOCKINGENGINE_WORKSPACE"),
        help="workspace path used to isolate the saved docking layout",
    )
    motion_group = parser.add_mutually_exclusive_group()
    motion_group.add_argument("--reduced-motion", dest="reduced_motion", action="store_true")
    motion_group.add_argument("--no-reduced-motion", dest="reduced_motion", action="store_false")
    parser.set_defaults(reduced_motion=None)
    args, qt_args = parser.parse_known_args(sys.argv[1:])
    app = QGuiApplication([sys.argv[0]] + qt_args)
    app.setOrganizationName("QMLDockingEngine")
    app.setApplicationName("QMLDockingEngine")
    engine = QQmlApplicationEngine()
    workbench = WorkbenchModel()
    workspace_explorer = WorkspaceExplorerModel(args.workspace)
    workspace_search = WorkspaceSearchModel(args.workspace)
    workspace_git = WorkspaceGitStatusModel(args.workspace)
    workspace_files = WorkspaceFileContentProvider(args.workspace)
    workbench_output = WorkbenchOutputModel()
    connect_output_sources(workbench_output, workbench)
    settings = QSettings()
    restore_layout(settings, workbench, args.workspace)
    presets = LayoutPresetStore(settings, args.workspace)
    reduced_motion = (
        system_prefers_reduced_motion()
        if args.reduced_motion is None else args.reduced_motion
    )

    def save_layout() -> None:
        save_workbench_layout(settings, workbench.serializeLayout(), args.workspace)

    app.aboutToQuit.connect(save_layout)
    engine.rootContext().setContextProperty("workbench", workbench)
    engine.rootContext().setContextProperty("workspaceExplorer", workspace_explorer)
    engine.rootContext().setContextProperty("workspaceSearch", workspace_search)
    engine.rootContext().setContextProperty("workspaceGit", workspace_git)
    engine.rootContext().setContextProperty("workspaceFiles", workspace_files)
    engine.rootContext().setContextProperty("workbenchOutput", workbench_output)
    engine.rootContext().setContextProperty("presets", presets)
    engine.rootContext().setContextProperty("reducedMotionPreference", reduced_motion)

    # Keep the extracted resource alive for as long as Qt may need the file.
    with as_file(files("qml_docking_engine").joinpath("Main.qml")) as qml_file:
        engine.load(QUrl.fromLocalFile(str(qml_file)))

        if not engine.rootObjects():
            return 1

        return app.exec()
