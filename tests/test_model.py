import unittest

from qml_docking_engine.model import (
    DockItem,
    DockLayout,
    GroupNode,
    LayoutError,
    LayoutFormatError,
    SplitNode,
)


class DockLayoutTests(unittest.TestCase):
    def setUp(self):
        self.layout = DockLayout()
        self.layout.add_item(DockItem("explorer", "Explorer", 120, 80), "main")
        self.layout.add_item(DockItem("search", "Search", 90, 60), "main")

    def test_tab_operations_keep_active_item_valid(self):
        group = self.layout._find_group("main")
        self.assertEqual(group.items, ["explorer", "search"])
        self.assertEqual(group.active_item, "search")

        self.layout.select_item("main", "explorer")
        self.layout.move_item("explorer", "main", 1)
        self.assertEqual(group.items, ["search", "explorer"])
        self.assertEqual(group.active_item, "explorer")

        removed = self.layout.remove_item("explorer")
        self.assertEqual(removed.title, "Explorer")
        self.assertEqual(group.items, ["search"])
        self.assertEqual(group.active_item, "search")
        self.layout.validate()

    def test_split_move_merge_and_tree_pruning(self):
        split_id = self.layout.split_group("main", "search", "right", "horizontal")
        split = self.layout._find_split(split_id)
        self.assertEqual(split.sizes, [0.5, 0.5])
        self.assertEqual(self.layout._find_group("right").items, ["search"])

        self.layout.move_item("search", "main")
        self.assertEqual(self.layout.root.id, "main")
        self.assertEqual(self.layout._find_group("main").items, ["explorer", "search"])

        self.layout.split_group("main", "search", "right", "vertical")
        self.layout.merge_groups("right", "main", 0)
        self.assertEqual(self.layout.root.id, "main")
        self.assertEqual(self.layout._find_group("main").items, ["search", "explorer"])
        self.layout.validate()

    def test_split_and_resize_obey_minimum_dimensions(self):
        split_id = self.layout.split_group("main", "search", "right")
        self.layout.resize_split(split_id, [0.7, 0.3], extent=300)
        self.assertAlmostEqual(sum(self.layout._find_split(split_id).sizes), 1)
        before = list(self.layout._find_split(split_id).sizes)

        with self.assertRaises(LayoutError):
            self.layout.resize_split(split_id, [0.1, 0.9], extent=300)
        self.assertEqual(self.layout._find_split(split_id).sizes, before)
        self.assertEqual(self.layout.minimum_size(), (210, 80))

    def test_mutation_failures_do_not_partially_change_state(self):
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("search", "Duplicate"), "main")
        with self.assertRaises(LayoutError):
            self.layout.split_group("main", "missing", "new")
        with self.assertRaises(LayoutError):
            self.layout.move_item("explorer", "main", 2)
        self.assertEqual(self.layout.to_json(), before)

    def test_validation_rejects_duplicate_tree_nodes_and_bad_splits(self):
        shared = GroupNode(id="shared")
        invalid = DockLayout.__new__(DockLayout)
        invalid.items = {}
        invalid.root = SplitNode(id="split", children=[shared, shared], sizes=[0.5, 0.5])
        with self.assertRaises(LayoutError):
            invalid.validate()

        invalid.root = SplitNode(
            id="split",
            children=[GroupNode(id="a", items=["x"], active_item="x"), GroupNode(id="b")],
            sizes=[0.5, 0.5],
        )
        invalid.items = {"x": DockItem("x", "X")}
        with self.assertRaises(LayoutError):
            invalid.validate()

        invalid.root = SplitNode(id="split", children=[GroupNode(id="a"), GroupNode(id="b")], sizes=[0.2, 0.2])
        with self.assertRaises(LayoutError):
            invalid.validate()

    def test_json_round_trip_and_default_recovery(self):
        self.layout.items["explorer"].metadata = {"kind": "view", "flags": [1, True]}
        self.layout.split_group("main", "search", "right", "vertical", before=True)
        restored = DockLayout.from_json(self.layout.to_json())
        self.assertEqual(restored.to_dict(), self.layout.to_dict())
        self.assertEqual(restored.minimum_size(), self.layout.minimum_size())

        with self.assertRaises(LayoutFormatError):
            DockLayout.from_json('{"version":99}')
        recovered = DockLayout.from_json_or_default("not json")
        self.assertEqual(recovered.root.id, "main")
        self.assertEqual(recovered.items, {})

    def test_deserializer_rejects_unknown_item_reference(self):
        data = self.layout.to_dict()
        data["root"]["items"].append("orphan")
        data["root"]["active_item"] = "orphan"
        with self.assertRaises(LayoutError):
            DockLayout.from_dict(data)

    def test_non_json_metadata_is_reported(self):
        self.layout.items["explorer"].metadata = {"not-json": object()}
        with self.assertRaises(LayoutError):
            self.layout.to_json()

    def test_pinned_prefix_preview_replacement_promotion_and_serialization(self):
        self.layout.set_pinned("search")
        self.assertEqual(self.layout._find_group("main").items, ["search", "explorer"])

        self.layout.replace_preview("main", DockItem("preview-a", "Preview A"))
        self.assertEqual(self.layout._find_group("main").items, ["search", "preview-a", "explorer"])
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("preview-b", "Second Preview", preview=True), "main")
        self.assertEqual(self.layout._find_group("main").items, ["search", "preview-a", "explorer"])

        self.layout.replace_preview("main", DockItem("preview-b", "Preview B"))
        self.assertNotIn("preview-a", self.layout.items)
        self.assertEqual(self.layout._find_group("main").active_item, "preview-b")
        self.layout.promote_preview("preview-b")
        self.layout.set_pinned("preview-b")
        self.assertEqual(self.layout._find_group("main").items[:2], ["search", "preview-b"])

        restored = DockLayout.from_json(self.layout.to_json())
        self.assertTrue(restored.items["search"].pinned)
        self.assertTrue(restored.items["preview-b"].pinned)
        self.assertFalse(restored.items["preview-b"].preview)
        self.assertEqual(restored.to_dict(), self.layout.to_dict())

    def test_core_schema_one_migrates_items_without_pin_preview_flags(self):
        data = self.layout.to_dict()
        data["version"] = 1
        for item in data["items"].values():
            item.pop("pinned", None)
            item.pop("preview", None)
        restored = DockLayout.from_dict(data)
        self.assertFalse(any(item.pinned or item.preview for item in restored.items.values()))


if __name__ == "__main__":
    unittest.main()
