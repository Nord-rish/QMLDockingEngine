"""Run the optional editor workbench example from a source checkout."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qml_docking_engine import main  # noqa: E402


if __name__ == "__main__":
    sys.argv.insert(1, "--workbench")
    raise SystemExit(main())
