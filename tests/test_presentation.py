import unittest

from qml_docking_engine.presentation import DockingPresentation
from qml_docking_engine.workbench import WorkbenchModel


class DockingPresentationTests(unittest.TestCase):
    def test_library_defaults_are_density_specific(self):
        presentation = DockingPresentation()
        self.assertEqual(presentation.density, "regular")
        self.assertFalse(presentation.compactMode)
        self.assertEqual(presentation.metrics["tabStripHeight"], 38)

        presentation.setDensity("compact")
        self.assertTrue(presentation.compactMode)
        self.assertEqual(presentation.metrics["tabStripHeight"], 30)
        self.assertEqual(presentation.metrics["tabButtonHeight"], 28)

    def test_regular_override_is_compact_fallback_per_metric(self):
        presentation = DockingPresentation(metrics={
            "tabStripHeight": {"regular": 42},
            "toolbarSpacing": {"regular": 9},
        })
        self.assertEqual(presentation.metrics["tabStripHeight"], 42)
        self.assertEqual(presentation.metrics["toolbarSpacing"], 9)

        presentation.setDensity("compact")
        self.assertEqual(presentation.metrics["tabStripHeight"], 42)
        self.assertEqual(presentation.metrics["toolbarSpacing"], 9)
        self.assertEqual(presentation.metrics["contentCardSpacing"], 8)

    def test_compact_only_override_leaves_regular_default_unchanged(self):
        presentation = DockingPresentation(metrics={
            "tabStripHeight": {"compact": 27},
        })
        self.assertEqual(presentation.metrics["tabStripHeight"], 38)
        presentation.setDensity("compact")
        self.assertEqual(presentation.metrics["tabStripHeight"], 27)

    def test_explicit_density_overrides_and_reduced_motion_are_host_state(self):
        presentation = DockingPresentation(
            metrics={"tabStripHeight": {"regular": 42, "compact": 27}},
            reduced_motion=True,
        )
        self.assertTrue(presentation.reducedMotion)
        presentation.setDensity("compact")
        self.assertEqual(presentation.metrics["tabStripHeight"], 27)
        presentation.setReducedMotion(False)
        self.assertFalse(presentation.reducedMotion)

        workbench = WorkbenchModel()
        self.assertFalse(hasattr(workbench, "compactMode"))
        self.assertFalse(hasattr(workbench, "setCompactMode"))

    def test_invalid_metric_overrides_are_rejected(self):
        with self.assertRaises(ValueError):
            DockingPresentation(metrics={"unknownMetric": {"regular": 10}})
        with self.assertRaises(ValueError):
            DockingPresentation(metrics={"tabStripHeight": {"wide": 10}})
        with self.assertRaises(ValueError):
            DockingPresentation(metrics={"tabStripHeight": {"compact": float("inf")}})


if __name__ == "__main__":
    unittest.main()
