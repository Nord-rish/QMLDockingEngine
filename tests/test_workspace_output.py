import unittest

from qml_docking_engine.workspace_output import WorkbenchOutputModel


class WorkbenchOutputModelTests(unittest.TestCase):
    def test_entries_are_timestamped_capped_and_clearable(self):
        output = WorkbenchOutputModel()
        output.MAX_ENTRIES = 3
        for message in ("one", "two", "three", "four"):
            output.appendMessage(message)

        self.assertEqual(output.rowCount(), 3)
        self.assertEqual(
            [output.data(output.index(row, 0), output.MessageRole) for row in range(3)],
            ["two", "three", "four"],
        )
        timestamp = output.data(output.index(0, 0), output.TimestampRole)
        self.assertRegex(timestamp, r"^\d{2}:\d{2}:\d{2}$")
        output.clear()
        self.assertEqual(output.rowCount(), 0)
        output.clear()
        self.assertEqual(output.rowCount(), 0)

    def test_empty_messages_are_ignored_and_long_entries_are_bounded(self):
        output = WorkbenchOutputModel()
        output.appendMessage("  ")
        output.appendMessage("x" * 3000)
        self.assertEqual(output.rowCount(), 1)
        self.assertEqual(len(output.data(output.index(0, 0), output.MessageRole)), 2000)


if __name__ == "__main__":
    unittest.main()
