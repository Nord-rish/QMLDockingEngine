"""QSettings helpers for user-wide and workspace-scoped workbench layouts."""

import hashlib
import os
from pathlib import Path
from typing import Optional


USER_LAYOUT_KEY = "workbench/layout"


def layout_settings_key(workspace: Optional[str] = None) -> str:
    """Return a stable QSettings key, preserving the legacy user-wide key."""
    if workspace is None or not str(workspace).strip():
        return USER_LAYOUT_KEY
    normalized = os.path.normcase(str(Path(workspace).expanduser().resolve()))
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return "workbench/workspaces/{}/layout".format(digest)


def preset_settings_key(workspace: Optional[str] = None) -> str:
    """Return the workspace-scoped named-preset key beside its layout key."""
    layout_key = layout_settings_key(workspace)
    return layout_key.rsplit("/", 1)[0] + "/presets"


def load_layout(settings, workspace: Optional[str] = None) -> str:
    return settings.value(layout_settings_key(workspace), "", type=str)


def restore_layout(settings, workbench, workspace: Optional[str] = None) -> bool:
    """Restore a saved layout if valid; leave the default workbench on failure."""
    serialized = load_layout(settings, workspace)
    if not serialized:
        return False
    return bool(workbench.restoreLayout(serialized))


def save_layout(settings, serialized: str, workspace: Optional[str] = None) -> None:
    settings.setValue(layout_settings_key(workspace), serialized)
    settings.sync()
