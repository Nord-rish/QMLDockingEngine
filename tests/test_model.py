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

    def test_removing_active_tab_selects_adjacent_remaining_tab(self):
        layout = DockLayout()
        for item_id in ("first", "active", "next"):
            layout.add_item(DockItem(item_id, item_id), "main")
        layout.select_item("main", "active")
        layout.remove_item("active")
        self.assertEqual(layout._find_group("main").active_item, "next")

        layout = DockLayout()
        for item_id in ("first", "active", "next", "target"):
            layout.add_item(DockItem(item_id, item_id), "main")
        layout.split_group("main", "target", "target-group", "horizontal")
        layout.select_item("main", "active")
        layout.move_item("active", "target-group")
        self.assertEqual(layout._find_group("main").active_item, "next")

    def test_dock_item_to_split_moves_across_groups_atomically(self):
        self.layout.split_group("main", "search", "right")
        split_id = self.layout.dock_item_to_split(
            "explorer", "right", "new-group", orientation="vertical", before=True
        )

        self.assertIsNone(self.layout._find_node("main"))
        self.assertEqual(self.layout._find_group("right").items, ["search"])
        self.assertEqual(self.layout._find_group("new-group").items, ["explorer"])
        self.assertIsNotNone(self.layout._find_split(split_id))
        self.layout.validate()

    def test_failed_dock_item_to_split_leaves_original_tree_unchanged(self):
        self.layout.split_group("main", "search", "right")
        self.layout.set_group_locked("right", True)
        before = self.layout.to_json()

        with self.assertRaises(LayoutError):
            self.layout.dock_item_to_split("explorer", "right", "new-group")

        self.assertEqual(self.layout.to_json(), before)

    def test_locked_groups_reject_incoming_mutations_and_allow_outgoing_moves(self):
        self.layout.split_group("main", "search", "right")
        self.layout.set_group_locked("right", True)
        before = self.layout.to_json()

        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("new", "New"), "right")
        with self.assertRaises(LayoutError):
            self.layout.move_item("explorer", "right")
        with self.assertRaises(LayoutError):
            self.layout.merge_groups("main", "right")
        self.assertEqual(self.layout.to_json(), before)

        restored = DockLayout.from_json(before)
        self.assertTrue(restored._find_group("right").locked)
        restored.move_item("search", "main")
        self.assertEqual(restored.root.items, ["explorer", "search"])

        with self.assertRaises(LayoutError):
            restored.set_group_locked("main", 1)

    def test_core_schema_four_migrates_group_locks_to_unlocked(self):
        self.layout.split_group("main", "search", "right")
        data = self.layout.to_dict()
        data["version"] = 4

        def strip_lock(node):
            if node["type"] == "group":
                node.pop("locked", None)
            else:
                for child in node["children"]:
                    strip_lock(child)

        strip_lock(data["root"])
        restored = DockLayout.from_dict(data)
        self.assertFalse(restored._find_group("main").locked)
        self.assertFalse(restored._find_group("right").locked)

    def test_core_schema_five_migrates_item_split_capability_to_disabled(self):
        data = self.layout.to_dict()
        data["version"] = 5
        for item in data["items"].values():
            item.pop("supports_split", None)
            item.pop("split_mode", None)
        restored = DockLayout.from_dict(data)
        self.assertTrue(all(not item.supports_split for item in restored.items.values()))
        self.assertTrue(all(item.split_mode == "none" for item in restored.items.values()))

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
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("invalid-size", "Invalid", min_width=-1), "main")
        self.assertEqual(self.layout.to_json(), before)

    def test_selection_and_pin_failures_are_non_mutating(self):
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.select_item("main", "missing")
        with self.assertRaises(LayoutError):
            self.layout.set_pinned("explorer", "yes")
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

    def test_pinned_prefix_and_serialization(self):
        self.layout.set_pinned("search")
        self.assertEqual(self.layout._find_group("main").items, ["search", "explorer"])
        self.layout.add_item(DockItem("pinned-2", "Pinned 2", pinned=True), "main")
        self.assertEqual(self.layout._find_group("main").items[:2], ["search", "pinned-2"])

        restored = DockLayout.from_json(self.layout.to_json())
        self.assertTrue(restored.items["search"].pinned)
        self.assertTrue(restored.items["pinned-2"].pinned)
        self.assertEqual(restored.to_dict(), self.layout.to_dict())

    def test_core_schema_one_migrates_items_without_pin_flags(self):
        data = self.layout.to_dict()
        data["version"] = 1
        for item in data["items"].values():
            item.pop("pinned", None)
            item.pop("icon", None)
            item.pop("content", None)
            item.pop("close_behavior", None)
            item.pop("allowed_targets", None)
        restored = DockLayout.from_dict(data)
        self.assertFalse(any(item.pinned for item in restored.items.values()))

    def test_core_schema_six_migrates_without_preview_metadata(self):
        data = self.layout.to_dict()
        data["version"] = 6
        data["items"]["explorer"]["preview"] = True

        restored = DockLayout.from_dict(data)
        self.assertNotIn("preview", restored.to_dict()["items"]["explorer"])

    def test_core_schema_two_migrates_item_descriptors(self):
        data = self.layout.to_dict()
        data["version"] = 2
        for item in data["items"].values():
            item.pop("icon", None)
            item.pop("content", None)
            item.pop("close_behavior", None)
            item.pop("allowed_targets", None)
        restored = DockLayout.from_dict(data)
        descriptor = restored.items["explorer"]
        self.assertEqual(descriptor.icon, "")
        self.assertEqual(descriptor.content, "")
        self.assertEqual(descriptor.close_behavior, "close")
        self.assertEqual(descriptor.allowed_targets, ["sidebar", "secondary", "editor", "panel"])
        self.assertEqual(descriptor.actions, [])

    def test_core_schema_three_migrates_actions(self):
        data = self.layout.to_dict()
        data["version"] = 3
        for item in data["items"].values():
            item.pop("actions", None)
        restored = DockLayout.from_dict(data)
        self.assertTrue(all(not item.actions for item in restored.items.values()))

    def test_item_descriptor_fields_round_trip_and_validate(self):
        item = DockItem(
            "custom",
            "Custom",
            min_width=220,
            min_height=140,
            icon="◇",
            content="Custom view content",
            close_behavior="hide",
            allowed_targets=["sidebar", "editor"],
            actions=[
                {"id": "refresh", "title": "Refresh", "icon": "↻", "placement": "toolbar"},
                {"id": "details", "title": "Details", "placement": "overflow"},
            ],
        )
        self.layout.add_item(item, "main")
        restored = DockLayout.from_json(self.layout.to_json())
        self.assertEqual(restored.items["custom"].icon, "◇")
        self.assertEqual(restored.items["custom"].content, "Custom view content")
        self.assertEqual(restored.items["custom"].close_behavior, "hide")
        self.assertEqual(restored.items["custom"].allowed_targets, ["sidebar", "editor"])
        self.assertEqual(restored.items["custom"].actions, item.actions)

        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("bad-target", "Bad", allowed_targets=["unknown"]), "main")
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("bad-close", "Bad", close_behavior="reopen"), "main")
        with self.assertRaises(LayoutError):
            self.layout.add_item(
                DockItem("bad-action", "Bad", actions=[{"id": "x", "title": "X", "placement": "side"}]),
                "main",
            )
        self.assertEqual(self.layout.to_json(), before)

    def test_add_item_respects_insertion_index_and_pinned_prefix(self):
        self.layout.set_pinned("search")
        self.layout.add_item(DockItem("pinned-2", "Pinned 2", pinned=True), "main", index=0)
        self.layout.add_item(DockItem("regular-2", "Regular 2"), "main", index=0)
        group = self.layout._find_group("main")
        self.assertEqual(group.items, ["search", "pinned-2", "regular-2", "explorer"])
        self.assertEqual(group.active_item, "regular-2")

        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("invalid-index", "Invalid"), "main", index=True)
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("invalid-group", "Invalid"), "missing")
        self.assertEqual(self.layout.to_json(), before)

    def test_move_rejects_pinned_boundary_atomically(self):
        self.layout.set_pinned("search")
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.move_item("explorer", "main", 0)
        with self.assertRaises(LayoutError):
            self.layout.move_item("search", "main", 1)
        self.assertEqual(self.layout.to_json(), before)

    def test_merge_failures_leave_both_groups_unchanged(self):
        plain = DockLayout()
        plain.add_item(DockItem("first", "First"), "main")
        plain.add_item(DockItem("second", "Second"), "main")
        plain.split_group("main", "second", "right")
        before = plain.to_json()
        with self.assertRaises(LayoutError):
            plain.merge_groups("right", "main", index=100)
        self.assertEqual(plain.to_json(), before)

    def test_split_order_active_selection_and_failures(self):
        self.layout.select_item("main", "explorer")
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.split_group("main", "explorer", "new", orientation="diagonal")
        with self.assertRaises(LayoutError):
            self.layout.split_group("main", "explorer", "search")
        self.assertEqual(self.layout.to_json(), before)

        split_id = self.layout.split_group("main", "explorer", "left", "vertical", before=True)
        self.assertEqual(self.layout.root.id, split_id)
        self.assertEqual(self.layout.root.orientation, "vertical")
        self.assertEqual(self.layout.root.children[0].id, "left")
        self.assertEqual(self.layout._find_group("main").active_item, "search")
        self.assertEqual(self.layout._find_group("left").active_item, "explorer")
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.split_group("left", "explorer", "smaller")
        self.assertEqual(self.layout.to_json(), before)

    def test_nested_grid_swap_distribution_and_directional_neighbors(self):
        items = {
            item_id: DockItem(item_id, item_id, min_width=80, min_height=60)
            for item_id in ("left-top-item", "left-bottom-item", "right-top-item", "right-bottom-item")
        }
        root = SplitNode(
            id="workbench",
            orientation="horizontal",
            children=[
                SplitNode(
                    id="left-column",
                    orientation="vertical",
                    children=[
                        GroupNode(id="left-top", items=["left-top-item"], active_item="left-top-item"),
                        GroupNode(id="left-bottom", items=["left-bottom-item"], active_item="left-bottom-item"),
                    ],
                    sizes=[0.35, 0.65],
                ),
                SplitNode(
                    id="right-column",
                    orientation="vertical",
                    children=[
                        GroupNode(id="right-top", items=["right-top-item"], active_item="right-top-item"),
                        GroupNode(id="right-bottom", items=["right-bottom-item"], active_item="right-bottom-item"),
                    ],
                    sizes=[0.6, 0.4],
                ),
            ],
            sizes=[0.7, 0.3],
        )
        layout = DockLayout(root, items)

        self.assertEqual(layout.neighboring_group("left-top", "right"), "right-top")
        self.assertEqual(layout.neighboring_group("left-top", "down"), "left-bottom")
        self.assertIsNone(layout.neighboring_group("left-top", "up"))

        layout.swap_groups("left-top", "right-bottom")
        self.assertEqual(layout.root.children[0].children[0].id, "right-bottom")
        self.assertEqual(layout.root.children[1].children[1].id, "left-top")
        self.assertEqual(layout._find_split("workbench").sizes, [0.7, 0.3])

        layout.distribute_split("right-column")
        self.assertAlmostEqual(layout._find_split("right-column").sizes[0], 0.5)
        layout.distribute_split("workbench", extent=320)
        self.assertEqual(layout._find_split("workbench").sizes, [0.5, 0.5])
        layout.validate()

    def test_nested_grid_operation_failures_are_non_mutating(self):
        layout = DockLayout()
        layout.add_item(DockItem("a", "A", min_width=80, min_height=80), "main")
        layout.add_item(DockItem("b", "B", min_width=80, min_height=80), "main")
        layout.split_group("main", "b", "right", "vertical")
        before = layout.to_json()

        with self.assertRaises(LayoutError):
            layout.swap_groups("main", "main")
        with self.assertRaises(LayoutError):
            layout.swap_groups("main", "missing")
        with self.assertRaises(LayoutError):
            layout.neighboring_group("main", "diagonal")
        with self.assertRaises(LayoutError):
            layout.neighboring_group("missing", "right")
        with self.assertRaises(LayoutError):
            layout.distribute_split("missing")
        with self.assertRaises(LayoutError):
            layout.distribute_split(layout.root.id, extent=100)
        self.assertEqual(layout.to_json(), before)

    def test_resize_rejects_invalid_sizes_without_mutation(self):
        split_id = self.layout.split_group("main", "search", "right")
        before = self.layout.to_json()
        for sizes, extent in (([0.2], None), ([0, 1], None), ([True, 1], None),
                              ([0.5, 0.5], 0), ([1e308, 1e-308], None)):
            with self.subTest(sizes=sizes, extent=extent):
                with self.assertRaises(LayoutError):
                    self.layout.resize_split(split_id, sizes, extent)
                self.assertEqual(self.layout.to_json(), before)

    def test_invalid_metadata_is_rejected_before_installing_a_tab(self):
        before = self.layout.to_json()
        with self.assertRaises(LayoutError):
            self.layout.add_item(DockItem("invalid", "Invalid", metadata={"number": float("inf")}), "main")
        self.assertEqual(self.layout.to_json(), before)

    def test_remove_last_root_item_leaves_a_reusable_empty_group(self):
        self.layout.remove_item("search")
        self.layout.remove_item("explorer")
        self.assertEqual(self.layout.root.items, [])
        self.assertIsNone(self.layout.root.active_item)
        self.layout.validate()

        restored = DockLayout.from_dict(self.layout.to_dict())
        self.assertEqual(restored.root.items, [])
        restored.add_item(DockItem("restored", "Restored"), "main")
        self.assertEqual(restored.root.active_item, "restored")

        self.layout.add_item(DockItem("replacement", "Replacement"), "main")
        self.assertEqual(self.layout.root.items, ["replacement"])
        self.assertEqual(self.layout.root.active_item, "replacement")

    def test_minimum_size_supports_named_subtrees(self):
        split_id = self.layout.split_group("main", "search", "right", "horizontal")
        self.assertEqual(self.layout.minimum_size("main"), (120, 80))
        self.assertEqual(self.layout.minimum_size("right"), (90, 60))
        self.assertEqual(self.layout.minimum_size(split_id), (210, 80))
        with self.assertRaises(LayoutError):
            self.layout.minimum_size("missing")

    def test_deserializer_rejects_non_integer_schema_versions(self):
        data = self.layout.to_dict()
        for version in (True, 2.0, "2"):
            with self.subTest(version=version):
                invalid = dict(data)
                invalid["version"] = version
                with self.assertRaises(LayoutFormatError):
                    DockLayout.from_dict(invalid)


if __name__ == "__main__":
    unittest.main()
