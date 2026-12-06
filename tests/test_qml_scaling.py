"""QML smoke coverage across common display scale factors."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


class QmlScaleFactorTests(unittest.TestCase):
    def test_controls_and_splitters_remain_usable_at_scaled_dpi(self):
        root = Path(__file__).resolve().parents[1]
        probe = Path(__file__).with_name("scaling_probe.py")
        for scale in ("1.25", "1.5", "2.0"):
            with self.subTest(scale=scale):
                environment = os.environ.copy()
                environment["QT_QPA_PLATFORM"] = "offscreen"
                environment["QT_SCALE_FACTOR"] = scale
                environment["PYTHONPATH"] = str(root / "src") + os.pathsep + environment.get(
                    "PYTHONPATH", ""
                )
                result = subprocess.run(
                    [sys.executable, str(probe)],
                    cwd=str(root),
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=45,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                measurements = json.loads(result.stdout.strip().splitlines()[-1])
                self.assertAlmostEqual(measurements["devicePixelRatio"], float(scale), places=2)
                self.assertGreaterEqual(measurements["tabHeight"] * float(scale), 48)
                self.assertGreaterEqual(measurements["addButtonWidth"] * float(scale), 48)
                self.assertGreater(measurements["splitterWidth"] * float(scale), 6)
                self.assertGreater(measurements["editorWidth"], 600)


if __name__ == "__main__":
    unittest.main()
