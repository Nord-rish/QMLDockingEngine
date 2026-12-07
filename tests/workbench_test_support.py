"""Factories for tests that exercise the full demo workbench profile."""

from qml_docking_engine.workbench import WorkbenchFeatures, WorkbenchModel


def full_workbench() -> WorkbenchModel:
    return WorkbenchModel(features=WorkbenchFeatures.all_enabled())
