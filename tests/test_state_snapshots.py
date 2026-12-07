"""The engine emits portable state snapshots; storage belongs to the host."""

import json
import unittest

try:
    from .workbench_test_support import full_workbench
except ImportError:
    from workbench_test_support import full_workbench


class WorkbenchStateSnapshotTests(unittest.TestCase):
    def test_snapshot_is_portable_json_the_host_can_store_and_restore(self):
        source = full_workbench()
        source.setPanelPosition("left")
        source.setRegionVisible("secondary", True)
        snapshot = source.serializeLayout()

        self.assertIsInstance(snapshot, str)
        self.assertEqual(json.loads(snapshot)["version"], 15)

        # This JSON wrapper stands in for any host-chosen storage format/backend.
        host_record = json.dumps({"docking_state": snapshot})
        state_to_restore = json.loads(host_record)["docking_state"]
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(state_to_restore))
        self.assertEqual(restored.serializeLayout(), snapshot)

    def test_invalid_snapshot_is_rejected_without_changing_current_state(self):
        workbench = full_workbench()
        before = workbench.serializeLayout()
        self.assertFalse(workbench.restoreLayout("not JSON"))
        self.assertEqual(workbench.serializeLayout(), before)


if __name__ == "__main__":
    unittest.main()
