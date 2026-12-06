import sys
from importlib.resources import as_file, files

from PySide6.QtCore import QSettings, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .workbench import WorkbenchModel


def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("QMLDockingEngine")
    app.setApplicationName("QMLDockingEngine")
    engine = QQmlApplicationEngine()
    workbench = WorkbenchModel()
    settings = QSettings()
    saved_layout = settings.value("workbench/layout", "", type=str)
    if saved_layout:
        workbench.restoreLayout(saved_layout)

    def save_layout() -> None:
        settings.setValue("workbench/layout", workbench.serializeLayout())
        settings.sync()

    app.aboutToQuit.connect(save_layout)
    engine.rootContext().setContextProperty("workbench", workbench)

    # Keep the extracted resource alive for as long as Qt may need the file.
    with as_file(files("qml_docking_engine").joinpath("Main.qml")) as qml_file:
        engine.load(QUrl.fromLocalFile(str(qml_file)))

        if not engine.rootObjects():
            return 1

        return app.exec()
