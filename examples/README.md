# Minimal DockLayoutView example

This example uses the packaged, editor-independent `DockLayoutView.qml` with a
`DockLayoutAdapter`. The host only provides the window chrome, mock items, and a
content delegate; the supplied view renders the recursive split tree, tab
strips, splitters, and drag/drop targets.

Try dragging a tab within a group to reorder it, into the center of another
group to move it, or to an edge to create an adjacent split. Splitter changes,
tab selection, and docking mutations update the `DockLayout` model. Splitter
minimums come from the dock items' declared minimum sizes.

`DockLayoutView` is a reusable `Item`, not a window or workbench shell. Hosts
can place it inside their own `RowLayout`, `SplitView`, or other Qt Quick
composition and provide a `contentDelegate` for host-specific item rendering.
It does not include workbench regions, floating windows, or application
persistence. See [`../INTEGRATION.md`](../INTEGRATION.md) for the full
integration boundary.

From the repository root, install the project dependencies and run:

```bash
python examples/minimal.py
```

The example imports the package directly from `src`, so it also works from an
uninstalled source checkout. It deliberately uses `DockLayout` rather than
`WorkbenchModel`, whose outer regions are intentionally tied to a center editor.
