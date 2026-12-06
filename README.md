# QMLDockingEngine

QMLDockingEngine is an AI-developed, single-window docking workbench built with
Python, PySide6, and Qt Quick/QML. Its purpose is to provide reusable docking
and workbench-layout behavior without implementing a code editor, extension
host, or the rest of the VS Code product.

The engine keeps layout state in a UI-independent Python model. The QML layer
currently provides:

- Primary and secondary sidebars, editor groups, a movable/aligned/maximizable
  panel, an activity bar, and a separate status bar.
- A workspace-backed Explorer tree with expandable folders, refresh, and
  file-to-editor tabs; file contents remain a placeholder in this docking engine.
- Workspace text search with file/line results; selecting a result opens its file
  and emits an editor-navigation request for hosts that provide a real editor.
- Read-only Git working-tree status in Source Control, with changed-file
  navigation and refresh; staging and commit actions are not included.
- Opened workspace UTF-8 files render in a bounded read-only editor surface;
  Search results select their matching line. Editing is not implemented.
- The panel's read-only Output view records file-open and Search-navigation
  events, with bounded retention and a clear action.
- Nested horizontal and vertical splits, resizable panes, per-item minimum
  sizes, and four-way edge docking in each dock region.
- Tab selection, close, pin/preview behavior, pointer and keyboard reordering,
  cross-region moves, and minimum-size validation for drops.
- Keyboard region focus and docking commands, including the Ctrl+Alt+Shift+G
  destination-group picker (use the arrow keys and Enter), Escape-to-cancel, and
  visible feedback when a drop is rejected.
- Tab/Shift+Tab traverse tab controls and group content; Ctrl+W closes the
  focused tab, and Alt+Arrow reorders it while preserving focus.
- Centered Editor mode constrains editor-group content width without changing
  dock ownership or saved split dimensions.
- Versioned layout persistence through `QSettings`, including migration of
  older saved workbench layouts.

This project’s Python/QML implementation was generated with AI coding tools.
It is a separate implementation: **VS Code source code is not vendored or
copied into this repository**. VS Code is the behavioral and architectural
reference used to define docking parity. The relevant upstream MIT-licensed
source areas are linked below and mapped to features in
[`DOCKING_PARITY.md`](DOCKING_PARITY.md).

## VS Code source references

The repository reference is [microsoft/vscode](https://github.com/microsoft/vscode).
Its first-party source is licensed under the
[MIT License](https://github.com/microsoft/vscode/blob/main/LICENSE.txt); the
repository also carries [third-party notices](https://github.com/microsoft/vscode/blob/main/ThirdPartyNotices.txt).
This project references first-party layout/workbench files, including:

- [`grid.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/grid/grid.ts)
  and [`gridview.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/grid/gridview.ts)
  — nested grid operations and view layout.
- [`splitview.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/splitview/splitview.ts)
  — split sizing, minimum dimensions, and sash behavior.
- [`editorPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/editor/editorPart.ts)
  — editor-area and editor-group composition.
- [`panelPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/panel/panelPart.ts)
  and [`sidebarPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/sidebar/sidebarPart.ts)
  — panel and sidebar regions.

These links are references to upstream code, not a claim that the linked files
are included here. The MIT license in [`LICENSE`](LICENSE) applies to this
repository’s own code and documentation; it does not relicense upstream VS Code
material.

## Install and run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
qml-docking-engine
```

You can also run from the source checkout with `python -m qml_docking_engine`.
The legacy `python main.py` entry point is kept for convenience.

To keep layouts separate between workspaces, pass a workspace path:

```bash
qml-docking-engine --workspace path/to/workspace
```

The same value can be supplied through `QMLDOCKINGENGINE_WORKSPACE`. When no
workspace is specified, the app continues using the existing user-wide layout.

## Core model

`DockLayout` is independent of QML presentation objects:

```python
from qml_docking_engine import DockItem, DockLayout

layout = DockLayout()
layout.add_item(DockItem("files", "Files", min_width=180), "main")
layout.add_item(DockItem("search", "Search"), "main")
layout.split_group("main", "search", "search-group", orientation="horizontal")

saved_state = layout.to_json()
restored = DockLayout.from_json(saved_state)
```

Items can also describe their tab icon, content text, close behavior, minimum
size, allowed workbench regions, and actions. The QML adapter accepts the same
descriptor as JSON through `WorkbenchModel.addDockItemFromJson`. Toolbar and
overflow actions are rendered for the active item; connect to
`itemActionTriggered` to handle action IDs in the application:

```python
import json
from qml_docking_engine.workbench import WorkbenchModel

workbench = WorkbenchModel()
workbench.addDockItemFromJson(
    "sidebar",
    "main",
    json.dumps({
        "id": "custom-search",
        "title": "Custom Search",
        "icon": "⌕",
        "content": "Search provider content",
        "min_width": 220,
        "min_height": 140,
        "close_behavior": "hide",
        "allowed_targets": ["sidebar", "editor"],
        "actions": [
            {"id": "refresh", "title": "Refresh", "icon": "↻", "placement": "toolbar"},
            {"id": "details", "title": "Details", "placement": "overflow"},
        ],
    }),
)
```

Editor items may opt into in-item splitting with `"supports_split": true`.
`WorkbenchModel.setItemSplitMode` selects `"synchronized"` or `"independent"`
panes; subscribe to `itemPaneNavigationRequested` to route pane navigation to
the host's actual content renderer. The mode is persisted with the item.

## Tests and project notes

Run the model and headless QML interaction tests from a source checkout with:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

The tests use Qt’s offscreen platform for QML interaction coverage. Known
reduced-motion preference is detected at startup; override it with
`QMLDOCKINGENGINE_REDUCED_MOTION=1`, `--reduced-motion`, or
`--no-reduced-motion`. Follow-up parity work is tracked in
[`DOCKING_PARITY.md`](DOCKING_PARITY.md), including floating windows and manual
screen-reader validation.
