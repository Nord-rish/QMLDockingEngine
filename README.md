# QMLDockingEngine

QMLDockingEngine is an AI-developed docking library and optional workbench shell
built with Python, PySide6, and Qt Quick/QML. Its purpose is reusable layout,
docking, and panel-tab behavior—not a code editor, Explorer, Search, Source
Control, terminal, extension host, or the rest of the VS Code product. Dock
contents are supplied by the embedding host.

The engine keeps layout state in a UI-independent Python model. The QML layer
currently provides:

- `DockLayoutView.qml`, an editor-independent embeddable split/tab view backed by
  `DockLayoutAdapter`; hosts can supply their own content delegate and window
  composition.
- Independently configurable center editor, left, right, and panel regions, plus
  generic dock-item containers. Outer regions require the center editor; all
  feature flags are off by default, while the explicit demo factory opts into
  the full layout and seeds placeholder items.
- `DockingSurface.qml`, an embeddable workbench UI surface that accepts a
  `WorkbenchModel`, `DockingPresentation`, and optional host content delegate;
  `DemoWindow.qml` provides the standalone demo chrome.
- Nested horizontal and vertical splits, resizable panes, per-item minimum
  sizes, and four-way edge docking in each dock region.
- Tab selection, close, pinned tabs, pointer and keyboard reordering,
  cross-region moves, and minimum-size validation for drops.
- Keyboard region focus and docking commands, including the Ctrl+Alt+Shift+G
  destination-group picker (use the arrow keys and Enter), Escape-to-cancel, and
  visible feedback when a drop is rejected.
- Tab/Shift+Tab traverse tab controls and group content; Ctrl+W closes the
  focused tab, and Alt+Arrow reorders it while preserving focus.
- Optional Centered Editor mode constrains editor-group content width without
  changing dock ownership or saved split dimensions; it is off by default.
- Host-configurable regular/compact presentation metrics and reduced-motion
  preference, separate from persisted docking layout state.
- Versioned, JSON-serializable layout snapshots; the embedding host chooses
  whether and where to store them.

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

## Choose an integration path

There are three integration levels, from model-only to a complete workbench:

| Path | Provided by QMLDockingEngine | Host application supplies |
| --- | --- | --- |
| Workbench surface | `WorkbenchModel`, `DockingSurface.qml`, and the packaged tab/group and docking interactions. `Main.qml` is a compatibility window; `DemoWindow.qml` is the demo host. | Dock-item definitions, optional real-content delegate, handling for item actions and host-routed events, persistence/storage policy, and surrounding window chrome. |
| Embeddable `DockLayoutView` | `DockLayout`, its Qt-facing `DockLayoutAdapter`, and a reusable `DockLayoutView.qml` item with split/tab rendering, resizing, and tab docking. | The host's surrounding layout/window, mock or real dock items, a content delegate, and persistence policy. |
| `DockLayout` core only | UI-independent tree, tab/group mutations, validation, size calculations, and JSON serialization. | A custom Qt adapter/renderer and whichever input and UI policies the host needs. |

`DockingSurface.qml` is the embeddable workbench UI; the workbench constructor
starts empty and `create_demo_workbench()` supplies placeholder items for the
demo. It is distinct from the core `DockLayoutView.qml`; the two use different
model adapters and tree APIs. See [`INTEGRATION.md`](INTEGRATION.md) for the
exact boundary, defaults, and host responsibilities. The
[minimal example](examples/README.md) demonstrates the generic core view.

## Core model

`DockLayout` is independent of QML presentation objects:

```python
from qml_docking_engine import DockItem, DockLayout

layout = DockLayout()
layout.add_item(DockItem("files", "Files", min_width=180), "main")
layout.add_item(DockItem("notes", "Notes"), "main")
layout.split_group("main", "notes", "notes-group", orientation="horizontal")

saved_state = layout.to_json()
restored = DockLayout.from_json(saved_state)
```

`WorkbenchModel.serializeLayout()` returns the complete, versioned workbench
snapshot as JSON text, and `restoreLayout(snapshot)` validates and restores it.
The engine and demo do not choose a storage backend, workspace identity, or
automatic-save policy. A host may put the string in a file, database, settings
store, or any other format and supply it when restoring.

Items can also describe their tab icon, content text, close behavior, minimum
size, allowed workbench regions, and actions. The QML adapter accepts the same
descriptor as JSON through `WorkbenchModel.addDockItemFromJson`. Toolbar and
overflow actions are rendered for the active item; connect to
`itemActionTriggered` to handle action IDs in the application:

```python
import json
from qml_docking_engine import WorkbenchFeatures
from qml_docking_engine.workbench import WorkbenchModel

workbench = WorkbenchModel(features=WorkbenchFeatures(
    center_editor=True,
    left_area=True,
))
workbench.addDockItemFromJson(
    "sidebar",
    "main",
    json.dumps({
        "id": "custom-view",
        "title": "Custom View",
        "icon": "⌕",
        "content": "Host-provided view content",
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

Enable `right_area` or `panel_area` independently as needed. The center editor
must be enabled for either side area or the panel to be available. The built-in
demo uses `WorkbenchFeatures.all_enabled()` explicitly.

Editor items may opt into in-item splitting with `"supports_split": true`.
`WorkbenchModel.setItemSplitMode` selects `"synchronized"` or `"independent"`
panes; subscribe to `itemPaneNavigationRequested` to route pane navigation to
the host's actual content renderer. The mode is persisted with the item.

Presentation is configured separately from `WorkbenchModel`:

```python
from qml_docking_engine import DockingPresentation

presentation = DockingPresentation(metrics={
    "tabStripHeight": {"regular": 40, "compact": 32},
    "toolbarSpacing": {"regular": 8},
})
```

Metric overrides are per component. An omitted metric uses the library's
density-specific default; if only its regular value is supplied, that value is
also used in compact density. A compact-only value leaves the regular default
unchanged. Pass this object to QML as the `presentation` context property. The
demo selects reduced-motion preference from the platform, environment, or CLI;
other hosts can set `reduced_motion` when constructing `DockingPresentation`.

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
