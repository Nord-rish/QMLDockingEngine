"""Best-effort system reduced-motion preference detection."""

import ctypes
import os
import subprocess
import sys


def system_prefers_reduced_motion() -> bool:
    """Detect the platform motion preference, with an explicit env override."""
    override = os.environ.get("QMLDOCKINGENGINE_REDUCED_MOTION", "").strip().lower()
    if override in ("1", "true", "yes", "on"):
        return True
    if override in ("0", "false", "no", "off"):
        return False

    if sys.platform == "win32":
        try:
            animations_enabled = ctypes.c_int()
            result = ctypes.windll.user32.SystemParametersInfoW(
                0x1042, 0, ctypes.byref(animations_enabled), 0
            )
            return bool(result) and not bool(animations_enabled.value)
        except (AttributeError, OSError):
            return False

    command = None
    if sys.platform == "darwin":
        command = ["defaults", "read", "-g", "AppleReduceMotion"]
    elif sys.platform.startswith("linux"):
        command = ["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"]
    if command is None:
        return False

    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=0.25,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if result.returncode != 0:
        return False
    value = result.stdout.strip().lower()
    if sys.platform == "darwin":
        return value in ("1", "true", "yes")
    return value in ("false", "0", "no")
