"""Build the placeholder layout for the generic docking example."""

from .model import DockItem, DockLayout


def build_layout() -> DockLayout:
    """Create mock views and a default split tree using the core model."""
    layout = DockLayout()
    for item in (
        DockItem(
            "files",
            "Files",
            icon="▤",
            content="PROJECT FILES\n\n▾  qml-docking-engine\n    ▣  examples\n    ▣  src\n    ▤  README.md\n    ▤  pyproject.toml",
            min_width=210,
            min_height=180,
        ),
        DockItem(
            "bookmarks",
            "Bookmarks",
            icon="☆",
            content="SAVED PLACES\n\n☆  Getting started\n☆  Layout notes\n☆  Release checklist",
            min_width=210,
            min_height=180,
        ),
        DockItem(
            "details",
            "Details",
            icon="◈",
            content="SELECTION\n\nREADME.md\nMarkdown document\n\nModified  2 minutes ago\nSize      4.2 KB\nLocation  /project/README.md",
            min_width=250,
            min_height=180,
        ),
        DockItem(
            "activity",
            "Activity",
            icon="◷",
            content="RECENT ACTIVITY\n\n10:42  Updated project notes\n10:18  Added a new view\n09:56  Workspace opened",
            min_width=250,
            min_height=130,
        ),
        DockItem(
            "output",
            "Output",
            icon="▰",
            content="OUTPUT\n\nExample workspace ready.\nNo tasks are running.",
            min_width=250,
            min_height=130,
        ),
    ):
        layout.add_item(item, "main")

    outer_split = layout.split_group(
        "main", "details", "details-group", orientation="horizontal"
    )
    layout.move_item("activity", "details-group")
    inner_split = layout.split_group(
        "details-group", "activity", "activity-group", orientation="vertical"
    )
    layout.move_item("output", "activity-group")
    layout.resize_split(outer_split, [0.28, 0.72])
    layout.resize_split(inner_split, [0.58, 0.42])
    layout.select_item("main", "files")
    layout.select_item("details-group", "details")
    layout.select_item("activity-group", "activity")
    return layout
