import subprocess
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QUrl

from qml_docking_engine.workspace_git import WorkspaceGitStatusModel


class WorkspaceGitStatusModelTests(unittest.TestCase):
    @staticmethod
    def _git(root, *arguments):
        return subprocess.run(
            ["git", "-C", str(root), *arguments],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )

    def _repository(self, root):
        self._git(root, "init", "--quiet")
        (root / "modified.txt").write_text("before\n", encoding="utf-8")
        (root / "deleted.txt").write_text("remove me\n", encoding="utf-8")
        (root / "renamed.txt").write_text("rename me\n", encoding="utf-8")
        self._git(root, "add", "modified.txt", "deleted.txt", "renamed.txt")
        self._git(
            root, "-c", "user.name=Workbench Tests", "-c",
            "user.email=tests@example.invalid", "commit", "--quiet", "-m", "initial",
        )

    def test_porcelain_status_handles_modified_untracked_deleted_and_spaces(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._repository(root)
            (root / "modified.txt").write_text("after\n", encoding="utf-8")
            (root / "deleted.txt").unlink()
            self._git(root, "mv", "renamed.txt", "renamed new.txt")
            (root / "new file.txt").write_text("untracked\n", encoding="utf-8")

            model = WorkspaceGitStatusModel(str(root))
            rows = {
                model.data(model.index(row, 0), model.RelativePathRole): row
                for row in range(model.rowCount())
            }
            self.assertEqual(
                set(rows), {"deleted.txt", "modified.txt", "new file.txt", "renamed new.txt"}
            )
            self.assertEqual(model.status, "4 changed files")

            modified = model.index(rows["modified.txt"], 0)
            self.assertEqual(model.data(modified, model.SummaryRole), "Modified")
            self.assertTrue(model.data(modified, model.CanOpenRole))
            self.assertEqual(
                Path(QUrl(model.data(modified, model.FileUrlRole)).toLocalFile()),
                root / "modified.txt",
            )
            self.assertEqual(
                model.data(model.index(rows["new file.txt"], 0), model.SummaryRole),
                "Untracked",
            )
            deleted = model.index(rows["deleted.txt"], 0)
            self.assertEqual(model.data(deleted, model.SummaryRole), "Deleted")
            self.assertFalse(model.data(deleted, model.CanOpenRole))
            renamed = model.index(rows["renamed new.txt"], 0)
            self.assertEqual(model.data(renamed, model.SummaryRole), "Renamed")

            (root / "another.txt").write_text("another\n", encoding="utf-8")
            model.refresh()
            self.assertEqual(model.resultCount, 5)

    def test_non_repository_and_missing_workspace_report_status(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = WorkspaceGitStatusModel(str(root))
            self.assertEqual(model.resultCount, 0)
            self.assertIn("not inside a Git repository", model.errorMessage)

            model.setWorkspace(str(root / "missing"))
            self.assertEqual(model.resultCount, 0)
            self.assertIn("unavailable", model.errorMessage)


if __name__ == "__main__":
    unittest.main()
