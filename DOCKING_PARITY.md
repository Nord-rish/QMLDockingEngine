# VS Code Docking Parity Tracker

This document tracks the docking and workbench-layout behavior that
QMLDockingEngine aims to provide, using the implementation in Microsoft's
`vscode` source repository as the reference. It is a feature tracker, not a
claim of API or binary compatibility with VS Code.

**Source baseline checked:** `microsoft/vscode` `main`, 2026-12-06  
**Current implementation:** a UI-independent Python core model now supports
nested split and tab-group state, validated mutations, minimum-size-aware split
resizing, and versioned JSON serialization. The Qt Quick app now presents an
initial single-window workbench with model-backed tabs, primary and secondary
sidebars, bottom-panel visibility controls, resizable regions, same-region tab
reordering, cross-region tab docking, and QSettings-backed layout persistence.
Editor, sidebar, and panel groups now split recursively from four edge targets
and retain their splitter ratios. Workspace-specific persistence remains future
work.

## Scope

Parity here means comparable **layout and docking behavior**: users can place,
resize, rearrange, hide, restore, and persist dockable views and editor groups.
It does not mean implementing VS Code's code editor, source control, terminal,
debugger, extension host, or exact visual styling. Floating windows and some
workbench modes are tracked as later enhancements because they may require
separate native windows and platform-specific handling.

## Source-code mapping

The main reference is VS Code's generic `Grid`/`GridView`/`SplitView` layout
stack. It is a tree of branch nodes and view leaves, with nested split
orientations; it is not just a collection of fixed left/right/bottom panes.
The workbench then composes that substrate into editor, side-bar, and panel
parts. QMLDockingEngine should keep those concerns separate: a reusable layout
model, dock-item/group behavior, and the workbench regions that host them.

| VS Code source concept | Behavior to track in QMLDockingEngine | Tracker sections |
| --- | --- | --- |
| `Grid` and `GridView` | Arbitrary nested split tree; address views by identity; add, remove, move, swap, resize, show/hide, maximize, expand, distribute sizes, and find directional neighbors. | 1, 4, 5 |
| `SplitView` and sashes | Horizontal/vertical partitions, draggable dividers, min/max constraints, boundary sashes, and sash reset behavior. | 1, 4, 5, 9 |
| `Sizing` strategies | Fixed sizing plus split, distribute, auto, and invisible sizing; a hidden view remembers its previous visible size. | 1, 2, 6 |
| `SerializableGrid` | Serialize the nested grid, orientation, dimensions, visibility, maximized state, and item-specific data; restore through a view deserializer. | 6, 9 |
| Workbench `EditorPart` and editor groups | Compose tabbed editor groups inside a grid; keep editor/tab lifecycle distinct from generic view docking. | 3, 4, 6 |
| Workbench panel and side-bar parts | Compose top-level workbench areas around the editor grid, with their own visibility, placement, and view containers. | 2, 3, 6, 8 |

**Parity rule:** match observable behavior and state transitions, not VS Code's
DOM-specific implementation details or TypeScript API shape. In particular,
QMLDockingEngine may use a Qt Quick-native tree/model, but it should preserve
the grid semantics above.

## Status key

| Status | Meaning |
| --- | --- |
| Not started | No implementation in the repository. |
| In progress | Implementation exists but acceptance criteria are incomplete. |
| Done | Implemented and covered by the relevant tests below. |
| Deferred | Deliberately postponed; rationale should be recorded in Notes. |

Priorities: **P0** is required for a useful docking engine, **P1** completes
the expected workbench experience, and **P2** is advanced or platform-sensitive
parity.

## Feature tracker

### 1. Docking model and invariants

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Stable dock item identity | Every view/editor has a stable unique ID independent of its title or current location. | Done | `DockItem.id` is independent of its title and group. |
| P0 | Layout tree/model | Represent split containers, tab groups, dock regions, and dock items as explicit state, separate from QML presentation. | In progress | Each sidebar, editor, and panel region has a separate tree; a unified region tree is not modeled yet. |
| P0 | Model mutations | Add, remove, move, reorder, split, merge, select, and resize operations update the model consistently. | Done | Covered by `tests/test_model.py`; empty groups are pruned and redundant splits collapsed. |
| P0 | Invariant validation | Reject or repair duplicate IDs, empty invalid containers, cyclic structures, and invalid split ratios. | Done | `DockLayout.validate()` rejects malformed trees and invalid references; normal mutations prune empty groups. |
| P0 | Minimum-size constraints | Resizing and docking respect per-view minimum dimensions and do not collapse required content. | In progress | Minima now propagate through editor, sidebar, and panel panes; infeasible cross-region and edge-split drops are rejected. Automated QML interaction coverage remains. |
| P1 | Extensible dock items | A view can provide title, icon, content, close behavior, minimum size, and allowed dock targets without changing the engine. | Not started | |

### 2. Workbench regions and visibility

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Primary side bar | Show/hide a view region beside the editor; switch between its views without losing their state. | In progress | Initial model-backed view tabs, show/hide control, and content-derived minimum width; view content and lifecycle are placeholders. |
| P0 | Editor area | Provide the central region for one or more editor groups. | In progress | Initial central editor tab group; split editor groups are not yet exposed in the workbench. |
| P0 | Bottom panel | Provide a panel region for terminal/output-like views, with tabs or grouped views. | In progress | Initial model-backed panel tabs, resizable region, and content-derived minimum dimensions; content is placeholder. |
| P1 | Secondary side bar | Show a second side region opposite the primary side bar and host views independently. | In progress | Independently visible, resizable, persistable, and supports its own recursive dock tree. |
| P0 | Region visibility controls | Toggle primary side bar, secondary side bar, and panel independently; hidden regions restore their prior contents and sizes. | In progress | Primary sidebar, secondary sidebar, and panel toggle independently and retain sizes; hidden-group management remains. |
| P1 | Activity bar | Provide view-switching affordances, active-view indication, and configurable placement/visibility. | In progress | Sidebar-backed activity buttons switch views and indicate active items; left/right placement and visibility persist. Icons and a separate view catalog remain. |
| P1 | Status bar | Reserve a bottom workbench strip that remains separate from dockable panel content. | Done | Fixed-height QML status strip remains outside the dock tree and panel maximize area. |
| P1 | Panel position | Move the panel region to bottom, top, left, or right. | In progress | Position selector reflows the panel while retaining separate width/height and dock-tree state. |
| P1 | Panel alignment | Support center, full-width/justified, left, and right alignment when the panel is at the bottom. | In progress | Bottom-panel contents align center/left/right or full-width; alignment is persisted and ignored at other positions. |
| P1 | Maximize panel | Expand the panel into the available workbench content area and restore the previous layout/size. | In progress | Panel fills the center workbench area, hides/restores editor presentation, and preserves placement-specific dimensions; maximized state persists. |
| P1 | Primary side-bar position | Move the primary side bar between left and right while preserving the relative placement of the secondary side bar. | In progress | Left/right control reorders the panes; the secondary sidebar stays opposite the primary, with activity-bar placement preserved independently. |

### 3. Tabs, views, and groups

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Tabbed groups | A dock group displays its items as tabs and shows exactly one selected item at a time. | In progress | Core model and initial QML workbench selection are wired; dynamic add/close/reorder UI remains. |
| P0 | Select and close tabs | Select tabs; close one, close others, or close a group; select a predictable remaining tab after close. | In progress | Tabs can be selected and individually closed; the last tab in each initial region is protected. Close-others/group actions remain. |
| P0 | Reorder tabs | Drag tabs within a group to reorder them; ordering is reflected in the model and persisted. | In progress | Pointer drag/drop and left/right controls update model order; persistence remains. |
| P0 | Grouping views | Place multiple views in the same dock group and switch between them via tabs. | Not started | |
| P0 | Move view between regions | Move a view from a side bar to another side bar, editor area, or panel, and back. | In progress | Tabs move between the initial sidebar, editor, and panel groups; secondary sidebar and arbitrary targets remain. |
| P1 | View toolbar/actions | Allow dock items to contribute a toolbar and overflow actions without changing dock behavior. | Not started | |
| P1 | Group context menu | Offer group-level actions such as close group, move group, and reset location. | Not started | |
| P1 | Empty-group behavior | Define when an empty group disappears versus remains as a valid drop target; never leave an unusable blank region. | Not started | |
| P1 | View visibility and ordering | Show/hide and reorder available views without losing their identity or saved placement. | Not started | |

### 4. Editor groups and split layouts

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Split editor group | Split a group left/right or above/below to create a neighboring group. | In progress | Four editor edge targets create model-backed groups; min-size-aware edge previews and split commands remain. |
| P0 | Nested/grid layouts | Support more than two groups, including rows and columns, without limiting the model to one split. | In progress | The QML editor tree renders recursively and persists nested split sizes; broader layout operations remain. |
| P0 | Resizable splitters | Resize neighboring groups interactively; preserve valid ratios and minimum sizes. | In progress | Qt Quick splitters update persisted ratios and respect model-derived editor minima; exhaustive recovery for undersized windows remains. |
| P0 | Move editor tab between groups | Drag or command-move an editor tab to another group; the source group updates correctly. | In progress | Center drops move tabs between groups; edge drops split, and empty groups prune automatically. |
| P1 | Open beside | Open an item in a new adjacent group without replacing the active group contents. | Not started | |
| P1 | Equalize group sizes | Reset sibling group sizes to equal proportions. | Not started | |
| P1 | Maximize/expand group | Temporarily expand the active group and restore all previous group dimensions. | Not started | |
| P1 | Pinned tabs | Pin tabs, keep them before regular tabs, and protect them from bulk close operations. | In progress | Pin state persists, pinned tabs stay at the front, and the QML pin control is available; bulk-close behavior remains. |
| P1 | Preview tabs | Support a transient preview tab that is replaced by the next preview open, with explicit promotion to a regular tab. | Done | The Open Preview action replaces the group's prior preview; promotion and persistence are covered by model/QML tests. |
| P2 | Locked groups | Prevent ordinary opens from replacing/moving into a locked group; persist the lock state. | Not started | |
| P2 | Split within an item | Allow a single editor item to show two synchronized or independently navigable panes if the item supports it. | Not started | Similar to VS Code Split Editor in Group |

### 5. Drag and drop

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Dock drop targets | Show clear preview targets for center/tab insertion and each edge/split direction. | In progress | Region targets and four edge zones are shown for editor, sidebar, and panel groups. Infeasible center/edge drops are rejected. |
| P0 | Dock item drag | Drag a tab/view to reorder, group, split, or move to another region. | In progress | Same-region reorder, cross-region moves, and four-way splits for all three regions are implemented. |
| P0 | Splitter drag | Resize split regions by dragging a visible divider with pointer feedback. | In progress | Workbench, editor, sidebar, and panel splitters update persisted dimensions/ratios. |
| P1 | Whole-group drag | Move a complete editor/dock group while preserving its internal tabs and layout. | Not started | |
| P1 | Cancel and invalid drops | Escape/cancel restores the original layout; invalid drops produce no partial mutation. | In progress | Escape cancels active tab drags; rejected drops leave layout untouched and show a timed message. Automated QML tests cover both paths. |
| P1 | External file drop | Accept file URLs from the operating system where appropriate and open or add them according to the target. | Not started | |
| P2 | Tear-off/floating drop | Dropping outside the main window can detach supported content into a native floating window. | Not started | Platform-sensitive |

### 6. Layout persistence and recovery

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Save layout | Persist region visibility, split tree, sizes, tab order, active tabs, and dock locations. | In progress | App saves a versioned workbench envelope to `QSettings` on exit; workspace scoping and future region types remain. |
| P0 | Restore layout | Reopen the app with the prior valid layout and active selections. | In progress | `QSettings` restore runs before QML load; tabs, visibility, region sizes, panel position, and split trees are covered by round-trip tests. |
| P0 | Versioned schema | Layout state has a schema version and a migration path when the model changes. | In progress | Core layouts use schema 1; workbench schema 7 migrates schema-1 through schema-6 saves with newer region and panel defaults. |
| P0 | Corrupt-state recovery | Invalid or stale state falls back safely to a usable default and does not prevent startup. | In progress | `WorkbenchModel.restoreLayout()` rejects invalid data atomically; startup continues with the default layout. |
| P1 | Reset layout | Provide a command/action to restore default view locations and a predictable default layout. | Not started | VS Code Reset View Locations |
| P1 | Workspace vs user state | Define which layout choices are global and which are saved per workspace; avoid leaking one workspace's layout into another. | Not started | |
| P2 | Named presets | Save, select, and restore named layouts. | Not started | |

### 7. Commands, focus, and accessibility

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Keyboard focus model | Focus can move between regions, groups, tabs, and content with a visible focus indicator. | In progress | F6 and region shortcuts focus tabs; arrow navigation and focus indicators are covered. Content focus cycling remains. |
| P1 | Dock commands | Expose show/hide, focus, move view, split, close, maximize, reset, and navigation actions through commands. | In progress | Region focus/move, editor split, tab close, panel maximize, and visibility commands have shortcuts; reset/menu coverage remains. |
| P1 | Keyboard docking | Provide keyboard-accessible alternatives to drag-based view movement and group selection. | In progress | Ctrl+Alt+1/2/3/0 moves focused tabs; Ctrl+Alt+Arrow splits editor tabs; cross-group selection remains limited. |
| P1 | Tab keyboard behavior | Support keyboard selection, close, and reorder where feasible; avoid trapping focus in dock chrome. | In progress | Arrow selection, Alt+Arrow reorder, and Ctrl+W close are available; full tab-order audit remains. |
| P1 | Accessible semantics | Name regions and controls; expose selected/expanded state and logical tab order to assistive technology. | In progress | Regions, tabs, activity buttons, and actions have accessible names/selection; screen-reader testing remains. |
| P1 | High-DPI and scaling | Controls, hit targets, and splitters remain usable at supported display scale factors. | Not started | |
| P2 | Reduced-motion preference | Avoid or reduce layout animation when the system requests reduced motion. | Not started | |

### 8. Workbench modes and advanced behavior

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P1 | Full screen integration | Full-screen mode does not corrupt or reset docking state. | Not started | Native window behavior |
| P1 | Focus/Zen mode | Hide configurable workbench chrome and restore it exactly when the mode is exited. | Not started | VS Code Zen Mode |
| P2 | Centered editor layout | Constrain and center the editor content area without changing dock item ownership or stored dimensions. | Not started | |
| P2 | Floating windows | Detach supported groups/views into separate native windows, then re-dock or restore them. | Not started | Requires multi-window lifecycle design |
| P2 | Density/compact mode | Offer compact/default spacing without changing the underlying layout model. | Not started | |

### 9. Reliability and test coverage

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Model unit tests | Cover each model mutation, invariant, min-size rule, and failure/rollback path. | In progress | Initial standard-library unit suite covers the core model operations and validation paths. |
| P0 | Serialization tests | Round-trip representative nested layouts; test old versions, malformed data, and missing dock items. | In progress | Core/workbench round-trips, unknown references, unsupported versions, malformed JSON, and fallback are covered. |
| P0 | Interaction tests | Exercise tab selection/close/reorder, edge docking, splitting, resizing, and cancel behavior. | In progress | Unit and headless QML tests cover selection/close/reorder, cross-region moves, four-way splits, constrained resizing, keyboard actions, preview/pinned tabs, cancellation, and rejected drops. |
| P0 | Layout regression fixtures | Keep representative default, split, multi-region, and restored layouts as regression cases. | Not started | |
| P1 | QML integration tests | Verify model changes update the scene graph and input/focus state without stale or duplicate views. | In progress | `tests/test_qml_interactions.py` runs the real QML scene headlessly and checks tab/group changes and constrained splitters. Focus/accessibility coverage remains. |
| P1 | Performance baseline | Validate interaction and restore time with many tabs and nested groups; avoid unnecessary full-tree rebuilds. | Not started | |
| P1 | Manual accessibility pass | Check keyboard-only use, screen-reader names/states, focus restoration, and scaling. | Not started | |

## Suggested milestones

1. **M0 — Core model:** docking tree, invariants, mutations, serialization, and unit tests.
2. **M1 — Single-window workbench:** primary side bar, editor area, panel, tab groups, splitters, drag/drop, and persistence.
3. **M2 — VS Code layout parity:** secondary side bar, panel placement/alignment, reset commands, keyboard operations, pinned/preview tabs, and accessibility.
4. **M3 — Advanced layouts:** maximize/Zen modes, locked groups, named presets, and floating windows where supported.

Milestones are ordering guidance only; feature status above is authoritative.

## Reference

- [VS Code source: `grid.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/grid/grid.ts) — public grid operations, directional placement, visibility, sizing, maximize/expand, neighboring views, and `SerializableGrid`.
- [VS Code source: `gridview.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/grid/gridview.ts) — grid tree and layout behavior backing the public `Grid` API.
- [VS Code source: `splitview.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/base/browser/ui/splitview/splitview.ts) — split layout and sash behavior used by the grid.
- [VS Code source: `editorPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/editor/editorPart.ts) — workbench editor-area composition and editor groups.
- [VS Code source: `panelPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/panel/panelPart.ts) and [`sidebarPart.ts`](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/sidebar/sidebarPart.ts) — workbench panel and side-bar parts.
