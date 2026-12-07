# Docking Engine Scope Cleanup

## Boundary

QMLDockingEngine is a generic docking/layout engine with a small demonstration
shell. Host applications provide dock-item content and product navigation. This
list ranks current capabilities by how far they sit from the engine's core; it
is a scope guide, not authorization to start every item.

## Ranked cleanup points

| # | Current feature area | Why it is outside/at the edge of docking | Cleanup direction | State |
| --- | --- | --- | --- | --- |
| 1 | Activity Bar, built-in view catalog/order manager, IDE-named defaults | Activity Bar and fixed Explorer/Search/Source Control/Outline/Timeline/Extensions identities describe a particular IDE shell. Docking frameworks host caller-supplied items instead. | Remove the Activity Bar and fixed catalog/order workflow; use neutral generic demo dock items. Keep generic tab creation, item descriptors, docking targets, and host-supplied items. Migrate old saved activity/catalog fields safely. | Done |
| 2 | Editor/document semantics: centered editor, preview tabs, split-within-an-item | Centering and in-item panes affect content presentation, while preview-tab replacement is document/editor policy rather than dock-group lifecycle. | Keep Centered Editor as an opt-in presentation behavior and Split Within as an opt-in `DockItem` capability; remove Preview Tabs. Preserve generic pinned tabs and group/tab operations. | Done |
| 3 | Workbench modes and chrome: Focus/Zen, full screen, status bar | Window modes and status-bar chrome belong to an embedding application, not the dock tree. | Remove from the demo; let the embedding application own window mode and chrome policy. | Done |
| 4 | Presentation preferences: compact density and reduced-motion policy | These are style/platform preferences, not dock-tree or layout state. | Keep density metrics and reduced-motion preference in host-supplied presentation configuration, not `WorkbenchModel`; provide library defaults and regular-to-compact fallback. Keep the demo toggle as an example; avoid expanding this into a broader theming roadmap. | Done |
| 5 | Persistence policy: workspace/user QSettings selection and preset UI | Layout serialization is core; deciding storage scope, workspace identity, and preset UX is host policy. | Provide a portable, versioned layout snapshot and restore/validation API. Do not select storage, workspace scope, automatic-save policy, or preset management in the library/demo. | Done |
| 6 | Host-configurable region availability | Requiring every editor and outer region makes hosts adopt a fixed workbench layout. | Add independent, default-off flags for the center editor, left area, right area, and panel area. Side/panel areas depend on the center editor; the demo explicitly opts into its full layout. Keep feature flags out of persisted layout state. | Done |
| 7 | File-URL interpretation on external drops | Drop targeting is docking behavior; turning a local URL into an opened file item is host integration. | Keep generic URI-list drop targeting and forward the payload with its destination to the host; do not inspect paths or create file items. | Done |

## Research notes

- [Qt `QDockWidget`](https://doc.qt.io/qt-6/qdockwidget.html) wraps
  application-provided content and provides movable/closable/floatable behavior,
  allowed areas, and visibility/floating state.
- [Qt `QMainWindow`](https://doc.qt.io/qt-6/qmainwindow.html) supplies the
  central widget plus dock areas, tabification, nesting, split operations,
  toolbar/status-bar chrome, and `saveState`/`restoreState`.
- [Qt Advanced Docking System](https://github.com/githubuser0xffff/Qt-Advanced-Docking-System)
  focuses on nested dock areas, floating/group dragging, auto-hide, cancelable
  docking, tabs, and layout perspectives; examples attach app-created widgets.
- [KDDockWidgets](https://kdab.github.io/KDDockWidgets/) describes itself as a
  customizable docking framework (including QtQuick/QML) with tab/group,
  floating, constraints, layout persistence, and customizable dock chrome.

Point 1 is complete: the Activity Bar, fixed catalog/order state, and product-
named initial tab labels are gone. Stable internal IDs remain to preserve saved
layout references; old default and catalog-placeholder labels are normalized
during migration and obsolete shell fields are discarded.

Point 2 is complete: preview-tab replacement/promotion was removed. Centered
Editor remains off by default, and in-item splitting remains available only for
items that opt in with `supports_split` and a host navigation handler.

Point 3 is complete: the demo no longer provides Focus/Zen mode, a full-screen
toggle, or a status bar. Those remain the host application's responsibility.

Region availability is host configuration: `WorkbenchFeatures` independently
gates the center editor, left area, right area, and panel area. Flags default to
off, side/panel areas depend on the center editor, and the demo explicitly opts
into its full layout. Feature flags are not stored in layout persistence.
This completes cleanup point 6.

Point 4 is complete: `DockingPresentation` owns density and reduced-motion
preferences independently of `WorkbenchModel` and persisted layouts. Hosts may
override regular/compact component metrics; omitted metrics use library defaults,
and a regular-only override is shared by compact density.

Point 5 is complete: `WorkbenchModel` exposes a versioned JSON snapshot through
`serializeLayout()` and validates it through `restoreLayout()`. The engine and
demo do not choose a storage backend, workspace identity, automatic-save policy,
or preset UI; hosts own those decisions.

Point 7 is complete: external URI-list drops are routed to an enabled region and
group through `externalDropReceived`. The payload is forwarded unchanged; the
engine does not inspect local paths or create file-backed dock items.

The common product boundary is dock-item/layout mechanics versus host-provided
content and application navigation. These references are behavioral research;
QMLDockingEngine remains its own implementation.
