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


def create_editor_example() -> WorkbenchModel:
    """Populate the editor example with host-owned sample views and documents."""
    workbench = WorkbenchModel(features=WorkbenchFeatures.all_enabled())
    panes = {
        "sidebar": [
            ("explorer", "Explorer", "▤", "project-tree", ""),
            ("outline", "Outline", "≡", "outline", "DOCKING DEMO\n  Nested groups\n  Dock targets\n  Floating windows"),
        ],
        "editor": [
            (
                "readme", "README.md", "ⓘ", "document",
                "# QMLDockingEngine\n\n"
                "A Qt Quick docking example.\n\n"
                "## Try the layout\n\n"
                "- Drag a tab to another group or an editor edge.\n"
                "- Use the tab menu to pin a tab, lock a group, or maximize it.\n"
                "- Drag empty space in a tab strip to move its group.\n\n"
                "This draft belongs to the example host.",
            ),
            (
                "layout", "layout.json", "{}", "document",
                json.dumps({
                    "layout": "editor-workbench",
                    "regions": ["sidebar", "editor", "panel"],
                    "floatingGroups": True,
                }, indent=2),
            ),
        ],
        "panel": [
            ("problems", "Problems", "", "panel", "No issues in this sample layout."),
            ("output", "Output", "", "output", "[docking] Workbench ready.\n[docking] Drag a tab here to dock it in the panel."),
            ("terminal", "Terminal", "", "panel", "○  PS Docking Example>\n\nStatic sample content for this dock tab."),
        ],
        "secondary": [
            ("details", "Details", "", "outline", "SECONDARY SIDEBAR\n  Drop a tab here to move it."),
        ],
    }
    for region, items in panes.items():
        for item_id, title, icon, kind, content in items:
            descriptor = {
                "id": item_id, "title": title, "icon": icon, "content": content,
                "metadata": {"demoKind": kind}, "min_width": 160, "min_height": 72,
                "supports_split": region == "editor",
            }
            if not workbench.addDockItemFromJson(region, "main", json.dumps(descriptor)):
                raise ValueError("could not add editor example item {!r}".format(item_id))
        workbench.selectRegionGroupItem(region, "main", items[0][0])
    workbench.setRegionSize("sidebar", 245)
    workbench.setPanelExtent("height", 190)
    workbench.setPanelAlignment("justify")
    workbench.selectRegionGroupItem("panel", "main", "terminal")
    workbench.setResetLayoutSnapshot(workbench.serializeLayout())
    return workbench
