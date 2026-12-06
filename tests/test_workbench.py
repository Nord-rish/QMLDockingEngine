import json
import unittest

from qml_docking_engine.model import GroupNode, SplitNode
from qml_docking_engine.workbench import WorkbenchModel


class WorkbenchModelTests(unittest.TestCase):
    def setUp(self):
        self.workbench = WorkbenchModel()

    def test_regions_start_with_backed_tab_models(self):
        self.assertEqual(self.workbench.activeSidebarTitle, "Explorer")
        self.assertEqual(self.workbench.activeEditorTitle, "Welcome")
        self.assertEqual(self.workbench.activePanelTitle, "Terminal")
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["welcome", "readme"])

    def test_selecting_a_tab_updates_active_title_and_selection(self):
        self.assertTrue(self.workbench.selectItem("editor", "readme"))
        self.assertEqual(self.workbench.activeEditorTitle, "README.md")
        selected = [tab["itemId"] for tab in self.workbench.tabRows("editor") if tab["selected"]]
        self.assertEqual(selected, ["readme"])
        self.assertFalse(self.workbench.selectItem("editor", "missing"))
        self.assertFalse(self.workbench.selectItem("unknown-region", "readme"))

    def test_closing_tabs_removes_them_and_selects_a_remaining_tab(self):
        self.assertTrue(self.workbench.selectItem("editor", "readme"))
        self.assertTrue(self.workbench.closeItem("editor", "readme"))
        self.assertEqual(self.workbench.activeEditorTitle, "Welcome")
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["welcome"])
        self.assertFalse(self.workbench.tabRows("editor")[0]["closable"])
        self.assertFalse(self.workbench.closeItem("editor", "welcome"))
        self.assertFalse(self.workbench.closeItem("editor", "missing"))
        self.assertEqual(self.workbench.activeEditorTitle, "Welcome")

    def test_reordering_tabs_updates_model_order_and_active_tab(self):
        self.assertTrue(self.workbench.moveItem("sidebar", "source-control", 0))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["source-control", "explorer", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Source Control")

        before = [tab["itemId"] for tab in self.workbench.tabRows("sidebar")]
        self.assertFalse(self.workbench.moveItem("sidebar", "search", 3))
        self.assertFalse(self.workbench.moveItem("unknown-region", "search", 0))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("sidebar")], before)

    def test_drop_reorders_before_or_after_target_and_keeps_dragged_tab_active(self):
        self.assertTrue(self.workbench.dropItem("sidebar", "explorer", "source-control", False))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["search", "explorer", "source-control"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Explorer")

        self.assertTrue(self.workbench.dropItem("sidebar", "search", "source-control", True))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Search")

    def test_drop_rejects_unknown_items_and_regions_without_mutation(self):
        before = [tab["itemId"] for tab in self.workbench.tabRows("editor")]
        self.assertFalse(self.workbench.dropItem("editor", "missing", "welcome", False))
        self.assertFalse(self.workbench.dropItem("editor", "welcome", "missing", True))
        self.assertFalse(self.workbench.dropItem("unknown-region", "welcome", "readme", False))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], before)

    def test_move_item_between_regions_updates_both_models(self):
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "search", "panel"))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control"],
        )
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("panel")],
            ["terminal", "output", "problems", "search"],
        )
        self.assertEqual(self.workbench.activePanelTitle, "Search")
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "explorer", "panel"))
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "source-control", "editor"))
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "missing", "editor"))
        self.assertFalse(self.workbench.moveItemToRegion("panel", "terminal", "panel"))

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.tabRows("panel"), self.workbench.tabRows("panel"))

    def test_editor_edge_split_builds_tree_and_group_moves_collapse_it(self):
        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "vertical", True)
        layout = self.workbench._layouts["editor"]
        self.assertIsInstance(layout.root, SplitNode)
        self.assertEqual(layout.root.id, split_id)
        self.assertEqual(layout.root.orientation, "vertical")
        self.assertIsInstance(layout.root.children[0], GroupNode)
        new_group_id = layout.root.children[0].id
        self.assertEqual(layout.root.children[0].items, ["readme"])
        self.assertEqual(layout.root.children[1].items, ["welcome"])

        self.assertTrue(self.workbench.moveEditorItemToGroup(new_group_id, "readme", "main"))
        self.assertIsInstance(layout.root, GroupNode)
        self.assertEqual(layout.root.items, ["welcome", "readme"])
        self.assertEqual(self.workbench.tabRows("editor")[-1]["itemId"], "readme")

        self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        replacement_group_id = layout.root.children[1].id
        self.assertTrue(self.workbench.moveEditorItemToGroup("main", "welcome", replacement_group_id))
        self.assertIsInstance(layout.root, GroupNode)
        self.assertEqual(layout.root.id, replacement_group_id)
        self.assertEqual(self.workbench._group_ids["editor"], replacement_group_id)
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["readme", "welcome"])

    def test_preview_replacement_promotion_pinning_and_persistence(self):
        self.assertTrue(self.workbench.openPreview("main", "preview-a", "Preview A"))
        self.assertTrue(self.workbench.openPreview("main", "preview-b", "Preview B"))
        self.assertNotIn("preview-a", self.workbench._layouts["editor"].items)
        self.assertTrue(self.workbench._layouts["editor"].items["preview-b"].preview)
        self.assertTrue(self.workbench.promotePreview("editor", "main", "preview-b"))
        self.assertFalse(self.workbench._layouts["editor"].items["preview-b"].preview)
        self.assertTrue(self.workbench.setItemPinned("editor", "main", "preview-b", True))
        self.assertTrue(self.workbench._layouts["editor"].items["preview-b"].pinned)
        pinned = [item_id for item_id in self.workbench._layouts["editor"]._find_group("main").items
                  if self.workbench._layouts["editor"].items[item_id].pinned]
        self.assertEqual(pinned, ["preview-b"])

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored._layouts["editor"].items["preview-b"].pinned)

    def test_sidebar_and_panel_groups_split_and_persist(self):
        sidebar_split_id = self.workbench.splitRegionGroup(
            "sidebar", "main", "search", "main", "vertical", False
        )
        panel_split_id = self.workbench.splitRegionGroup(
            "panel", "main", "terminal", "main", "horizontal", True
        )
        sidebar = self.workbench._layouts["sidebar"]
        panel = self.workbench._layouts["panel"]
        self.assertIsInstance(sidebar.root, SplitNode)
        self.assertEqual(sidebar.root.id, sidebar_split_id)
        self.assertEqual(sidebar.root.orientation, "vertical")
        self.assertIsInstance(panel.root, SplitNode)
        self.assertEqual(panel.root.id, panel_split_id)
        self.assertEqual(panel.root.orientation, "horizontal")

        sidebar_target_group = sidebar.root.children[1].id
        self.assertTrue(
            self.workbench.dockItemToGroup(
                "panel", "output", "sidebar", sidebar_target_group, "", False, 250, 400
            )
        )
        self.assertIn("output", self.workbench._layouts["sidebar"].items)
        self.assertNotIn("output", self.workbench._layouts["panel"].items)

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored._layouts["sidebar"].to_dict(), sidebar.to_dict())
        self.assertEqual(restored._layouts["panel"].to_dict(), panel.to_dict())

    def test_edge_drop_from_view_region_can_create_editor_group(self):
        self.assertTrue(self.workbench.dockItemToEditorGroup("sidebar", "search", "main", "horizontal", False))
        editor = self.workbench._layouts["editor"]
        self.assertIsInstance(editor.root, SplitNode)
        self.assertEqual(editor.root.orientation, "horizontal")
        self.assertEqual(editor.root.children[0].items, ["welcome", "readme"])
        self.assertEqual(editor.root.children[1].items, ["search"])
        self.assertNotIn("search", self.workbench._layouts["sidebar"].items)
        split_id = editor.root.id
        self.workbench.setEditorSplitSizes(split_id, "[0.35, 0.65]")
        self.assertAlmostEqual(editor.root.sizes[0], 0.35)

        state = self.workbench.serializeLayout()
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(state))
        self.assertEqual(restored._layouts["editor"].to_dict(), editor.to_dict())

    def test_editor_tree_propagates_minimums_and_rejects_constrained_ratios(self):
        tree = json.loads(self.workbench.editorTreeJson)
        self.assertEqual(tree["minimumWidth"], 320)
        self.assertEqual(tree["minimumHeight"], 258)

        split_id = self.workbench.splitEditorGroup("main", "readme", "main", "horizontal", False)
        tree = json.loads(self.workbench.editorTreeJson)
        self.assertEqual(tree["minimumWidth"], 600)
        self.assertEqual(tree["minimumHeight"], 258)
        before = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)

        self.workbench.setEditorSplitSizes(split_id, '{"sizes":[0.1,0.9],"extent":800}')
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, before)
        self.workbench.setEditorSplitSizes(split_id, '{"sizes":[0.4,0.6],"extent":800}')
        self.assertAlmostEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes[0], 0.4)

    def test_sidebar_and_panel_drop_minimums_are_checked_before_mutation(self):
        sidebar_state = self.workbench.serializeLayout()
        self.assertFalse(self.workbench.moveItemToRegion("editor", "welcome", "sidebar", 250, 500))
        self.assertEqual(self.workbench.serializeLayout(), sidebar_state)

        self.workbench.setRegionSize("sidebar", 350)
        self.assertTrue(self.workbench.moveItemToRegion("editor", "welcome", "sidebar", 350, 500))
        self.assertEqual(self.workbench.sidebarMinimumWidth, 320)
        self.workbench.setRegionSize("sidebar", 250)
        self.assertEqual(self.workbench.sidebarWidth, 350)

        panel_workbench = WorkbenchModel()
        panel_workbench.setRegionSize("panel", 280)
        panel_state = panel_workbench.serializeLayout()
        self.assertFalse(panel_workbench.moveItemToRegion("editor", "welcome", "panel", 900, 210))
        self.assertEqual(panel_workbench.serializeLayout(), panel_state)
        self.assertFalse(panel_workbench.moveItemToRegion("editor", "welcome", "panel", 900, 257))
        self.assertTrue(panel_workbench.moveItemToRegion("editor", "welcome", "panel", 900, 280))
        self.assertEqual(panel_workbench.panelMinimumHeight, 258)

    def test_editor_edge_drop_checks_combined_minimum_extent(self):
        before = self.workbench.serializeLayout()
        self.assertFalse(
            self.workbench.dockItemToEditorGroup("sidebar", "search", "main", "horizontal", False, 499, 500)
        )
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertTrue(
            self.workbench.dockItemToEditorGroup("sidebar", "search", "main", "horizontal", False, 500, 500)
        )

    def test_region_visibility_toggles_independently(self):
        self.workbench.toggleRegion("sidebar")
        self.assertFalse(self.workbench.sidebarVisible)
        self.assertTrue(self.workbench.panelVisible)

        self.workbench.setRegionVisible("panel", False)
        self.assertFalse(self.workbench.panelVisible)
        self.workbench.setRegionVisible("panel", False)
        self.workbench.toggleRegion("unknown-region")
        self.assertFalse(self.workbench.panelVisible)

    def test_secondary_sidebar_is_independent_and_persistent(self):
        self.assertFalse(self.workbench.secondaryVisible)
        self.assertEqual(self.workbench.tabRows("secondary"), [])
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setRegionSize("secondary", 340)
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "search", "secondary", 340, 500))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("secondary")], ["search"])

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored.secondaryVisible)
        self.assertEqual(restored.secondaryWidth, 340)
        self.assertEqual(restored.tabRows("secondary"), self.workbench.tabRows("secondary"))

    def test_activity_bar_selects_sidebar_views_and_persists_placement(self):
        rows = self.workbench.sidebarActivityRows()
        self.assertEqual([row["itemId"] for row in rows], ["explorer", "search", "source-control"])
        self.assertTrue(rows[0]["active"])
        self.assertTrue(self.workbench.selectItem("sidebar", "search"))
        self.assertTrue(self.workbench.sidebarActivityRows()[1]["active"])

        self.workbench.setActivityBarVisible(False)
        self.workbench.setActivityBarPosition("right")
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertFalse(restored.activityBarVisible)
        self.assertEqual(restored.activityBarPosition, "right")
        self.assertTrue(restored.sidebarActivityRows()[1]["active"])

    def test_primary_sidebar_position_keeps_secondary_opposite_and_persists(self):
        self.assertEqual(
            self.workbench.outerRegions,
            ["activity-left", "sidebar", "center", "secondary"],
        )
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setSidebarPosition("right")
        self.assertEqual(
            self.workbench.outerRegions,
            ["activity-left", "secondary", "center", "sidebar"],
        )

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.sidebarPosition, "right")
        self.assertEqual(restored.outerRegions, self.workbench.outerRegions)

    def test_workbench_schema_five_migrates_activity_bar_defaults(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 5
        old_state.pop("activity_bar")
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertTrue(restored.activityBarVisible)
        self.assertEqual(restored.activityBarPosition, "left")
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 7)

    def test_workbench_schema_six_migrates_primary_sidebar_position(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 6
        old_state.pop("sidebar_position")
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.sidebarPosition, "left")
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 7)

    def test_panel_position_order_and_dimensions_round_trip(self):
        self.workbench.setPanelPosition("left")
        self.assertEqual(self.workbench.centerRegions, ["panel", "editor"])
        self.workbench.setPanelPosition("right")
        self.assertEqual(self.workbench.centerRegions, ["editor", "panel"])
        self.workbench.setPanelExtent("width", 410)
        self.workbench.setPanelAlignment("justify")
        self.workbench.setPanelPosition("top")
        state = self.workbench.serializeLayout()

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(state))
        self.assertEqual(restored.panelPosition, "top")
        self.assertEqual(restored.centerRegions, ["panel", "editor"])
        self.assertEqual(restored.panelWidth, 410)
        self.assertEqual(restored.panelAlignment, "justify")

    def test_panel_maximize_is_persistent_and_hiding_panel_restores_mode(self):
        original_sizes = (self.workbench.panelWidth, self.workbench.panelHeight)
        self.workbench.setPanelMaximized(True)
        self.assertTrue(self.workbench.panelMaximized)
        self.assertEqual((self.workbench.panelWidth, self.workbench.panelHeight), original_sizes)

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored.panelMaximized)
        self.assertEqual((restored.panelWidth, restored.panelHeight), original_sizes)
        restored.setRegionVisible("panel", False)
        self.assertFalse(restored.panelMaximized)
        restored.setPanelMaximized(True)
        self.assertFalse(restored.panelMaximized)

    def test_workbench_schema_two_migrates_panel_position_and_width(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 2
        old_state["sizes"].pop("panel_width")
        old_state.pop("panel_position")
        old_state.pop("panel_alignment")

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.panelPosition, "bottom")
        self.assertEqual(restored.panelWidth, 320)

    def test_workbench_schema_three_migrates_panel_alignment(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 3
        old_state.pop("panel_alignment")

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.panelAlignment, "center")
        self.assertFalse(restored.panelMaximized)
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 7)

    def test_workbench_schema_four_migrates_panel_maximize_state(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 4
        old_state.pop("panel_maximized")
        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertFalse(restored.panelMaximized)

    def test_workbench_schema_one_migrates_with_hidden_empty_secondary_region(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 1
        del old_state["regions"]["secondary"]
        del old_state["visibility"]["secondary"]
        del old_state["sizes"]["secondary_width"]
        del old_state["sizes"]["panel_width"]
        del old_state["panel_position"]

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertFalse(restored.secondaryVisible)
        self.assertEqual(restored.secondaryWidth, 250)
        self.assertEqual(restored.tabRows("secondary"), [])
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 7)

    def test_workbench_layout_round_trip_preserves_tabs_visibility_and_sizes(self):
        self.workbench.moveItem("sidebar", "source-control", 0)
        self.workbench.selectItem("editor", "readme")
        self.workbench.closeItem("panel", "output")
        self.workbench.setRegionVisible("sidebar", False)
        self.workbench.setRegionVisible("panel", False)
        self.workbench.setRegionSize("sidebar", 320)
        self.workbench.setRegionSize("panel", 275)
        self.workbench.setPanelPosition("left")
        self.workbench.setPanelExtent("width", 370)
        self.workbench.setPanelAlignment("right")

        restored = WorkbenchModel()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        for region in ("sidebar", "secondary", "editor", "panel"):
            self.assertEqual(restored.tabRows(region), self.workbench.tabRows(region))
        self.assertEqual(restored.sidebarVisible, self.workbench.sidebarVisible)
        self.assertEqual(restored.panelVisible, self.workbench.panelVisible)
        self.assertEqual(restored.sidebarWidth, 320)
        self.assertEqual(restored.panelHeight, 275)
        self.assertEqual(restored.panelPosition, "left")
        self.assertEqual(restored.panelWidth, 370)
        self.assertEqual(restored.panelAlignment, "right")
        self.assertEqual(restored.activeEditorTitle, "README.md")

    def test_corrupt_workbench_layout_is_rejected_without_partial_restore(self):
        original = self.workbench.serializeLayout()
        corrupt = json.loads(original)
        corrupt["sizes"]["sidebar_width"] = "wide"
        self.assertFalse(self.workbench.restoreLayout(json.dumps(corrupt)))
        self.assertEqual(self.workbench.serializeLayout(), original)
        self.assertFalse(self.workbench.restoreLayout("not json"))
        self.assertFalse(self.workbench.restoreLayout('{"version":999}'))
        self.assertFalse(self.workbench.restoreLayout('{"version":NaN}'))
        self.assertEqual(self.workbench.serializeLayout(), original)


if __name__ == "__main__":
    unittest.main()
