"""Workspace-scoped persistence regression tests."""

import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QSettings

from qml_docking_engine.persistence import (
    USER_LAYOUT_KEY,
    layout_settings_key,
    load_layout,
    preset_settings_key,
    restore_layout,
    save_layout,
)
from qml_docking_engine.presets import LayoutPresetStore

try:
    from .workbench_test_support import full_workbench
except ImportError:
    from workbench_test_support import full_workbench


class WorkbenchPersistenceTests(unittest.TestCase):
    def test_workspace_layouts_are_isolated_and_user_default_is_legacy_compatible(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            workspace_a = str(Path(directory) / "workspace-a")
            workspace_b = str(Path(directory) / "workspace-b")

            first = full_workbench()
            first.setPanelPosition("left")
            second = full_workbench()
            second.setPanelPosition("right")
            user_default = full_workbench()
            user_default.setPanelPosition("top")

            save_layout(settings, first.serializeLayout(), workspace_a)
            save_layout(settings, second.serializeLayout(), workspace_b)
            save_layout(settings, user_default.serializeLayout())

            self.assertNotEqual(layout_settings_key(workspace_a), layout_settings_key(workspace_b))
            self.assertEqual(layout_settings_key(), USER_LAYOUT_KEY)
            self.assertEqual(layout_settings_key(""), USER_LAYOUT_KEY)
            self.assertEqual(load_layout(settings, workspace_a), first.serializeLayout())
            self.assertEqual(load_layout(settings, workspace_b), second.serializeLayout())
            self.assertEqual(load_layout(settings), user_default.serializeLayout())

            restored_a = full_workbench()
            restored_b = full_workbench()
            restored_user = full_workbench()
            self.assertTrue(restored_a.restoreLayout(load_layout(settings, workspace_a)))
            self.assertTrue(restored_b.restoreLayout(load_layout(settings, workspace_b)))
            self.assertTrue(restored_user.restoreLayout(load_layout(settings)))
            self.assertEqual(restored_a.panelPosition, "left")
            self.assertEqual(restored_b.panelPosition, "right")
            self.assertEqual(restored_user.panelPosition, "top")

    def test_corrupt_workspace_state_keeps_default_workbench_available(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            workspace = str(Path(directory) / "broken-workspace")
            settings.setValue(layout_settings_key(workspace), "not valid json")
            settings.sync()

            workbench = full_workbench()
            default_state = workbench.serializeLayout()
            self.assertFalse(restore_layout(settings, workbench, workspace))
            self.assertEqual(workbench.serializeLayout(), default_state)

    def test_named_presets_are_validated_and_workspace_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = QSettings(str(Path(directory) / "settings.ini"), QSettings.Format.IniFormat)
            workspace_a = str(Path(directory) / "workspace-a")
            workspace_b = str(Path(directory) / "workspace-b")
            presets_a = LayoutPresetStore(settings, workspace_a)
            presets_b = LayoutPresetStore(settings, workspace_b)

            layout_a = full_workbench()
            layout_a.setPanelPosition("left")
            self.assertTrue(presets_a.savePreset("Studio", layout_a.serializeLayout()))
            self.assertFalse(presets_a.savePreset(" studio ", layout_a.serializeLayout()))
            self.assertFalse(presets_a.savePreset("", layout_a.serializeLayout()))
            self.assertFalse(presets_a.savePreset("Invalid", "not json"))
            self.assertEqual(presets_a.loadPreset("Studio"), layout_a.serializeLayout())
            self.assertEqual(presets_b.loadPreset("Studio"), "")
            self.assertEqual(load_layout(settings, workspace_a), "")
            self.assertNotEqual(preset_settings_key(workspace_a), preset_settings_key(workspace_b))

            restored = full_workbench()
            self.assertTrue(restored.restoreLayout(presets_a.loadPreset("Studio")))
            self.assertEqual(restored.panelPosition, "left")
            self.assertTrue(presets_a.deletePreset("Studio"))
            self.assertFalse(presets_a.deletePreset("Studio"))
            self.assertEqual(presets_a.presetsJson, "[]")


if __name__ == "__main__":
    unittest.main()
