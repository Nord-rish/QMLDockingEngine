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
| P0 | Layout tree/model | Represent split containers, tab groups, dock regions, and dock items as explicit state, separate from QML presentation. | Done | `WorkbenchLayout` owns a unified shell tree for all four regions and composes their validated `DockLayout` content trees; QML ordering and persistence derive from that tree. |
| P0 | Model mutations | Add, remove, move, reorder, split, merge, select, and resize operations update the model consistently. | Done | Covered by `tests/test_model.py`; empty groups are pruned and redundant splits collapsed. |
| P0 | Invariant validation | Reject or repair duplicate IDs, empty invalid containers, cyclic structures, and invalid split ratios. | Done | `DockLayout.validate()` rejects malformed trees and invalid references; normal mutations prune empty groups. |
| P0 | Minimum-size constraints | Resizing and docking respect per-view minimum dimensions and do not collapse required content. | Done | Minima propagate through all region trees; infeasible drops are rejected, and headless QML tests cover split resizing plus temporary undersized-window recovery without layout loss. |
| P1 | Extensible dock items | A view can provide title, icon, content, close behavior, minimum size, and allowed dock targets without changing the engine. | Done | `DockItem` descriptors serialize icon/content, close behavior, minimum dimensions, and allowed regions; `addDockItemFromJson` registers custom views and QML renders their icon/content. |

### 2. Workbench regions and visibility

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Primary side bar | Show/hide a view region beside the editor; switch between its views without losing their state. | Done | Explorer browses workspace files, Search returns bounded literal file/line matches, and Source Control shows read-only Git working-tree changes; selecting existing paths opens editor tabs. View selection/state and hide/restore remain covered. File-content rendering and Git staging/commit are out of scope. |
| P0 | Editor area | Provide the central region for one or more editor groups. | Done | Nested editor groups host read-only UTF-8 workspace files; bounded loading displays binary/large/out-of-workspace errors, and Search selection highlights the requested line. Editing and non-file editor providers remain out of scope. |
| P0 | Bottom panel | Provide a panel region for terminal/output-like views, with tabs or grouped views. | Done | The resizable panel hosts tabs and a read-only Output log with timestamps, file-open/Search-navigation events, bounded retention, and Clear. Terminal execution remains out of scope. |
| P1 | Secondary side bar | Show a second side region opposite the primary side bar and host views independently. | Done | The opposite side pane has independent visibility/size, catalog views, recursive split groups, hide/restore, cross-region group moves, and schema-backed persistence. Model/QML tests cover the full lifecycle. |
| P0 | Region visibility controls | Toggle primary side bar, secondary side bar, and panel independently; hidden regions restore their prior contents and sizes. | Done | Hiding and restoring regions preserves nested groups, active tabs, tree state, and sizes across serialization; model and headless QML tests cover the lifecycle. |
| P1 | Activity bar | Provide view-switching affordances, active-view indication, and configurable placement/visibility. | Done | QML activity buttons switch sidebar views, show checked/hidden state, restore hidden views on activation, and support independently persisted left/right placement and visibility. Integration tests drive selection, position, and visibility controls; glyphs remain title/icon descriptors rather than a separate catalog. |
| P1 | Status bar | Reserve a bottom workbench strip that remains separate from dockable panel content. | Done | Fixed-height QML status strip remains outside the dock tree and panel maximize area. |
| P1 | Panel position | Move the panel region to bottom, top, left, or right. | Done | The QML position selector reflows all four placements while retaining width/height and dock-tree state; integration tests drive the control and round-trip the dimensions. |
| P1 | Panel alignment | Support center, full-width/justified, left, and right alignment when the panel is at the bottom. | Done | The QML alignment selector drives center/justify/left/right geometry; it hides and is ignored for non-bottom placements. Model and QML tests verify persistence and preserved panel dimensions. |
| P1 | Maximize panel | Expand the panel into the available workbench content area and restore the previous layout/size. | Done | The toolbar maximizes/restores top, bottom, left, and right panels while preserving editor group trees, sidebars, and placement-specific width/height; integration tests verify exact serialized state restoration. |
| P1 | Primary side-bar position | Move the primary side bar between left and right while preserving the relative placement of the secondary side bar. | Done | The QML selector reorders the panes in both directions; the secondary sidebar remains opposite and activity-bar placement stays independent. Tests verify widths and restored positions. |

### 3. Tabs, views, and groups

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Tabbed groups | A dock group displays its items as tabs and shows exactly one selected item at a time. | Done | QML groups support dynamic tab creation, selection, close actions, and reordering; model and headless QML tests cover the lifecycle. |
| P0 | Select and close tabs | Select tabs; close one, close others, or close a group; select a predictable remaining tab after close. | Done | Tab context menus close other unpinned tabs in the group or close the group; pinned tabs are preserved and the last region tab is protected. |
| P0 | Reorder tabs | Drag tabs within a group to reorder them; ordering is reflected in the model and persisted. | Done | Same-group insertion/reordering is covered in editor, sidebar, panel, and secondary sidebar groups; tab order is serialized. |
| P0 | Grouping views | Place multiple views in the same dock group and switch between them via tabs. | Done | Center drops group views together; selection updates the active view. Model and headless QML tests cover grouping a split sidebar view and switching tabs. |
| P0 | Move view between regions | Move a view from a side bar to another side bar, editor area, or panel, and back. | Done | Catalog views open in any selected group or move there from their current group; drag/drop supports all workbench regions, including an empty secondary sidebar. |
| P1 | View toolbar/actions | Allow dock items to contribute a toolbar and overflow actions without changing dock behavior. | Done | `DockItem.actions` provides toolbar/overflow descriptors; QML renders them for the active item and emits `itemActionTriggered` without changing docking operations. |
| P1 | Group context menu | Offer group-level actions such as close group, move group, and reset location. | Done | Close Group, Move Group to another region, and Reset Location are available; tab order/active item and unaffected split structure are preserved. |
| P1 | Empty-group behavior | Define when an empty group disappears versus remains as a valid drop target; never leave an unusable blank region. | Done | Empty root groups remain reusable drop targets (including the optional secondary sidebar); empty non-root groups are pruned and redundant splits collapse. Close/move operations protect the final item in required regions. Model and QML tests cover empty-root persistence, UI recovery, and split pruning. |
| P1 | View visibility and ordering | Show/hide and reorder available views without losing their identity or saved placement. | Done | Individual views can be hidden/restored without losing group placement; the Manage Views dialog reorders catalog entries without moving open views, and both states persist. |

### 4. Editor groups and split layouts

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Split editor group | Split a group left/right or above/below to create a neighboring group. | Done | Four edge targets show previews only when the minimum-size-aware model check passes; Ctrl+Alt+Arrow provides all four keyboard split directions. |
| P0 | Nested/grid layouts | Support more than two groups, including rows and columns, without limiting the model to one split. | Done | Recursive trees now support group swaps, equal split distribution, directional neighbor lookup, and preserve sibling ratios through pruning; nested fixture and model tests cover the operations. |
| P0 | Resizable splitters | Resize neighboring groups interactively; preserve valid ratios and minimum sizes. | Done | Nested horizontal/vertical split handles preserve independent ratios across resize and restore; headless tests cover minimum stops and temporary undersized-window recovery. |
| P0 | Move editor tab between groups | Drag or command-move an editor tab to another group; the source group updates correctly. | Done | Center drops and Ctrl+Alt+Shift+Arrow move tabs between neighboring groups; source splits prune and keyboard focus follows the tab to its new group. |
| P1 | Open beside | Open an item in a new adjacent group without replacing the active group contents. | Done | The editor group's Add View menu offers Open Beside for catalog views; it creates a neighboring group while preserving existing tabs and supports repeated instances with unique IDs. Model/QML tests cover validation and persistence. |
| P1 | Equalize group sizes | Reset sibling group sizes to equal proportions. | Done | The group context menu equalizes the immediate parent split; nested split proportions remain unchanged. Model/QML tests cover the action. |
| P1 | Maximize/expand group | Temporarily expand the active group and restore all previous group dimensions. | Done | The editor tab context menu maximizes a selected group without changing persisted split ratios; the action restores the previous tree, and other workbench regions remain visible. Model/QML tests verify transient state and pixel-size restoration. |
| P1 | Pinned tabs | Pin tabs, keep them before regular tabs, and protect them from bulk close operations. | Done | Pin state persists, pinned tabs stay at the front, and Close Others/Close Group preserve pinned tabs. |
| P1 | Preview tabs | Support a transient preview tab that is replaced by the next preview open, with explicit promotion to a regular tab. | Done | The Open Preview action replaces the group's prior preview; promotion and persistence are covered by model/QML tests. |
| P2 | Locked groups | Prevent ordinary opens/moves into locked groups and persist the lock state. | Done | Groups expose Lock/Unlock in the tab context menu. Add/catalog actions and drag/keyboard destinations reject locked groups; moves out remain allowed, while Open Beside creates an unlocked adjacent group. Core schema 5/workbench schema 12 persist the flag and migrate older groups unlocked. |
| P2 | Split within an item | Allow a single editor item to show two synchronized or independently navigable panes if the item supports it. | Done | Split-capable `DockItem`s can select synchronized or independent pane mode. QML renders two focusable panes, and `itemPaneNavigationRequested` routes navigation to both panes or the selected pane. Core schema 6 migrates prior items as split-disabled. |

### 5. Drag and drop

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Dock drop targets | Show clear preview targets for center/tab insertion and each edge/split direction. | Done | Center drops and minimum-aware four-edge previews are available across workbench groups; rejected drops leave layout state unchanged with feedback. |
| P0 | Dock item drag | Drag a tab/view to reorder, group, split, or move to another region. | Done | Same-group insertion/reorder, center grouping, edge splitting, and cross-region moves are covered for editor, sidebar, panel, and secondary sidebar targets; rejected region drops show feedback. |
| P0 | Splitter drag | Resize split regions by dragging a visible divider with pointer feedback. | Done | Explicit SplitView handles provide hover/pressed color feedback, orientation-aware resize cursors, and accessible Splitter roles. Headless QML tests drag outer sidebar, secondary sidebar, panel (horizontal/vertical), and nested editor handles; constraints and persisted dimensions/ratios are verified. |
| P1 | Whole-group drag | Move a complete editor/dock group while preserving its internal tabs and layout. | Done | Each group's drag handle moves it to another visible region as a separate group; tabs, active item, unaffected source splits, and target tree are covered by headless QML/model tests. |
| P1 | Cancel and invalid drops | Escape/cancel restores the original layout; invalid drops produce no partial mutation. | Done | Escape cancels tab and whole-group drags without mutation. Undersized tab/group targets reject atomically and show feedback; headless QML tests cover both drag types. |
| P1 | External file drop | Accept file URLs from the operating system where appropriate and open or add them according to the target. | Done | File URLs are validated as existing local files, opened once with stable path-based IDs, and added to the receiving group across workbench regions; invalid URLs and undersized targets are non-mutating. Backend and synthetic QML drop-event tests cover these paths. |
| P2 | Tear-off/floating drop | Dropping outside the main window can detach supported content into a native floating window. | Done | Dragging a dock group beyond the workbench creates a native floating window; required regions keep their last group. QML tests cover detach and Dock Back. |

### 6. Layout persistence and recovery

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Save layout | Persist region visibility, split tree, sizes, tab order, active tabs, and dock locations. | Done | The versioned workbench envelope is saved to `QSettings`, keyed by workspace when supplied; the no-workspace key remains compatible. |
| P0 | Restore layout | Reopen the app with the prior valid layout and active selections. | Done | Startup restores the selected workspace's layout before QML load; invalid saves fall back to the default workbench. |
| P0 | Versioned schema | Layout state has a schema version and a migration path when the model changes. | Done | Core schema 6/workbench schema 13 persist split capability/mode, group locks, and floating groups alongside unified region, hidden-view, and catalog state; schema-1 through schema-12 workbench saves migrate atomically with groups unlocked, items split-disabled, and no floats. |
| P0 | Corrupt-state recovery | Invalid or stale state falls back safely to a usable default and does not prevent startup. | Done | The workspace-aware startup restore helper rejects invalid QSettings values atomically and leaves the default workbench intact; covered by persistence tests. |
| P1 | Reset layout | Provide a command/action to restore default view locations and a predictable default layout. | Done | The toolbar/dialog and Ctrl+Alt+R command reset to the built-in layout only after confirmation; cancel leaves state unchanged. |
| P1 | Workspace vs user state | Define which layout choices are global and which are saved per workspace; avoid leaking one workspace's layout into another. | Done | All workbench layout choices are scoped to the supplied workspace path; the legacy user-wide layout is used only when no workspace is supplied. `tests/test_persistence.py` verifies isolation. |
| P2 | Named presets | Save, select, and restore named layouts. | Done | The Layout Presets dialog saves/restores/deletes validated workbench snapshots; the preset collection is workspace-scoped independently of startup layout and survives normal QSettings persistence. |

### 7. Commands, focus, and accessibility

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Keyboard focus model | Focus can move between regions, groups, tabs, and content with a visible focus indicator. | Done | F6/region shortcuts, arrow tab navigation, and Tab/Shift+Tab cycling between a tab and its group content are covered with a visible content focus border. |
| P1 | Dock commands | Expose show/hide, focus, move view, split, close, maximize, reset, and navigation actions through commands. | Done | Region/group focus and moves, four-way splits, tab close, panel maximize, visibility, F6 navigation, and reset-layout shortcuts are covered. |
| P1 | Keyboard docking | Provide keyboard-accessible alternatives to drag-based view movement and group selection. | Done | Ctrl+Alt+Shift+G opens an accessible destination-group menu navigable by arrow keys/Enter; selected tabs move to the chosen visible group, focus follows, and invalid minimum-size targets are non-mutating. Existing region moves and split shortcuts remain available. |
| P1 | Tab keyboard behavior | Support keyboard selection, close, and reorder where feasible; avoid trapping focus in dock chrome. | Done | Arrow keys select tabs, Alt+Arrow reorders and restores focus, and Ctrl+W closes and focuses the selected remainder. Tab order includes pin/move/close controls and group content; Shift+Tab leaves content and returns through the chrome. Regression tests cover traversal and focus restoration. |
| P1 | Accessible semantics | Name regions and controls; expose selected/expanded state and logical tab order to assistive technology. | In progress | Regions, groups, tab lists/tabs, actions, and rejection alerts now expose roles/names and selected/expanded state. Qt accessibility-interface tests cover names, roles, checked/selected state, and focus order; real screen-reader testing remains outstanding. |
| P1 | High-DPI and scaling | Controls, hit targets, and splitters remain usable at supported display scale factors. | Done | A subprocess QML smoke test at 125%, 150%, and 200% checks loaded panes, tab/button hit sizes, and a working editor splitter. |
| P2 | Reduced-motion preference | Avoid or reduce layout animation when the system requests reduced motion. | Done | Centered-editor x/width transitions use zero duration when reduced motion is enabled. Startup detects Windows, GNOME, and macOS preferences with `QMLDOCKINGENGINE_REDUCED_MOTION` and `--reduced-motion`/`--no-reduced-motion` overrides; tests cover detection and animation gating. |

### 8. Workbench modes and advanced behavior

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P1 | Full screen integration | Full-screen mode does not corrupt or reset docking state. | Done | The toolbar toggles native full screen; headless QML tests verify region/group layout state survives enter/exit transitions. |
| P1 | Focus/Zen mode | Hide configurable workbench chrome and restore it exactly when the mode is exited. | Done | Focus Mode hides sidebars, panel, activity bar, toolbar, and status bar without mutating persisted layout; button and Ctrl+Alt+Z restore the prior state. |
| P2 | Centered editor layout | Constrain and center the editor content area without changing dock item ownership or stored dimensions. | Done | The Centered Editor toggle width-constrains and centers each editor group's content while preserving split ratios, region sizes, item ownership, and serialized layout state. |
| P2 | Floating windows | Detach supported groups/views into separate native windows, then re-dock or restore them. | Done | Floating group windows retain tabs/active selection and bounds, persist across startup restore, and Dock Back or window close returns the group to its source region. |
| P2 | Density/compact mode | Offer compact/default spacing without changing the underlying layout model. | Done | Compact Mode reduces tab/control heights, strip spacing, side headings, and status-bar height as transient presentation state; serialized ownership and dimensions remain unchanged. |

### 9. Reliability and test coverage

| Priority | Feature | Acceptance criteria | Status | Notes |
| --- | --- | --- | --- | --- |
| P0 | Model unit tests | Cover each model mutation, invariant, min-size rule, and failure/rollback path. | Done | `tests/test_model.py` covers insertion and pin boundaries, split/merge/resize rollback, subtree minima, empty-root reuse, preview conflicts, and strict schema decoding. |
| P0 | Serialization tests | Round-trip representative nested layouts; test old versions, malformed data, and missing dock items. | Done | Core/workbench round-trips, schemas 1-13, nested layout fixtures, hidden-view/catalog state, floating-group state, unknown references, malformed JSON, and atomic fallback are covered. |
| P0 | Interaction tests | Exercise tab selection/close/reorder, edge docking, splitting, resizing, and cancel behavior. | Done | Model and headless QML tests cover selection/close/reorder, bulk actions, group moves, hidden/custom views, all region drops, four-way min-aware splits, nested resizing, focus, previews/pins, cancellation, and invalid-drop feedback. |
| P0 | Layout regression fixtures | Keep representative default, split, multi-region, and restored layouts as regression cases. | Done | `tests/layout_fixtures.py` defines deterministic default and nested multi-region snapshots plus a restored-state fixture; `test_layout_fixtures.py` validates and round-trips them. |
| P1 | QML integration tests | Verify model changes update the scene graph and input/focus state without stale or duplicate views. | Done | Headless tests cover tab/content focus cycling, accessible state, dynamic add/close/restore without stale nodes, constrained splitters, and floating-window restore/dock-back without duplicate windows. Manual screen-reader checks remain in the accessibility pass. |
| P1 | Performance baseline | Validate interaction and restore time with many tabs and nested groups; avoid unnecessary full-tree rebuilds. | Done | `benchmarks/layout_benchmark.py` reports 500-tab and 48-group construction/serialize/restore/minimum-size timings; reference results are in `benchmarks/BASELINE.md` and a smaller smoke workload is tested. |
| P1 | Manual accessibility pass | Check keyboard-only use, screen-reader names/states, focus restoration, and scaling. | In progress | Automated Qt accessibility-interface checks cover names, roles, checked/focus states, context-menu keyboard access, and 125%-200% scaling; real screen-reader testing remains. |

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
