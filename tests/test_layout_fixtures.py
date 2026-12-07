"""Round-trip representative persisted workbench layouts."""

import json
import unittest

try:
    from .layout_fixtures import (
        default_layout_fixture,
        nested_multi_region_layout_fixture,
        restored_layout_fixture,
    )
except ImportError:
    from layout_fixtures import (
        default_layout_fixture,
        nested_multi_region_layout_fixture,
        restored_layout_fixture,
    )
from qml_docking_engine.model import SplitNode

try:
    from .workbench_test_support import full_workbench
except ImportError:
    from workbench_test_support import full_workbench


class WorkbenchLayoutFixtureTests(unittest.TestCase):
    def test_default_nested_and_restored_fixtures_round_trip(self):
        fixtures = {
            "default": default_layout_fixture,
            "nested_multi_region": nested_multi_region_layout_fixture,
            "restored": restored_layout_fixture,
        }
        for name, build_fixture in fixtures.items():
            with self.subTest(fixture=name):
                serialized = build_fixture()
                expected = json.loads(serialized)
                workbench = full_workbench()

                self.assertTrue(workbench.restoreLayout(serialized))
                workbench._workbench_layout.validate()
                for layout in workbench._layouts.values():
                    layout.validate()
                self.assertEqual(json.loads(workbench.serializeLayout()), expected)

    def test_default_fixture_has_the_seeded_region_contents(self):
        state = json.loads(default_layout_fixture())
        regions = state["regions"]
        self.assertEqual(regions["sidebar"]["root"]["items"], ["explorer", "search", "source-control"])
        self.assertEqual(regions["editor"]["root"]["items"], ["welcome", "readme"])
        self.assertEqual(regions["panel"]["root"]["items"], ["terminal", "output", "problems"])
        self.assertEqual(
            [child.get("region", "center") for child in state["layout_tree"]["root"]["children"]],
            ["sidebar", "center", "secondary"],
        )

    def test_nested_fixture_covers_region_splits_and_secondary_sidebar(self):
        workbench = full_workbench()
        self.assertTrue(workbench.restoreLayout(nested_multi_region_layout_fixture()))

        self.assertIsInstance(workbench._layouts["editor"].root, SplitNode)
        self.assertIsInstance(workbench._layouts["sidebar"].root, SplitNode)
        self.assertIsInstance(workbench._layouts["panel"].root, SplitNode)
        self.assertTrue(workbench.secondaryVisible)
        self.assertIn("secondary-tab", workbench._layouts["secondary"].items)
        self.assertEqual(workbench.sidebarPosition, "right")
        self.assertEqual(workbench.panelPosition, "top")
        self.assertEqual(workbench._layouts["editor"].root.id, "editor-split")
        for actual, expected in zip(workbench._layouts["editor"].root.sizes, [0.58, 0.42]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(workbench._layouts["sidebar"].root.id, "sidebar-split")
        for actual, expected in zip(workbench._layouts["sidebar"].root.sizes, [0.62, 0.38]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(workbench._layouts["panel"].root.id, "panel-split")
        for actual, expected in zip(workbench._layouts["panel"].root.sizes, [0.7, 0.3]):
            self.assertAlmostEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
