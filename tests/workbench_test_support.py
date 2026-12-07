"""Factories for tests that exercise the full demo workbench profile."""

from qml_docking_engine import create_demo_workbench
from qml_docking_engine.workbench import WorkbenchFeatures, WorkbenchModel


def full_workbench() -> WorkbenchModel:
    return create_demo_workbench(WorkbenchFeatures.all_enabled())


def select_region_item(workbench: WorkbenchModel, region: str, item_id: str) -> bool:
    try:
        group = workbench._layouts[region]._find_item_group(item_id)
    except (KeyError, ValueError):
        return False
    return workbench.selectRegionGroupItem(region, group.id, item_id)


def close_region_item(workbench: WorkbenchModel, region: str, item_id: str) -> bool:
    try:
        group = workbench._layouts[region]._find_item_group(item_id)
    except (KeyError, ValueError):
        return False
    return workbench.closeRegionGroupItem(region, group.id, item_id)


def move_region_item(workbench: WorkbenchModel, region: str, item_id: str, index: int) -> bool:
    group_id = workbench._group_ids.get(region)
    return (
        workbench.moveRegionGroupItem(region, group_id, item_id, index)
        if group_id is not None else False
    )


def drop_region_item(
    workbench: WorkbenchModel, region: str, item_id: str, target_id: str, after: bool
) -> bool:
    group_id = workbench._group_ids.get(region)
    return (
        workbench.dropRegionGroupItem(region, group_id, item_id, target_id, after)
        if group_id is not None else False
    )
