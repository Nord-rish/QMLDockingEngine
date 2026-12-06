"""Fast smoke test for the repeatable layout performance workload."""

import unittest

from benchmarks.layout_benchmark import run_benchmark


class LayoutPerformanceBaselineTests(unittest.TestCase):
    def test_many_tabs_nested_groups_and_restore_workload(self):
        result = run_benchmark(tab_count=80, nested_group_count=12)
        self.assertEqual(result["tab_count"], 80)
        self.assertEqual(result["nested_group_count"], 12)
        for section in ("tab_layout", "workbench", "nested_layout"):
            for name, value in result[section].items():
                if name.endswith("_ms"):
                    self.assertGreaterEqual(value, 0)
        self.assertEqual(result["tab_layout"]["minimum_size"], [80, 40])
        self.assertGreaterEqual(result["nested_layout"]["minimum_size"][0], 80)
        self.assertGreaterEqual(result["nested_layout"]["minimum_size"][1], 40)


if __name__ == "__main__":
    unittest.main()
