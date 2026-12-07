"""Explicit demo-workbench setup; library models remain empty by default."""

import json
from typing import Optional

from .workbench import WorkbenchFeatures, WorkbenchModel


_DEMO_ITEMS = {
    "sidebar": [
        {
            "id": "explorer",
            "title": "Sidebar Tab 1",
            "icon": "▣",
            "metadata": {"demoKind": "project-tree"},
            "content": "PROJECT\n\n▾  qml-docking-engine\n    ▣  src\n    ▣  examples\n    ▤  README.md",
            "min_width": 180,
        },
        {
            "id": "search",
            "title": "Sidebar Tab 2",
            "icon": "⌕",
            "metadata": {"demoKind": "search"},
            "content": "SEARCH\n\nFind in workspace",
            "min_width": 180,
        },
        {
            "id": "source-control",
            "title": "Sidebar Tab 3",
            "icon": "⑂",
            "metadata": {"demoKind": "source-control"},
            "content": "SOURCE CONTROL\n\nWorking tree clean",
            "min_width": 180,
        },
    ],
    "editor": [
        {
            "id": "welcome",
            "title": "Editor Tab 1",
            "icon": "⌂",
            "metadata": {"demoKind": "welcome"},
            "content": "Welcome to QMLDockingEngine.\n\nThe workbench provides docking behavior; the host supplies real content.",
            "min_width": 320,
            "min_height": 220,
        },
        {
            "id": "readme",
            "title": "Editor Tab 2",
            "icon": "▤",
            "metadata": {"demoKind": "document"},
            "content": "README preview\n\nThis is placeholder content created by the demo factory.",
            "min_width": 280,
            "min_height": 180,
        },
    ],
    "panel": [
        {
            "id": "terminal",
            "title": "Panel Tab 1",
            "icon": ">_",
            "metadata": {"demoKind": "terminal"},
            "content": "Terminal placeholder\n\n$ ready",
            "min_width": 180,
            "min_height": 100,
        },
        {
            "id": "output",
            "title": "Panel Tab 2",
            "icon": "▤",
            "metadata": {"demoKind": "output"},
            "content": "Output placeholder\n\nNo tasks are running.",
            "min_width": 180,
            "min_height": 100,
        },
        {
            "id": "problems",
            "title": "Panel Tab 3",
            "icon": "!",
            "metadata": {"demoKind": "problems"},
            "content": "No problems detected.",
            "min_width": 180,
            "min_height": 100,
        },
    ],
}


def create_demo_workbench(
    features: Optional[WorkbenchFeatures] = None,
) -> WorkbenchModel:
    """Return a workbench with explicit mock tabs for the demo and examples.

    ``WorkbenchModel`` itself starts with empty region layouts. This factory is
    where the standalone demo opts into placeholder item content and chooses a
    matching reset baseline.
    """
    selected_features = features if features is not None else WorkbenchFeatures.all_enabled()
    workbench = WorkbenchModel(features=selected_features)
    for region, items in _DEMO_ITEMS.items():
        if not workbench.regionEnabled(region):
            continue
        for item in items:
            if not workbench.addDockItemFromJson(
                region, "main", json.dumps(item, allow_nan=False)
            ):
                raise ValueError("could not add demo item {!r} to {}".format(item["id"], region))
        if items:
            workbench.selectRegionGroupItem(region, "main", items[0]["id"])

    snapshot = workbench.serializeLayout()
    if not workbench.setResetLayoutSnapshot(snapshot):
        raise ValueError("could not configure the demo reset snapshot")
    return workbench
