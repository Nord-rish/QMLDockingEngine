# Integrating QMLDockingEngine

This project has a UI-independent docking model, an embeddable generic Qt Quick
view, and an embeddable workbench surface. Choose the integration level that
matches the amount of UI you want to adopt. The core and workbench paths use
distinct model adapters and are not interchangeable.

## What the engine supplies

### `DockLayout`: state and operations, no UI

`qml_docking_engine.model.DockLayout` is the lower-level core. It stores a
recursive split tree, groups, tab order and active selections. It provides
validated add/remove/move/reorder/split/merge/resize operations, minimum-size
calculations, and versioned JSON serialization. `DockItem` holds docking
metadata such as a stable ID, title, minimum dimensions, allowed targets, close
behavior, icon, and optional text content.

This layer does **not** create Qt objects, draw a tab strip or splitter, process
pointer/keyboard events, or render item content. Its default state is an empty
root group called `main`; it does not seed a workspace or choose a UI.

### `DockLayoutAdapter` and `DockLayoutView.qml`: embeddable split/tab UI

`DockLayoutAdapter` exposes a `DockLayout` to QML: its current tree, minimum
sizes, and selection, move, split, resize, and restore operations. The packaged
`DockLayoutView.qml` is a reusable Qt Quick `Item`, not a window. It renders that
tree recursively, applies item minimum sizes to splitters, saves splitter
changes back to the model, and supplies tab selection/reordering/move/split
interactions. A host can place it inside its own `RowLayout`, `SplitView`, or
other composition.

The host may provide a `contentDelegate` component. It receives `dockItemId`,
`dockGroupId`, and `dockItem` properties, allowing the host to render real
content without changing the docking view. Colors and the edge-drop threshold
are also configurable properties. The view deliberately does not define a
window, editor area, sidebars, panel region, or product navigation.

### `WorkbenchModel` and `DockingSurface.qml`: an embeddable workbench surface

`WorkbenchModel` adapts docking state to Qt Quick and adds workbench concepts:
optional editor/sidebar/panel regions, tab lifecycle, cross-region docking,
visibility, region placement, constrained drops, and workbench snapshot
serialization. The packaged `DockingSurface.qml` renders those regions and
provides workbench controls and interactions, including tab/group controls,
pointer and keyboard docking, splitters, and floating-group windows. It is an
`Item`, so hosts can place it in their own window and provide their own chrome.

`DockingSurface.qml` accepts `workbench` and `presentation` properties and
consumes the `WorkbenchModel` tree/data format. It is separate from
`DockLayoutView.qml`; the two surfaces consume different model adapters and
tree formats. `Main.qml` remains a compatibility window wrapper, while
`DemoWindow.qml` is the standalone demo host with its own title bar and setup.
Hosts can style the workbench surface through its color properties, including
`editorBackgroundColor`, `panelBackgroundColor`, `splitterColor`,
`splitterHoverColor`, `focusAccentColor`, `accentColor`, `headingTextColor`,
`tabIconTextColor`, `contentTitleColor`, `contentTextColor`, feedback/drag
preview colors, `dropPreviewColor`, `groupDragHandleColor`, and
`scrollbarThumbColor`.
Both `DockLayoutView` and `DockingSurface` also expose
`minimumDragPreviewWidth` and `maximumDragPreviewWidth` (defaults 128 and 360);
the dragged-tab preview sizes to the measured label within those bounds.

The workbench `contentDelegate` receives `dockItem`, `dockItemId`,
`dockRegion`, `dockGroupId`, and `dockPaneIndex`. `dockItem` includes JSON-safe
metadata and action descriptors, so a host can select a view by stable ID or
metadata kind and handle its own action/content behavior. The component mapping
is a `DockingSurface` property and is never part of a serialized workbench
snapshot.

## What the host application supplies

Whichever path is chosen, the host owns application-specific behavior:

- **Real item content.** Both `DockLayoutView.qml` and `DockingSurface.qml`
  accept a host-owned `contentDelegate`. The delegate receives the item's ID,
  metadata, descriptor, region/group identity, and (for in-item splits) pane
  index. A host can dispatch on item ID or metadata type. The live QML component
  mapping stays on the surface; serialized layout state contains only item
  identity and JSON metadata/content, never a component instance.
- **Item action effects.** The default workbench content card renders declared
  toolbar/overflow actions. The host still performs their effects through
  `WorkbenchModel.itemActionTriggered`; a custom content delegate may render its
  own action UI from `dockItem.actions`.
- **Persistence policy.** The models serialize/validate layout snapshots, but
  the host chooses when to save, where to store snapshots, workspace identity,
  and what recovery UI to show if restore fails.
- **External payload interpretation.** The workbench can route URI-list drops
  and emit `externalDropReceived`; the host decides what those URLs mean and
  whether to open or import anything.
- **Host navigation for in-item panes.** If an item opts into split-within-item,
  the host handles `itemPaneNavigationRequested` and supplies the actual panes.
- **Product shell.** Workspace/project navigation, window title and chrome,
  menus, status UI, and other product features remain host responsibilities.

## Defaults are not host content

`WorkbenchModel()` uses `WorkbenchFeatures()` with every feature disabled and
starts with empty region layouts. Side and panel areas depend on
`center_editor=True`. `create_demo_workbench()` explicitly enables regions and
seeds placeholder tabs for the standalone launcher; it is not part of model
construction. Hosts should add their own `DockItem` descriptors to the
intended regions/groups. `resetLayout()` returns to an empty model unless a host
sets a reset snapshot; the demo factory captures its placeholder baseline.

`DockingPresentation` supplies default regular/compact metrics. A host may
override metrics and reduced-motion preference. These presentation preferences
are separate from serialized docking layout state.

## Choosing an integration level

### Embed the workbench surface

Choose this when the editor/sidebar/panel model and supplied workbench UI fit
your application. Construct an empty `WorkbenchModel(features=...)`, add your
item descriptors, and instantiate `DockingSurface` inside your own window.
Supply the model and `DockingPresentation` as properties. Set
`contentDelegate` to render host-owned UI. `Main.qml` remains available as a
compatibility window wrapper; the launcher uses `DemoWindow.qml` and
`create_demo_workbench()` for placeholder content.

The module import is `qml_docking_engine 1.0`; add the parent directory of the
installed Python package to the QML engine's import paths. Then use the surface
directly in the host composition:

```qml
import qml_docking_engine 1.0

DockingSurface {
    anchors.fill: parent
    workbench: hostWorkbench
    presentation: hostPresentation
    contentDelegate: hostContent
}
```

The surface keeps the supplied workbench tab and docking behavior while leaving
window chrome and item content to the host.

### Embed `DockLayoutView`

Choose this when you want docking without the editor-centered workbench shell.
Construct a `DockLayout`, wrap it in `DockLayoutAdapter`, and assign the adapter
to a `DockLayoutView` instance. Supply dock items and, when needed, a
`contentDelegate`; compose the view within the host's own window/layout. The
view keeps the core model as the source of truth for its built-in tab and split
interactions.

For a filesystem-installed package, add the package's parent directory to the
engine import paths and expose the adapter to QML:

```python
from pathlib import Path

import qml_docking_engine
from qml_docking_engine import DockLayoutAdapter

engine.addImportPath(str(Path(qml_docking_engine.__file__).resolve().parent.parent))
engine.rootContext().setContextProperty("dockAdapter", DockLayoutAdapter(layout))
```

Then compose the view in host QML:

```qml
import qml_docking_engine 1.0

DockLayoutView {
    anchors.fill: parent
    adapter: dockAdapter
    contentDelegate: hostItemContent
}
```

`examples/minimal.py` and `examples/MinimalWindow.qml` illustrate this route:
they build mock items and host chrome, then import the packaged
`DockLayoutView.qml` with a mock content delegate. The generic view is not a
feature-parity replacement for the workbench surface; it intentionally omits
workbench regions, floating windows, and product-specific behavior.

### Build a custom view over `DockLayout`

Choose this when the supplied generic split/tab presentation does not fit. The
host can use `DockLayoutAdapter` or provide its own Qt-facing adapter and QML or
widget renderer. The host then owns rendering, input, and UI policy, while
`DockLayout` remains the validated state/operation layer.

## Extension points versus visual customization

`DockItem` descriptors remain the data-level extension point: identity, labels,
metadata, minimums, docking targets, close behavior, actions, and optional text.
The `DockingSurface` content delegate provides a host-owned renderer without
putting a live component into serialized layout state. Hosts needing different
tabs/groups can use `DockLayoutView` or build a custom view over `DockLayout`.

For a complete minimal example run command, see [`examples/README.md`](examples/README.md).
