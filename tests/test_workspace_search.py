import tempfile
import unittest
from pathlib import Path

from qml_docking_engine.workspace_search import WorkspaceSearchModel


class WorkspaceSearchModelTests(unittest.TestCase):
    def test_literal_case_insensitive_search_reports_relative_paths_and_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "src"
            source.mkdir()
            (root / "notes.txt").write_text("Needle at root\n", encoding="utf-8")
            (source / "app.py").write_text(
                "first\nneedle appears here\nlast\n", encoding="utf-8"
            )
            model = WorkspaceSearchModel(str(root))

            self.assertEqual(model.search("NEEDLE"), 2)
            self.assertEqual(model.status, "2 matches")
            self.assertEqual(
                [model.data(model.index(row, 0), model.RelativePathRole)
                 for row in range(model.rowCount())],
                ["notes.txt", "src/app.py"],
            )
            self.assertEqual(model.data(model.index(1, 0), model.LineNumberRole), 2)
            self.assertEqual(model.data(model.index(1, 0), model.LineTextRole), "needle appears here")

            self.assertEqual(model.search("absent"), 0)
            self.assertEqual(model.status, "0 matches")
            self.assertEqual(model.search("  "), 0)
            self.assertEqual(model.status, "Enter a search term.")

    def test_search_skips_binary_files_and_ignored_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("needle hidden\n", encoding="utf-8")
            (root / "visible.txt").write_text("needle visible\n", encoding="utf-8")
            (root / "image.bin").write_bytes(b"needle\x00binary")
            model = WorkspaceSearchModel(str(root))

            self.assertEqual(model.search("needle"), 1)
            self.assertEqual(model.data(model.index(0, 0), model.RelativePathRole), "visible.txt")

    def test_invalid_workspace_and_result_limit_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = WorkspaceSearchModel(str(root / "missing"))
            self.assertEqual(model.search("needle"), 0)
            self.assertTrue(model.errorMessage)

            model.setWorkspace(str(root))
            model.MAX_RESULTS = 2
            for index in range(3):
                (root / "{}.txt".format(index)).write_text("needle\n", encoding="utf-8")
            self.assertEqual(model.search("needle"), 2)
            self.assertEqual(model.status, "2 matches (limit reached)")


if __name__ == "__main__":
    unittest.main()
