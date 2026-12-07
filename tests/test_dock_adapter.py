import json
import unittest

from qml_docking_engine import DockItem, DockLayout, DockLayoutAdapter


class DockLayoutAdapterTests(unittest.TestCase):
    def make_layout(self):
        layout = DockLayout()
        for item_id in ("files", "notes", "details"):
            layout.add_item(DockItem(item_id, item_id.title(), min_width=80, min_height=50), "main")
        layout.split_group("main", "details", "details-group", orientation="horizontal")
        return layout

    def test_select_and_reorder_update_serialized_tree(self):
        layout = self.make_layout()
        adapter = DockLayoutAdapter(layout)

        self.assertTrue(adapter.selectItem("main", "files"))
        self.assertTrue(adapter.moveItem("notes", "main", 0))

        group = layout._find_group("main")
        self.assertEqual(group.items, ["notes", "files"])
        self.assertEqual(group.active_item, "notes")
        self.assertEqual(json.loads(adapter.layoutJson)["root"]["type"], "split")

    def test_external_tab_can_be_split_adjacent_to_target_group(self):
        layout = self.make_layout()
        adapter = DockLayoutAdapter(layout)

        self.assertTrue(adapter.splitItem("files", "details-group", "vertical", False))
        layout.validate()
        self.assertEqual(layout._find_group("main").items, ["notes"])
        self.assertEqual(layout._find_group("details-group").items, ["details"])
        split_group_ids = [
            node_id for node_id in self._node_ids(layout.root)
            if node_id.startswith("dock-group-")
        ]
        self.assertEqual(len(split_group_ids), 1)
        self.assertEqual(layout._find_group(split_group_ids[0]).items, ["files"])

    def test_failed_split_rolls_back_prior_move(self):
        layout = self.make_layout()
        adapter = DockLayoutAdapter(layout)
        before = layout.to_json()

        self.assertFalse(adapter.splitItem("files", "details-group", "diagonal", False))
        self.assertEqual(adapter.layoutJson, before)
        self.assertEqual(layout.to_json(), before)

    def test_resize_split_persists_ratios_and_minimums(self):
        layout = self.make_layout()
        adapter = DockLayoutAdapter(layout)
        split_id = layout.root.id

        self.assertEqual(adapter.minimumSize(split_id), [160.0, 50.0])
        self.assertTrue(adapter.resizeSplit(split_id, [300.0, 700.0], 1000.0))
        self.assertEqual(layout.root.sizes, [0.3, 0.7])

    @staticmethod
    def _node_ids(node):
        if hasattr(node, "children"):
            for child in node.children:
                yield from DockLayoutAdapterTests._node_ids(child)
        yield node.id


if __name__ == "__main__":
    unittest.main()
