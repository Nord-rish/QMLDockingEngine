import os
import unittest
from unittest.mock import patch

from qml_docking_engine.motion import system_prefers_reduced_motion


class ReducedMotionPreferenceTests(unittest.TestCase):
    def test_environment_override_takes_precedence(self):
        with patch.dict(os.environ, {"QMLDOCKINGENGINE_REDUCED_MOTION": "true"}):
            self.assertTrue(system_prefers_reduced_motion())
        with patch.dict(os.environ, {"QMLDOCKINGENGINE_REDUCED_MOTION": "0"}):
            self.assertFalse(system_prefers_reduced_motion())

    def test_unknown_platform_defaults_to_no_motion_override(self):
        with patch.dict(os.environ, {}, clear=True), patch("qml_docking_engine.motion.sys.platform", "freebsd"):
            self.assertFalse(system_prefers_reduced_motion())


if __name__ == "__main__":
    unittest.main()
