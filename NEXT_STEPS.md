# Development handoff

## Current state

The workbench is implemented with a UI-independent
`DockLayout`, model-backed tabs, workspace-backed Explorer and Search views,
read-only Git Source Control and text-file editor content, recursive
editor/sidebar/panel groups, and a read-only Output log,
four-edge splitting, constrained splitters and docking, cross-region moves,
panel position/alignment/maximize controls, a secondary sidebar, activity bar,
status bar, keyboard focus/move/split commands, and QSettings persistence.
Pinned and preview editor tabs are also implemented and serialized.
Views can be moved to and from the secondary sidebar, which may remain empty.
Groups expose a **+** control for creating dynamic tabs with unique identities.
`WorkbenchLayout` now composes all four region trees beneath a validated shell
split tree; core schema is version 6 and the workbench persistence schema is version 13.

Latest verification on Windows: `.\.venv\Scripts\python.exe -m unittest discover
-s tests -v` passes all 176 tests. `.\.venv\Scripts\python.exe -m compileall -q
src tests` also passes. The QML tests use the offscreen Qt platform and may
print harmless `propagateSizeHints` notices.

## Latest completed work

Implemented **Close Others** and **Close Group** from tab context menus. Both
operate within the selected group, preserve pinned tabs, keep the target tab
active for Close Others, and protect the final tab in a region. Closing an
unpinned split group prunes its empty split branch. Model and headless QML tests
cover these behaviors.

Verified the P0 **Grouping views** workflow: a center drop groups views into the
same dock group, and selecting a tab switches the active view. Model and
headless QML tests cover grouping a split sidebar view and switching tabs.

Extended cross-region view movement to and from the secondary sidebar. The
optional region may become empty and accept views again; model and headless QML
tests cover the round trip.

Added a per-group **+** control for creating new tabs. New tabs receive unique
IDs, readable non-conflicting titles, become active immediately, and persist
with the layout. Model and headless QML tests cover creation and selection.

Added catalog actions for Outline, Timeline, and Extensions. A catalog view
opens in the chosen group or moves there if already open; model and QML tests
cover creation and cross-region movement.

Introduced `WorkbenchLayout`, a workbench-wide shell tree composing the primary
sidebar, secondary sidebar, editor, and panel trees. Region ordering and panel
splits derive from it, and schema 12 migrates older saves while rejecting
malformed tree state atomically.

Verified minimum-size recovery with nested editor/sidebar trees and both
sidebars visible. Programmatically shrinking the window below its calculated
minimum preserves pane minima and serialized layout state; growing it restores
the original layout.

Added deterministic default, nested multi-region, and restored-layout fixtures.
Their tests validate region trees, split ratios, secondary-sidebar state, and
lossless serialization round trips.

Expanded core model mutation tests and fixed strict version parsing so booleans
and floats cannot masquerade as schema integers. Failure cases verify state
remains unchanged after rejected operations.

Verified region hide/show lifecycle with nested sidebar and panel groups, a
populated secondary sidebar, active tabs, sizes, and persistence. All region
trees remain intact while hidden and reappear unchanged.

Added per-view hide/show without removing items from their groups. Hidden views
retain identity and placement, are persisted in schema 12, and can be restored
from the toolbar or sidebar activity bar. Hidden views no longer constrain
region minimum sizes.

Added catalog ordering controls to the Manage Views dialog. Reordering catalog
entries persists in schema 12 and does not move views already open in groups.

Added **Move Group** to tab context menus. Moving to another region keeps all
tabs and the source active item together, preserves unaffected nested splits,
and rejects moves that would empty a protected region.

Added **Reset Location** to group context menus. It merges a split group back
into the region's base group while preserving its tabs, active item, and other
nested splits.

Added a dedicated group drag handle for moving a complete group to another
region. The target receives it as a separate group; minimum sizes are checked,
and source/target tree structure and tab selection are regression-tested.

Completed the four edge-split previews and keyboard split directions. Preview
zones now appear only when `canDockItemToGroup` confirms the target can satisfy
the required dimensions.

Added extensible `DockItem` descriptors for icons, content text, minimum size,
close behavior, and allowed regions. `WorkbenchModel.addDockItemFromJson` accepts
custom descriptors; tests verify rendering, close behavior, target restrictions,
and core schema migration.

Extended descriptors with toolbar and overflow actions. The active group's QML
content renders the actions and emits `itemActionTriggered` so host code can
handle action IDs without changing docking behavior.

Expanded nested-tree operations with group swapping, equal split distribution,
and directional neighbor lookup. Rollback and minimum-extent tests cover invalid
operations; deterministic grid fixtures cover rows and columns.

Completed keyboard focus cycling between tabs and their group content with
Tab/Shift+Tab; the content target shows a visible focus border.

Verified nested splitter recovery: independent horizontal/vertical sash drags
update separate split ratios, enforce child minima, and round-trip both ratios
through workbench persistence.

Completed keyboard moves between adjacent editor groups with
Ctrl+Alt+Shift+Arrow; the active tab and keyboard focus follow the moved item.

Extended accessibility integration tests to query Qt's accessible interfaces
for region/tab/activity/toolbar names and selection states, and keyboard-opened
group actions. Focus cycling checks selected-tab and content focus state. A real
screen-reader pass is still outstanding.

Added workspace-scoped `QSettings` keys selected by `--workspace` or
`QMLDOCKINGENGINE_WORKSPACE`. Different workspaces restore independently; runs
without a workspace continue using the legacy user-wide key.

The offscreen QML checks were adjusted for Qt 6.12's 6-pixel splitter handles
and the toolbar's width requirement so they run in this Windows venv.

## Next proposed step — awaiting confirmation

Completed dock-item drag coverage across editor, primary/secondary sidebars, and
panel: same-group insertion, edge previews/splits, cross-region rejection
feedback, and minimum-constrained targets all have headless QML coverage.

Added workspace-aware startup recovery: malformed workspace QSettings data is
rejected while the default workbench remains usable.

Added `benchmarks/layout_benchmark.py` and recorded the Windows reference run in
`benchmarks/BASELINE.md`; the smoke test exercises many tabs, nested groups, and
layout restore.

Added a Full Screen toolbar toggle and headless regression coverage confirming
that visibility, group trees, and split ratios survive native full-screen entry
and exit.

Added Focus Mode with an Exit Focus affordance and Ctrl+Alt+Z toggle. It hides
workbench chrome without changing saved layout state and restores prior
visibility/maximize settings on exit.

Added confirmed **Reset Layout** from the toolbar and Ctrl+Alt+R. Cancel is
non-mutating; confirmation restores default regions, views, and catalog order.

Added **Equalize Group Sizes** to group context menus. It distributes the
immediate parent split evenly while leaving nested split ratios unchanged.

Verified the real QML scene in separate offscreen processes at 125%, 150%, and
200% scale. Tab/button target sizes and editor splitter interaction remain usable.

Added OS file-URL DropAreas over workbench groups. Existing local files open as
path-backed dock items with stable IDs; repeat drops reuse the open item, and
invalid URLs or insufficient target dimensions leave layout state unchanged.
Synthetic QML drag/drop events verify the actual DropArea integration.

Added **Open Beside** to editor groups' Add View menu. Catalog views now open in
a new neighboring group while preserving the original group's tabs; repeated
opens use unique item IDs and the nested layout persists across restore.

Added **Maximize Group** to editor tab context menus. It temporarily hides
neighboring editor groups without changing persisted split ratios; Restore Group
brings back the original dimensions, while sidebars and panel remain visible.

Defined empty-group lifecycle: empty root groups remain as reusable drop targets,
while empty non-root groups are pruned and redundant splits collapse. Required
regions retain their last item; an empty editor root remains usable through its
Add View menu and external file drop target.

Added the Ctrl+Alt+Shift+G keyboard destination-group picker. Arrow keys and
Enter move the focused tab to a selected visible group; focus follows successful
moves, and minimum-constrained targets reject without layout mutation.

Completed tab keyboard traversal: Tab moves through pin/reorder/close controls and
into group content; Shift+Tab can leave the content area. Ctrl+W restores focus to
the selected remaining tab after close, and Alt+Arrow preserves focus after reorder.

Improved accessibility metadata for region panes, dock groups, page-tab lists and
tabs, toolbars, alerts, and toggle controls. Selection and maximize states are
exposed; Qt accessibility-interface tests verify names, roles, state, and focus
order. Real screen-reader testing remains outstanding.

Completed P0 **Splitter Drag** with explicit accessible divider handles, hover
and pressed feedback, and orientation-specific resize cursors. QML tests drag
primary/secondary sidebar, panel in both orientations, and nested editor handles;
minimum constraints and persisted dimensions/ratios are covered.

Completed **Cancel and Invalid Drops** for both tabs and whole groups. Escape
leaves the serialized layout untouched, while constrained targets reject with
feedback and no partial move.

Implemented **Locked Groups** with Lock/Unlock in group context menus. Locked
groups reject incoming catalog/dynamic items and tab moves, remain readable and
movable out of, while Open Beside remains available in a new unlocked group.
Lock state persists; core schema 6 and workbench schema 13 migrate older group
nodes as unlocked.

Implemented **Split Within an Item** for opt-in editor items. Synchronized mode
routes navigation requests to both panes; independent mode reports the focused
pane. The view menu toggles either mode or restores a single pane, and the core
schema migrates older items as split-disabled.

Implemented **Named Presets** with workspace-scoped storage, validated saves,
restore, and deletion from the Layout Presets dialog. Presets remain separate
from the startup layout and do not change it unless explicitly restored.

Implemented **Centered Editor Layout** as a transient view mode. It centers and
constrains editor-group content without changing ownership, split ratios, side
dimensions, or serialized workbench layout.

Implemented **Reduced Motion** detection for Windows, GNOME, and macOS, with an
environment and CLI override. Centered-editor content transitions are disabled
when the preference is active; automated tests cover detection and gating.

Implemented transient **Compact Mode** for tab/control heights, strip spacing,
sidebar headings, and status-bar density. It leaves serialized ownership, region
dimensions, and split ratios unchanged.

Implemented **Tear-off/Floating Windows**. Dragging a dock group beyond the
workbench creates a native window, preserving tabs and active selection. Floating
groups and bounds persist, while Dock Back or closing the window re-docks them.

Completed **QML Integration Tests** for dynamic restore and floating-window
lifecycle. Restoring a simpler editor tree now refreshes the editor-tree notify
signal, removing stale split-group components; restored float state creates one
native window and re-docks cleanly.

Completed the **Secondary Side Bar** lifecycle: independent view hosting,
recursive groups, hide/restore, persistence, and whole-group movement into the
editor are covered by model and QML regression tests.

Completed **Panel Position** across bottom, top, left, and right through the QML
position selector. Reflow tests preserve separate width/height and dock-tree state
and round-trip the selected placement.

Completed **Panel Alignment** through the QML selector. Center, justify, left,
and right are verified at the bottom; the control hides and alignment is ignored
when the panel is placed on a side or top.

Completed **Maximize Panel** through the toolbar at all four placements. Tests
verify the editor presentation is restored, panel dimensions and trees are
preserved, and only the transient maximize flag changes while expanded.

Completed **Primary Side-bar Position** through the QML selector. Left/right
reflow keeps the secondary sidebar opposite, preserves widths, and leaves
activity-bar placement independent; the final configuration round-trips.

Implemented the first functional **Explorer** provider. It lists workspace
entries with directories first, supports expand/collapse and refresh, filters
symlinks from traversal, and opens selected files as editor tabs. File-content
rendering and the Source Control provider remain placeholders.

Implemented a workspace **Search** provider with case-insensitive literal text
matching, bounded file/result scans, binary and common generated-directory
exclusion, and file/line results. Selecting a result opens its file and emits an
editor-navigation request with the matching line number.

Implemented read-only **Source Control** status using Git porcelain output.
Modified, added, untracked, renamed, and deleted paths are listed; existing files
open in the editor and refresh updates the list. No staging or commit operations
are exposed.

Implemented a bounded, read-only UTF-8 **Editor Area** for workspace files.
Oversized, binary, missing, or out-of-workspace files show an accessible error;
Search result activation highlights the matching line in the opened file.

Implemented a read-only **Output** panel with timestamps, file-open and Search
navigation events, bounded retention, and Clear. Terminal execution remains out
of scope.

Accessible semantics are covered by Qt interface tests, but real screen-reader
validation is still outstanding. Remaining parity work is the manual accessibility
pass, which requires a real screen reader and remains blocked. Do not mark that
work complete without performing it; confirm with the user before starting any
new roadmap scope.
