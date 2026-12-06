# Development handoff

## Current state

The initial single-window workbench is implemented with a UI-independent
`DockLayout`, model-backed tabs, recursive editor/sidebar/panel groups,
four-edge splitting, constrained splitters and docking, cross-region moves,
panel position/alignment/maximize controls, a secondary sidebar, activity bar,
status bar, keyboard focus/move/split commands, and QSettings persistence.
Pinned and preview editor tabs are also implemented and serialized.

Latest verification: `PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v`
passes all 55 tests; `python -m compileall -q src tests` also passes. The QML
tests use the offscreen Qt platform and may print harmless `propagateSizeHints`
notices.

## Next proposed step — not started

Implement **Close Others** and **Close Group** actions, preserving pinned tabs
where appropriate, and cover them with model and headless QML tests. Wait for
the user to confirm before starting this or any subsequent step.
