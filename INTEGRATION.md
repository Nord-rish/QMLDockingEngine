# Integrating QMLDockingEngine

Use `DockLayoutView` for general-purpose panes. Choose `DockingSurface` only
when you want an editor area with workbench regions and commands. The two
surfaces have distinct adapters; either can live inside your own Qt Quick
window or layout.

## Default: embed `DockLayoutView`

`DockLayout` starts with an empty group called `main`. It owns item descriptors,
the split tree, tab order, selection, sizes, and snapshots. `DockLayoutAdapter`
publishes state and commands to QML. `DockLayoutView` renders tabs, splitters,
and drop targets; it has no fixed editor, sidebars, or panel.

Set up the import path and adapter on your existing QML engine:

```python
from pathlib import Path

import qml_docking_engine
from qml_docking_engine import DockItem, DockLayout, DockLayoutAdapter

layout = DockLayout()
layout.add_item(DockItem("notes", "Notes", min_width=200), "main")

# Keep a Python reference or give the adapter a long-lived QObject parent.
dock_adapter = DockLayoutAdapter(layout, parent=engine)
package_dir = Path(qml_docking_engine.__file__).resolve().parent
engine.addImportPath(str(package_dir.parent))
engine.rootContext().setContextProperty("hostDockAdapter", dock_adapter)
```

```qml
import QtQuick
import QtQuick.Controls
import qml_docking_engine 1.0

DockLayoutView {
    anchors.fill: parent
    adapter: hostDockAdapter
    contentDelegate: Component {
        Label {
            property string dockItemId: ""
            property string dockGroupId: ""
            property var dockItem: null
            text: dockItem ? dockItem.title : "Empty group"
        }
    }
    onDropRejected: function(message) { console.log(message) }
}
```

The generic view exposes colors, drag preview width bounds, an edge threshold,
and `reducedMotion`. Its implicit size includes content minima, tab headers,
and splitter handles. Escape cancels an active drag; Tab and arrow keys let
users navigate the tab strip. Ctrl+W on a focused tab uses the adapter's close
policy. `DockLayoutAdapter(can_close=...)` can veto close by item ID. The generic
adapter closes items with `close_behavior="close"`; workbench hide/restore
and region policies belong to the optional layer.

Seed the core model before constructing the adapter. Once mounted, use adapter
operations, such as `addItem()` from Python, to publish changes to the view.
If you need your own renderer or input policy, use `DockLayout` directly; it
provides validated tree operations and creates no Qt objects.

## Optional: embed the editor workbench

`WorkbenchModel` composes named region layouts and their visibility, workbench
tab lifecycle, cross-region docking, floating groups, and snapshots.
`DockingSurface` renders this arrangement and its focused keyboard commands.

```python
import json

from qml_docking_engine import DockingPresentation, WorkbenchFeatures, WorkbenchModel

workbench = WorkbenchModel(
    parent=engine,
    features=WorkbenchFeatures(center_editor=True, left_area=True),
)
presentation = DockingPresentation(parent=engine, metrics={"tabStripHeight": {"regular": 40, "compact": 32}})
workbench.addDockItemFromJson("editor", "main", json.dumps({
    "id": "notes", "title": "Notes", "min_width": 220,
    "allowed_targets": ["editor", "sidebar"],
}))
engine.rootContext().setContextProperty("hostWorkbench", workbench)
engine.rootContext().setContextProperty("hostPresentation", presentation)
```

Use the same QML import path as the generic example:

```qml
import qml_docking_engine 1.0

DockingSurface {
    anchors.fill: parent
    workbench: hostWorkbench
    presentation: hostPresentation
    shortcutOverrides: ({"Ctrl+Alt+R": ""})
}
```

All region feature flags default to off. The side and panel regions require
the center editor. The [editor example](README.md#try-the-examples) opts in to
every region and supplies sample items. `resetLayout()` restores an empty
layout unless the host calls `setResetLayoutSnapshot()`.

Use `shortcutsEnabled: false` to disable built-in workbench shortcuts, or
map a default key sequence to a replacement or `""` in `shortcutOverrides`.
Shortcuts are window-scoped and normal commands follow surface focus; Escape
handles a drag in progress. Per-tab key bindings apply when a tab is focused.
`WorkbenchModel(can_close=...)` accepts a synchronous `(region, item_id)`
callback to veto destructive close commands. Keep the callback free of layout
mutations. An application that needs an asynchronous confirmation can reject
the first request and retry after receiving approval.

The default workbench card renders item toolbar/overflow action descriptors
and emits `itemActionTriggered`. A custom delegate can render its own actions.
Host code interprets `externalDropReceived` URI lists and handles
`itemPaneNavigationRequested` for in-item splits. To opt a descriptor into the
latter, set `supports_split: true` and select `synchronized` or `independent`
through `setItemSplitMode()`.

`DockingPresentation` supplies regular/compact metrics and reduced-motion
preferences separately from layout state. A regular-only metric override also
applies in compact density. Neither surface owns the host's window chrome.
Set `controlsVisible: false` to provide your own workbench toolbar or menus;
`confirmResetLayout()` opens the supplied reset confirmation. The editor example
also supplies `tabAppearance` colors and strip heights, sidebar titles, and content
margins. In the editor example, `dragGroupsFromTabStrip` opts into dragging
from the unoccupied strip space and `sidebarTabRail` supplies a host rail with
the primary sidebar's groups and tab interaction state. These settings are
opt-in; the supplied default chrome remains available.

A tab drag starts only if the tab can reorder in its group or dock into a
visible group, including a valid split. Both surfaces recheck eligibility as
the layout, visibility, or available space changes.

## Tab close button placement

Use `closeButtonPlacement: "tab"` or `"bar"` on `DockLayoutView` and
`groupCloseButtonPlacements: ({"main": "bar"})` to override a group. The generic
view defaults to `"none"`, which hides the button and leaves Ctrl+W available.

On `DockingSurface`, use `regionCloseButtonPlacements: ({panel: "bar"})` and
`groupCloseButtonPlacements: ({panel: {"main": "tab"}})`. A group override wins
over its region setting. The workbench retains its usual placement when no
override is set. The editor example uses `"bar"` for the panel; its icon-only
sidebar rail can show a bar button in the sidebar header.

The bar button closes the selected tab in that group. It uses the same close
policy as an inline button, including workbench hide behavior and host vetoes.
Placement is presentation configuration and is not stored in snapshots.

## Content delegate lifetime

| Surface | Properties to declare on the delegate root |
| --- | --- |
| `DockLayoutView` | `dockItemId` (`string`), `dockGroupId` (`string`), `dockItem` (`var`) |
| `DockingSurface` | The same three, plus optional `dockRegion` (`string`) and `dockPaneIndex` (`int`, `-1` for an unsplit item). In a floating group, the region is the source region. |

The surface supplies these properties after creating the component. Bind to
them instead of using `required` properties or relying on their values during
the delegate's `Component.onCompleted`. A selected tab gets a delegate keyed
to its item ID; selecting another item, moving it to another group or window,
or hiding its container can recreate the component. Store durable state by
`dockItemId` in the host. The [editor example](README.md#try-the-examples)
shows this with editable drafts.

Workbench group tear-off renders the same delegate in a native window and
preserves window identity when switching tabs. **Dock Back** or closing the
window returns that group to the workbench. Floating-to-floating docking,
individual-tab tear-off, and exact placement on compositors such as Wayland
are outside the current contract.

## Persistence

Use `DockLayout.to_json()` / `DockLayoutAdapter.restoreLayout()` for the generic
view or `WorkbenchModel.serializeLayout()` / `restoreLayout()` for the
workbench. The adapters emit `layoutChanged` after snapshot-affecting changes;
hosts can connect a debounced save to this signal. A failed restore leaves the
active layout unchanged. Saved workbench region extents are preferences;
the surface enforces current content minima when laying out the panes.

Snapshots contain item descriptors and JSON metadata plus placement. They do
not contain delegate instances, edited documents, host state, feature flags,
or presentation settings. Keep IDs stable across runs. If the application's
current item set changed, the host should decide which snapshot entries remain
available; the engine does not automatically reconcile missing plugins or
renamed IDs.
