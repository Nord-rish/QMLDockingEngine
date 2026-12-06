import json
import tempfile
import unittest
from pathlib import Path

from qml_docking_engine.workspace_files import WorkspaceFileContentProvider


class WorkspaceFileContentProviderTests(unittest.TestCase):
    def test_reads_utf8_text_and_rejects_files_outside_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "workspace"
            root.mkdir()
            file_path = root / "notes.txt"
            file_path.write_bytes(b"first\nsecond\n")
            outside = Path(directory) / "outside.txt"
            outside.write_text("not in workspace", encoding="utf-8")
            provider = WorkspaceFileContentProvider(str(root))

            self.assertEqual(
                json.loads(provider.readFile(str(file_path))),
                {"text": "first\nsecond\n", "error": ""},
            )
            outside_result = json.loads(provider.readFile(str(outside)))
            self.assertEqual(outside_result["text"], "")
            self.assertIn("outside the workspace", outside_result["error"])

    def test_binary_large_invalid_and_unavailable_files_return_messages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "binary.dat"
            binary.write_bytes(b"data\x00more")
            large = root / "large.txt"
            large.write_bytes(b"x" * (WorkspaceFileContentProvider.MAX_FILE_BYTES + 1))
            invalid = root / "invalid.txt"
            invalid.write_bytes(b"\xff\xfe")
            provider = WorkspaceFileContentProvider(str(root))

            for path, message in (
                (binary, "Binary files"),
                (large, "larger than the 2 MiB"),
                (invalid, "valid UTF-8"),
                (root / "missing.txt", "no longer available"),
            ):
                with self.subTest(path=path.name):
                    result = json.loads(provider.readFile(str(path)))
                    self.assertEqual(result["text"], "")
                    self.assertIn(message, result["error"])


if __name__ == "__main__":
    unittest.main()
