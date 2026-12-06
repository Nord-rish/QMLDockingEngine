import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import Qt, QUrl

from qml_docking_engine.workspace_explorer import WorkspaceExplorerModel


class WorkspaceExplorerModelTests(unittest.TestCase):
    def test_workspace_rows_are_sorted_and_directories_expand_and_collapse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "src"
            folder.mkdir()
            nested = folder / "nested"
            nested.mkdir()
            (root / "README.md").write_text("readme", encoding="utf-8")
            (folder / "main.py").write_text("main", encoding="utf-8")
            (nested / "detail.txt").write_text("detail", encoding="utf-8")

            model = WorkspaceExplorerModel(str(root))

            self.assertEqual(model.rootPath, str(root.resolve()))
            self.assertEqual(model.errorMessage, "")
            self.assertEqual(
                [model.data(model.index(row, 0), model.NameRole) for row in range(model.rowCount())],
                ["src", "README.md"],
            )
            self.assertTrue(model.data(model.index(0, 0), model.DirectoryRole))
            self.assertFalse(model.data(model.index(1, 0), model.DirectoryRole))

            file_url = model.data(model.index(1, 0), model.FileUrlRole)
            self.assertEqual(Path(QUrl(file_url).toLocalFile()), (root / "README.md").resolve())
            self.assertTrue(model.toggle(0))
            self.assertEqual(model.rowCount(), 4)
            self.assertEqual(model.data(model.index(1, 0), model.RelativePathRole), "src/nested")
            self.assertEqual(model.data(model.index(2, 0), model.RelativePathRole), "src/main.py")
            self.assertEqual(model.data(model.index(3, 0), model.RelativePathRole), "README.md")

            self.assertTrue(model.toggle(1))
            self.assertEqual(model.rowCount(), 5)
            self.assertEqual(model.data(model.index(2, 0), model.RelativePathRole), "src/nested/detail.txt")
            self.assertTrue(model.toggle(1))
            self.assertEqual(model.rowCount(), 4)
            self.assertEqual(model.data(model.index(1, 0), model.RelativePathRole), "src/nested")
            self.assertEqual(model.data(model.index(2, 0), model.RelativePathRole), "src/main.py")
            self.assertFalse(model.toggle(2))

    def test_refresh_and_invalid_workspace_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = WorkspaceExplorerModel(str(root))
            (root / "new.txt").write_text("new", encoding="utf-8")
            model.refresh()
            self.assertEqual(model.rowCount(), 1)
            self.assertEqual(model.data(model.index(0, 0), Qt.ItemDataRole.DisplayRole), "new.txt")

            model.setWorkspace(str(root / "missing"))
            self.assertEqual(model.rootPath, "")
            self.assertEqual(model.rowCount(), 0)
            self.assertTrue(model.errorMessage)


if __name__ == "__main__":
    unittest.main()
