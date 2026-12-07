"""Factories for tests that exercise the full demo workbench profile."""

from qml_docking_engine import create_demo_workbench
from qml_docking_engine.workbench import WorkbenchFeatures, WorkbenchModel


def full_workbench() -> WorkbenchModel:
    return create_demo_workbench(WorkbenchFeatures.all_enabled())
