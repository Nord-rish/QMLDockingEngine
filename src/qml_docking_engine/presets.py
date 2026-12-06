"""Workspace-scoped named workbench layout presets."""

import json

from PySide6.QtCore import QObject, Property, Signal, Slot

from .persistence import preset_settings_key
from .workbench import WorkbenchModel


class LayoutPresetStore(QObject):
    """Store validated layout snapshots independently from startup state."""

    presetsChanged = Signal()

    def __init__(self, settings, workspace=None, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._key = preset_settings_key(workspace)

    @Property(str, notify=presetsChanged)
    def presetsJson(self) -> str:
        return json.dumps([{"name": row["name"]} for row in self._read()], sort_keys=True)

    @Slot(str, str, result=bool)
    def savePreset(self, name: str, serialized_layout: str) -> bool:
        if not isinstance(name, str):
            return False
        name = name.strip()
        if not name or len(name) > 64 or not self._valid_layout(serialized_layout):
            return False
        presets = self._read()
        folded_name = name.casefold()
        if any(row["name"].casefold() == folded_name for row in presets):
            return False
        presets.append({"name": name, "layout": serialized_layout})
        self._write(presets)
        return True

    @Slot(str, result=str)
    def loadPreset(self, name: str) -> str:
        if not isinstance(name, str):
            return ""
        for row in self._read():
            if row["name"] == name:
                return row["layout"]
        return ""

    @Slot(str, result=bool)
    def deletePreset(self, name: str) -> bool:
        if not isinstance(name, str):
            return False
        presets = self._read()
        remaining = [row for row in presets if row["name"] != name]
        if len(remaining) == len(presets):
            return False
        self._write(remaining)
        return True

    def _read(self):
        serialized = self._settings.value(self._key, "", type=str)
        if not serialized:
            return []
        try:
            payload = json.loads(serialized)
            if not isinstance(payload, list):
                return []
            presets = []
            names = set()
            for row in payload:
                if not isinstance(row, dict) or set(row) != {"name", "layout"}:
                    return []
                name = row["name"]
                layout = row["layout"]
                if (
                    not isinstance(name, str)
                    or not name
                    or len(name) > 64
                    or name != name.strip()
                    or name.casefold() in names
                    or not self._valid_layout(layout)
                ):
                    return []
                names.add(name.casefold())
                presets.append({"name": name, "layout": layout})
            return presets
        except (TypeError, ValueError):
            return []

    def _write(self, presets) -> None:
        self._settings.setValue(self._key, json.dumps(presets, sort_keys=True))
        self._settings.sync()
        self.presetsChanged.emit()

    @staticmethod
    def _valid_layout(serialized_layout) -> bool:
        if not isinstance(serialized_layout, str):
            return False
        return WorkbenchModel().restoreLayout(serialized_layout)
