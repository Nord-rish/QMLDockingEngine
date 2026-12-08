# QMLDockingEngine

QMLDockingEngine is a Python/PySide6 library for embedding dockable Qt Quick
panes. Start with **`DockLayout` + `DockLayoutAdapter` + `DockLayoutView`**:
they give your application a recursive split-and-tab layout inside an ordinary
QML `Item`. Your application supplies the contents, window chrome, and storage.

For an editor-centered UI, the optional **`WorkbenchModel` + `DockingSurface`**
layer adds configurable sidebars and a panel around the editor area. It also
adds cross-region docking, workbench keyboard commands, panel placement and
maximization, hidden and pinned tabs, and floating tab groups. The editor
example supplies its own editable text content; the engine does not implement a
code editor or project tools.

## Install and try both examples

Python 3.9+ and PySide6 6.8+ are required. From the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\qml-docking-engine.exe             # Minimal dock layout
.\.venv\Scripts\qml-docking-engine.exe --workbench # Editor workbench
```

On macOS or Linux:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
qml-docking-engine
qml-docking-engine --workbench
```

The installed package also supports `python -m qml_docking_engine` with the
same flags. From an uninstalled checkout with PySide6 available, use
`python examples/minimal.py`, `python examples/editor.py`, or the compatibility
launcher `python main.py [--workbench]`.

### Try the examples

- **Minimal dock layout:** Drag a tab to reorder it, drop it into another group,
  or drop it at a pane edge to split. Press Escape to cancel a drag. Resize the
  splitters to see the item minima; rejected drops are reported in the footer.
- **Editor workbench:** Click an icon in the left rail to switch sidebar tabs,
  or drag it within its group to reorder it. Use **View** to toggle or reposition
  regions. After creating two groups, drag the blank part of a tab strip to move
  a group; drop it on another group in the same region to swap them, or outside
  the window to float it. Use **Dock Back** to return it. Edit `README.md` or
  `layout.json` in the example and switch tabs to see the host retain the draft.

## Choose an integration path

| Path | Use it for |
| --- | --- |
| **`DockLayoutView` (default)** | Host-defined split/tab panes without a fixed center, sidebar, or panel. Supports tab selection, overflow, reordering, constrained splitting and resizing, Escape-to-cancel, and host content delegates. |
| `DockingSurface` (optional) | An editor with surrounding regions, workbench-specific commands and presentation metrics, or group tear-off windows. Shares the core model but uses a different QML adapter. |
| `DockLayout` only | A Python model for a host that provides its own renderer and input policy. |

```python
from qml_docking_engine import DockItem, DockLayout, DockLayoutAdapter

layout = DockLayout()
layout.add_item(DockItem("files", "Files", min_width=180), "main")
layout.add_item(DockItem("notes", "Notes"), "main")
layout.split_group("main", "notes", "notes-group", orientation="horizontal")
adapter = DockLayoutAdapter(layout)  # keep a reference while QML uses it
```

Pass the adapter to `DockLayoutView` and set `contentDelegate` to your own
component. The delegate receives a stable item ID and descriptor. Both surfaces
can recreate a delegate when its tab changes or moves; keep durable UI state
in the host keyed by item ID. See [INTEGRATION.md](INTEGRATION.md) for complete
setup, the delegate contracts, and the optional workbench configuration.

`DockLayout.to_json()` and `WorkbenchModel.serializeLayout()` produce versioned
snapshots. The host decides when and where to save them, and owns recovery if a
snapshot cannot be restored. Workbench layout snapshots include floating group
positions and sizes; native window managers may choose the actual placement.

## Development

Run the suite from the repository root:

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

```sh
PYTHONPATH=src python -m unittest discover -s tests -q
```

The QML suite uses Qt's offscreen platform. The example launchers detect the
platform's reduced-motion preference where supported; override it with
`QMLDOCKINGENGINE_REDUCED_MOTION=1`, `--reduced-motion`, or `--no-reduced-motion`.

With the package installed or `src` on `PYTHONPATH`, run the model benchmark
with `python -m benchmarks.layout_benchmark --tabs 500 --groups 48`. Add `--qml`
to measure offscreen workbench loading, tab selection, and drag previews.

## Design references

The Python/QML implementation was developed with AI coding tools. The workbench
uses [VS Code](https://github.com/microsoft/vscode) as a behavioral reference;
its source code is not vendored here. The [MIT license](LICENSE) covers this
repository. See [VS Code's license](https://github.com/microsoft/vscode/blob/main/LICENSE.txt)
for upstream terms. The editor example references VS Code's
[tab heights](https://github.com/microsoft/vscode/blob/bdf37d11728283b18f2a59ebbb2afe79d60eef57/src/vs/workbench/browser/parts/editor/editorTabsControl.ts),
[tab styling](https://github.com/microsoft/vscode/blob/bdf37d11728283b18f2a59ebbb2afe79d60eef57/src/vs/workbench/browser/parts/editor/media/multieditortabscontrol.css),
and [activity bar sizing](https://github.com/microsoft/vscode/blob/bdf37d11728283b18f2a59ebbb2afe79d60eef57/src/vs/workbench/browser/parts/activitybar/activitybarPart.ts).
