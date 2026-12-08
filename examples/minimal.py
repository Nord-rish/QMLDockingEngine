"""Run the generic docking example from a source checkout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qml_docking_engine import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
