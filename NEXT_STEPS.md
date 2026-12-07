# Development handoff

## Project boundary

QMLDockingEngine is a reusable docking and panel-tab engine with a minimal demo
shell. Dock contents are host-provided. Do not expand the demo into Explorer,
Search, Source Control, code editing, terminal, or other VS Code product features.

## Current state

The engine has a UI-independent recursive layout model and a Qt Quick workbench
for generic editor/sidebar/panel groups. It supports tab selection, close,
reorder, grouping, splitting, cross-region moves, constrained resizing, panel
placement/alignment/maximize, keyboard docking, floating groups, and versioned,
JSON-serializable layout snapshots. Panel tab lifecycle uses the same generic
dock item/group behavior as the other regions; storage is host-owned.

The five workspace/editor content commits were reverted. Revert commits preserve
the original history; the content modules, QML providers, and their tests are
removed.

Cleanup point 1 is complete: the Activity Bar and fixed view catalog/order UI
are removed, default dock-item labels are generic, and schema 14 discards the
legacy shell fields while normalizing the former default placeholders.

Cleanup point 2 is complete: Preview Tabs are removed; Centered Editor remains
off by default and Split Within is limited to host items that opt into
`supports_split`. Core/workbench persistence schemas are now 7/15.

Cleanup point 3 is complete: Focus/Zen mode, the Full Screen toggle, and Status
Bar chrome were removed from the demo shell; window modes and status chrome are
left to the embedding application.

Cleanup point 6 is complete: `WorkbenchFeatures` defaults the center,
left, right, and panel flags off; side/panel areas depend on the center editor.
The demo explicitly enables all four. Disabled-region QML controls and model
operations are gated, and feature flags remain host configuration rather than
persisted layout state.

Cleanup point 4 is complete: `DockingPresentation` keeps regular/compact
component metrics and reduced-motion preference outside `WorkbenchModel` and
layout persistence. Host metric overrides follow regular-to-compact fallback;
library defaults apply when a host does not override a metric.

Cleanup point 5 is complete: `serializeLayout()` provides a portable JSON
snapshot and `restoreLayout()` validates/restores it. The library/demo no longer
chooses QSettings, workspace/user scope, automatic saves, or named-preset policy.

Cleanup point 7 is complete: external URI-list drops are forwarded unchanged
with their destination region/group through `externalDropReceived`; the host
owns payload interpretation.

Latest verification on Windows: `$env:PYTHONPATH='src'; .\.venv\Scripts\python.exe -m unittest discover -s tests -q` passes 186 tests. The same virtual environment's `python -m compileall -q src tests benchmarks` also passes. The QML tests use the offscreen Qt platform and may print harmless `propagateSizeHints` notices.

## Docking coverage

- Recursive split/group model, validation, size constraints, and nested splitter
  persistence.
- Pointer and keyboard docking, tab reorder/select/close, cross-region moves,
  floating groups, and rejection/cancel behavior.
- Panel placement, alignment, maximize/restore, splitter sizing, and generic
  panel-tab selection/reorder/group lifecycle.
- Panel tabs keep active selection through Close Others, close fallback,
  panel-to-editor group moves, and serialization; QML tests cover the actual tab
  click and context-menu path.
- Host-owned storage of portable snapshots, schema migrations, and atomic
  rejection of corrupt state.
- Automated accessibility-interface, keyboard-focus, and scaling checks.
- Horizontal and vertical tab overflow scrolling, selection menus, and active-tab reveal.

## Remaining work

The only tracked incomplete acceptance item is real screen-reader validation;
automated Qt accessibility tests do not replace that manual check. Do not start
another cleanup item without confirmation.

The panel-tab audit is complete. No new docking slice is pre-authorized; confirm
the scope before starting additional work.

Real screen-reader testing remains outstanding and must not be marked complete
until it can be performed with a screen reader.
