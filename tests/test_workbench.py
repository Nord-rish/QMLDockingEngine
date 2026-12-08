import json
import unittest

from PySide6.QtCore import QUrl
from PySide6.QtTest import QSignalSpy

from qml_docking_engine.model import DockItem, GroupNode, SplitNode
from qml_docking_engine.workbench import WorkbenchFeatures, WorkbenchModel

try:
    from .workbench_test_support import (
        close_region_item,
        drop_region_item,
        full_workbench,
        move_region_item,
        select_region_item,
    )
except ImportError:
    from workbench_test_support import (
        close_region_item,
        drop_region_item,
        full_workbench,
        move_region_item,
        select_region_item,
    )


class WorkbenchModelTests(unittest.TestCase):
    def setUp(self):
        self.workbench = full_workbench()

    def test_saved_extents_are_preferences_and_floating_ids_remain_reserved(self):
        model = self.workbench
        self.assertTrue(model.addDockItemFromJson(
            "sidebar", "main", json.dumps({"id": "wide", "title": "Wide", "min_width": 400})
        ))
        self.assertLess(model.sidebarWidth, model.sidebarMinimumWidth)
        self.assertTrue(model.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False))
        group_id = model._layouts["editor"]._find_item_group("readme").id
        floating_id = model.detachRegionGroup("editor", group_id, 80, 90)
        self.assertTrue(floating_id)
        self.assertFalse(model.addRegionGroupItem("sidebar", "main", "readme", "Duplicate"))
        self.assertFalse(model.addDockItemFromJson("editor", "main", '{"id":"readme","title":"Duplicate"}'))
        self.assertFalse(model.addRegionGroupItemBeside("editor", "main", "readme", "Duplicate"))
        snapshot = model.serializeLayout()
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(snapshot))
        self.assertEqual(restored.serializeLayout(), snapshot)

    def test_restore_notifies_only_after_commit_and_notifies_on_geometry_changes(self):
        model = self.workbench
        split = model.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        group_id = model._layouts["editor"]._find_item_group("readme").id
        model.setRegionSize("sidebar", 340)
        model.setRegionVisible("sidebar", False)
        floating_id = model.detachRegionGroup("editor", group_id, 80, 90)
        snapshot = model.serializeLayout()
        restored = full_workbench()
        seen = []
        restored.floatingGroupsChanged.connect(lambda: seen.append(restored.serializeLayout()))
        layout_changes = QSignalSpy(restored.layoutChanged)
        self.assertTrue(restored.restoreLayout(snapshot))
        self.assertEqual(seen, [snapshot])
        self.assertEqual(layout_changes.count(), 1)
        restored.setFloatingGroupBounds(floating_id, 100, 110, 700, 500)
        self.assertEqual(layout_changes.count(), 2)

        layout_changes = QSignalSpy(model.layoutChanged)
        self.assertTrue(model.redockFloatingGroup(floating_id, "editor", "main"))
        new_split = model._layouts["editor"].root.id
        self.assertNotEqual(new_split, split)
        model.setRegionSplitSizes("editor", new_split, "[0.6, 0.4]")
        self.assertEqual(layout_changes.count(), 2)

    def test_failed_commands_and_close_veto_leave_state_unchanged(self):
        model = self.workbench
        self.assertTrue(model.setItemVisible("editor", "welcome", False))
        before = model.serializeLayout()
        self.assertFalse(model.selectRegionGroupItem("editor", "missing", "welcome"))
        self.assertFalse(model.addDockItemFromJson(
            "editor", "main", '{"id":"bad","title":"Bad","metadata":{"number":1e999}}'
        ))
        state = json.loads(before)
        state["version"] = 15.0
        self.assertFalse(model.restoreLayout(json.dumps(state)))
        self.assertEqual(model.serializeLayout(), before)
        self.assertTrue(model.addRegionGroupItem("editor", "main", "extra", "Extra"))
        self.assertTrue(model.moveRegionGroupItem("editor", "main", "readme", 1))
        self.assertEqual([tab["itemId"] for tab in model.tabRows("editor")], ["extra", "readme"])
        self.assertTrue(model.setItemPinned("editor", "main", "readme", True))
        before = model.serializeLayout()
        self.assertFalse(model.dropRegionGroupItem("editor", "main", "readme", "extra", True))
        self.assertEqual(model.serializeLayout(), before)

        protected = WorkbenchModel(features=WorkbenchFeatures.all_enabled(), can_close=lambda region, item: False)
        self.assertTrue(protected.restoreLayout(before))
        self.assertFalse(protected.closeOtherRegionGroupItems("editor", "main", "readme"))
        self.assertEqual(protected.serializeLayout(), before)

    def test_nested_render_data_contains_structured_children_and_stays_small(self):
        model = WorkbenchModel(features=WorkbenchFeatures(center_editor=True))
        for index in range(19):
            self.assertTrue(model.addRegionGroupItem("editor", "main", "tab-{}".format(index), "Tab"))
        for index in range(18):
            self.assertTrue(model.splitRegionGroup(
                "editor", "main", "tab-{}".format(index), "main", "horizontal", True,
            ))
        payload = model.editorTreeJson
        self.assertLess(len(payload), 40_000)
        node = json.loads(payload)
        for _ in range(18):
            self.assertEqual(node["type"], "split")
            self.assertIsInstance(node["children"][0]["tabs"][0], dict)
            node = node["children"][1]
        self.assertEqual(node["id"], "main")

    def test_center_left_right_and_panel_features_are_independent(self):
        disabled = WorkbenchModel()
        self.assertFalse(disabled.centerEditorEnabled)
        self.assertFalse(disabled.leftAreaEnabled)
        self.assertFalse(disabled.rightAreaEnabled)
        self.assertFalse(disabled.panelAreaEnabled)
        self.assertEqual(disabled.outerRegions, [])
        self.assertEqual(disabled.centerRegions, [])
        self.assertTrue(all(not layout.items for layout in disabled._layouts.values()))
        for region in ("editor", "sidebar", "secondary", "panel"):
            self.assertFalse(disabled.regionEnabled(region))
        self.assertFalse(disabled.canDockItemToGroup(
            "editor", "welcome", "sidebar", "main", "", 600, 500
        ))
        self.assertEqual(
            disabled.splitRegionGroup("sidebar", "main", "explorer", "main", "horizontal", False),
            "",
        )
        self.assertFalse(move_region_item(disabled, "sidebar", "explorer", 1))
        self.assertFalse(disabled.dockItemToGroup(
            "editor", "welcome", "panel", "main", "", False, 600, 500
        ))

        center_only = WorkbenchModel(features=WorkbenchFeatures(center_editor=True))
        self.assertTrue(center_only.centerEditorEnabled)
        self.assertTrue(center_only.regionEnabled("editor"))
        self.assertFalse(center_only.regionEnabled("sidebar"))
        self.assertFalse(center_only.regionEnabled("secondary"))
        self.assertFalse(center_only.regionEnabled("panel"))
        self.assertFalse(center_only.addRegionGroupItem("sidebar", "main", "x", "X"))
        center_only.setRegionVisible("panel", True)
        self.assertFalse(center_only.panelVisible)

        left_and_panel = WorkbenchModel(features=WorkbenchFeatures(
            center_editor=True, left_area=True, panel_area=True
        ))
        self.assertTrue(left_and_panel.leftAreaEnabled)
        self.assertFalse(left_and_panel.rightAreaEnabled)
        self.assertTrue(left_and_panel.panelAreaEnabled)
        self.assertTrue(left_and_panel.regionEnabled("sidebar"))
        self.assertFalse(left_and_panel.regionEnabled("secondary"))
        self.assertTrue(left_and_panel.regionEnabled("panel"))
        self.assertFalse(left_and_panel.addRegionGroupItem("secondary", "main", "x", "X"))
        self.assertTrue(left_and_panel.addRegionGroupItem("panel", "main", "panel-extra", "Extra"))

        right_only = WorkbenchModel(features=WorkbenchFeatures(
            center_editor=True, right_area=True
        ))
        self.assertEqual(right_only.sidebarPosition, "right")
        self.assertFalse(right_only.leftAreaEnabled)
        self.assertTrue(right_only.rightAreaEnabled)
        self.assertTrue(right_only.regionEnabled("sidebar"))
        self.assertFalse(right_only.regionEnabled("secondary"))
        right_only.setSidebarPosition("left")
        self.assertEqual(right_only.sidebarPosition, "right")

        restored_right_only = WorkbenchModel(features=WorkbenchFeatures(
            center_editor=True, right_area=True
        ))
        self.assertTrue(restored_right_only.restoreLayout(full_workbench().serializeLayout()))
        self.assertEqual(restored_right_only.sidebarPosition, "right")
        self.assertTrue(restored_right_only.regionEnabled("sidebar"))
        self.assertEqual(restored_right_only.outerRegions, ["center", "sidebar"])

        dependent = WorkbenchModel(features=WorkbenchFeatures(
            center_editor=False, left_area=True, right_area=True, panel_area=True
        ))
        self.assertFalse(dependent.centerEditorEnabled)
        self.assertFalse(dependent.leftAreaEnabled)
        self.assertFalse(dependent.rightAreaEnabled)
        self.assertFalse(dependent.panelAreaEnabled)

    def test_workbench_constructor_starts_without_application_items(self):
        workbench = WorkbenchModel(features=WorkbenchFeatures.all_enabled())
        self.assertTrue(all(not layout.items for layout in workbench._layouts.values()))
        self.assertEqual(workbench.tabRows("editor"), [])
        self.assertTrue(workbench.addRegionGroupItem("editor", "main", "sample", "Sample"))
        self.assertTrue(workbench.resetLayout())
        self.assertFalse(workbench._layouts["editor"].items)

    def test_region_tree_exposes_active_item_metadata_for_host_content(self):
        item = {
            "id": "host-view",
            "title": "Host View",
            "metadata": {"kind": "inventory", "revision": 4},
        }
        self.assertTrue(self.workbench.addDockItemFromJson("editor", "main", json.dumps(item)))
        tree = json.loads(self.workbench.editorTreeJson)
        self.assertEqual(tree["activeItem"]["id"], "host-view")
        self.assertEqual(tree["activeItem"]["metadata"], item["metadata"])

    def test_regions_start_with_backed_tab_models(self):
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 1")
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 1")
        self.assertEqual(self.workbench.activePanelTitle, "Panel Tab 1")
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["welcome", "readme"])
        self.assertFalse(any(item.supports_split for item in self.workbench._layouts["editor"].items.values()))

    def test_selecting_a_tab_updates_active_title_and_selection(self):
        self.assertTrue(select_region_item(self.workbench, "editor", "readme"))
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 2")
        selected = [tab["itemId"] for tab in self.workbench.tabRows("editor") if tab["selected"]]
        self.assertEqual(selected, ["readme"])
        self.assertFalse(select_region_item(self.workbench, "editor", "missing"))
        self.assertFalse(select_region_item(self.workbench, "unknown-region", "readme"))

    def test_closing_tabs_removes_them_and_selects_a_remaining_tab(self):
        self.assertTrue(select_region_item(self.workbench, "editor", "readme"))
        self.assertTrue(close_region_item(self.workbench, "editor", "readme"))
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 1")
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["welcome"])
        self.assertFalse(self.workbench.tabRows("editor")[0]["closable"])
        self.assertFalse(close_region_item(self.workbench, "editor", "welcome"))
        self.assertFalse(close_region_item(self.workbench, "editor", "missing"))
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 1")

    def test_close_others_keeps_target_and_pinned_tabs_in_group(self):
        layout = self.workbench._layouts["editor"]
        layout.add_item(DockItem("notes", "Notes"), "main")
        self.assertTrue(self.workbench.setItemPinned("editor", "main", "welcome", True))

        self.assertTrue(self.workbench.closeOtherRegionGroupItems("editor", "main", "readme"))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("editor")],
            ["welcome", "readme"],
        )
        self.assertTrue(self.workbench.tabRows("editor")[0]["pinned"])
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 2")
        self.assertFalse(self.workbench.closeOtherRegionGroupItems("editor", "main", "readme"))
        self.assertFalse(self.workbench.closeOtherRegionGroupItems("editor", "missing", "readme"))
        self.assertFalse(self.workbench.closeOtherRegionGroupItems("editor", "main", "missing"))

    def test_close_group_preserves_pins_and_protects_region_last_tab(self):
        self.assertTrue(self.workbench.setItemPinned("editor", "main", "welcome", True))
        self.assertTrue(self.workbench.closeRegionGroup("editor", "main", "readme"))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["welcome"])
        self.assertTrue(self.workbench.tabRows("editor")[0]["pinned"])
        self.assertEqual(self.workbench.activeEditorTitle, "Editor Tab 1")
        self.assertFalse(self.workbench.closeRegionGroup("editor", "main", "welcome"))

        unpinned = full_workbench()
        self.assertTrue(unpinned.closeRegionGroup("editor", "main", "readme"))
        self.assertEqual([tab["itemId"] for tab in unpinned.tabRows("editor")], ["readme"])
        self.assertFalse(unpinned.closeRegionGroup("editor", "main", "missing"))

    def test_close_group_prunes_empty_split_branch(self):
        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertTrue(self.workbench.closeRegionGroup("editor", readme_group.id, "readme"))
        layout = self.workbench._layouts["editor"]
        layout.validate()
        self.assertIsInstance(layout.root, GroupNode)
        self.assertEqual(layout.root.id, "main")
        self.assertEqual(layout.root.items, ["welcome"])

    def test_views_can_be_grouped_and_selected_in_sidebar(self):
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        search_group = self.workbench._layouts["sidebar"]._find_item_group("search")
        self.assertNotEqual(search_group.id, "main")

        self.assertTrue(self.workbench.moveRegionItemToGroup("sidebar", search_group.id, "search", "main"))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 2")
        self.assertTrue(self.workbench.selectRegionGroupItem("sidebar", "main", "explorer"))
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 1")

    def test_new_tabs_can_be_added_to_a_group_and_selected(self):
        self.assertFalse(self.workbench.addRegionGroupItem("sidebar", "missing", "", "Notes"))
        self.assertFalse(self.workbench.addRegionGroupItem("sidebar", "main", "", "  "))

        self.assertTrue(self.workbench.addRegionGroupItem("sidebar", "main", "", "New Tab"))
        first = self.workbench.tabRows("sidebar")[-1]
        self.assertTrue(first["itemId"].startswith("view-"))
        self.assertEqual(first["title"], "New Tab")
        self.assertTrue(first["selected"])

        self.assertTrue(self.workbench.addRegionGroupItem("sidebar", "main", "", "New Tab"))
        rows = self.workbench.tabRows("sidebar")
        second = rows[-1]
        self.assertEqual(second["title"], "New Tab 2")
        self.assertNotEqual(first["itemId"], second["itemId"])
        self.assertFalse(self.workbench.addRegionGroupItem("sidebar", "main", "explorer", "Sidebar Tab 1"))
        self.assertTrue(self.workbench.selectRegionGroupItem("sidebar", "main", first["itemId"]))
        self.assertEqual(self.workbench.activeSidebarTitle, "New Tab")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.tabRows("sidebar"), self.workbench.tabRows("sidebar"))

    def test_hidden_views_preserve_group_order_and_restore_on_selection(self):
        sidebar = self.workbench._layouts["sidebar"]
        sidebar.add_item(DockItem("wide-view", "Wide View", min_width=600), "main")
        self.assertEqual(self.workbench.sidebarMinimumWidth, 600)
        self.assertTrue(select_region_item(self.workbench, "sidebar", "search"))

        self.assertTrue(self.workbench.setItemVisible("sidebar", "wide-view", False))
        self.assertEqual(self.workbench.sidebarMinimumWidth, 180)
        self.assertTrue(self.workbench.setItemVisible("sidebar", "search", False))
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 3")
        self.assertNotIn("search", [row["itemId"] for row in self.workbench.tabRows("sidebar")])
        self.assertEqual(sidebar._find_group("main").items, ["explorer", "search", "source-control", "wide-view"])
        self.assertEqual(
            {row["itemId"] for row in json.loads(self.workbench.hiddenViewsJson)},
            {"search", "wide-view"},
        )

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(
            {row["itemId"] for row in json.loads(restored.hiddenViewsJson)},
            {"search", "wide-view"},
        )
        self.assertEqual(restored._layouts["sidebar"]._find_group("main").items, sidebar._find_group("main").items)
        self.assertEqual(restored.sidebarMinimumWidth, 180)
        self.assertTrue(select_region_item(restored, "sidebar", "search"))
        self.assertEqual(restored.activeSidebarTitle, "Sidebar Tab 2")
        self.assertNotIn(
            "search", {row["itemId"] for row in json.loads(restored.hiddenViewsJson)}
        )

    def test_host_supplied_dock_item_can_be_added_and_moved_between_regions(self):
        descriptor = {
            "id": "host-view",
            "title": "Host View",
            "content": "Provided by the embedding application",
            "allowed_targets": ["sidebar", "editor"],
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("sidebar", "main", json.dumps(descriptor))
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Host View")
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "host-view", "editor"))
        self.assertNotIn("host-view", self.workbench._layouts["sidebar"].items)
        self.assertEqual(self.workbench._layouts["editor"].items["host-view"].content,
                         "Provided by the embedding application")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertIn("host-view", restored._layouts["editor"].items)

    def test_tab_drop_can_insert_at_a_target_group_index_across_groups_and_regions(self):
        split_id = self.workbench.splitRegionGroup("editor",
            "main", "readme", "main", "horizontal", False
        )
        self.assertNotEqual(split_id, "")
        readme_group_id = self.workbench._layouts["editor"]._find_item_group("readme").id
        self.assertTrue(
            self.workbench.moveRegionItemToGroup(
                "editor", "main", "welcome", readme_group_id, 0
            )
        )
        self.assertEqual(
            self.workbench._layouts["editor"]._find_group(readme_group_id).items,
            ["welcome", "readme"],
        )

        self.assertTrue(
            self.workbench.dockItemToGroupAt(
                "editor", "readme", "sidebar", "main", 1, 500, 700
            )
        )
        self.assertEqual(
            self.workbench._layouts["sidebar"]._find_group("main").items,
            ["explorer", "readme", "search", "source-control"],
        )

    def test_generic_tab_can_be_added_beside_without_replacing_source_group(self):
        before = self.workbench.serializeLayout()
        self.assertFalse(self.workbench.addRegionGroupItemBeside("editor", "missing", "", "Notes"))
        self.assertFalse(self.workbench.addRegionGroupItemBeside("sidebar", "main", "", "Notes"))
        self.assertFalse(self.workbench.addRegionGroupItemBeside("editor", "main", "", "  "))
        self.assertFalse(
            self.workbench.addRegionGroupItemBeside(
                "editor", "main", "", "Notes", "horizontal", False, 400, 700
            )
        )
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.assertTrue(
            self.workbench.addRegionGroupItemBeside(
                "editor", "main", "", "Notes", "horizontal", False, 1200, 700
            )
        )
        layout = self.workbench._layouts["editor"]
        self.assertEqual(layout._find_group("main").items, ["welcome", "readme"])
        self.assertEqual(layout._find_group("main").active_item, "welcome")
        notes_id = next(item_id for item_id, item in layout.items.items() if item.title == "Notes")
        beside_group = layout._find_item_group(notes_id)
        self.assertNotEqual(beside_group.id, "main")
        self.assertEqual(beside_group.items, [notes_id])
        self.assertEqual(beside_group.active_item, notes_id)
        self.assertIsInstance(layout.root, SplitNode)
        self.assertEqual(layout.root.orientation, "horizontal")

        self.assertTrue(
            self.workbench.addRegionGroupItemBeside(
                "editor", "main", "", "Notes", "horizontal", True, 1200, 700
            )
        )
        layout = self.workbench._layouts["editor"]
        notes_ids = [item_id for item_id, item in layout.items.items() if item.title.startswith("Notes")]
        self.assertEqual(len(notes_ids), 2)
        self.assertEqual(layout._find_item_group(notes_ids[1]).active_item, notes_ids[1])
        self.assertEqual(layout._find_group("main").items, ["welcome", "readme"])

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        for item_id in notes_ids:
            self.assertEqual(restored._layouts["editor"]._find_item_group(item_id).items, [item_id])

    def test_locked_group_rejects_incoming_docks_and_persists_lock_state(self):
        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        layout = self.workbench._layouts["editor"]
        locked_group = layout._find_item_group("readme")
        self.assertTrue(self.workbench.setRegionGroupLocked("editor", locked_group.id, True))
        before = self.workbench.serializeLayout()

        self.assertFalse(self.workbench.addRegionGroupItem("editor", locked_group.id, "", "Notes"))
        self.assertFalse(
            self.workbench.addDockItemFromJson(
                "editor", locked_group.id, json.dumps({"id": "custom", "title": "Custom"})
            )
        )
        self.assertFalse(
            self.workbench.canDockItemToGroup(
                "editor", "welcome", "editor", locked_group.id, "", 1200, 700
            )
        )
        self.assertFalse(
            self.workbench.dockItemToGroup(
                "editor", "welcome", "editor", locked_group.id, "", False, 1200, 700
            )
        )
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertTrue(
            self.workbench.addRegionGroupItemBeside(
                "editor", locked_group.id, "", "Notes", "horizontal", False, 1200, 700
            )
        )
        self.assertTrue(self.workbench._layouts["editor"]._find_group(locked_group.id).locked)
        beside_id = next(
            item_id for item_id, item in self.workbench._layouts["editor"].items.items()
            if item.title == "Notes"
        )
        self.assertNotEqual(
            self.workbench._layouts["editor"]._find_item_group(beside_id).id,
            locked_group.id,
        )

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored._layouts["editor"]._find_group(locked_group.id).locked)
        self.assertTrue(restored.moveRegionItemToGroup("editor", locked_group.id, "readme", "main"))
        self.assertEqual(restored._layouts["editor"]._find_group("main").items, ["welcome", "readme"])

    def test_split_item_modes_require_capability_emit_navigation_and_persist(self):
        navigation = QSignalSpy(self.workbench.itemPaneNavigationRequested)
        self.assertFalse(self.workbench.setItemSplitMode("editor", "main", "welcome", "independent"))
        self.assertFalse(self.workbench.navigateItemPane("editor", "welcome", 0, "down"))
        split_item = {
            "id": "host-split-item",
            "title": "Host Split Item",
            "supports_split": True,
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("editor", "main", json.dumps(split_item))
        )

        self.assertTrue(self.workbench.setItemSplitMode("editor", "main", "host-split-item", "synchronized"))
        self.assertTrue(self.workbench.navigateItemPane("editor", "host-split-item", 1, "down"))
        self.assertEqual(navigation.count(), 1)
        self.assertEqual(navigation.at(0), ["editor", "host-split-item", -1, "down", "synchronized"])

        self.assertTrue(self.workbench.setItemSplitMode("editor", "main", "host-split-item", "independent"))
        self.assertTrue(self.workbench.navigateItemPane("editor", "host-split-item", 1, "up"))
        self.assertEqual(navigation.at(1), ["editor", "host-split-item", 1, "up", "independent"])
        self.assertFalse(self.workbench.navigateItemPane("editor", "host-split-item", 2, "up"))
        self.assertFalse(self.workbench.setItemSplitMode("editor", "main", "host-split-item", "invalid"))

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored._layouts["editor"].items["host-split-item"].supports_split)
        self.assertEqual(restored._layouts["editor"].items["host-split-item"].split_mode, "independent")

    def test_floating_group_detach_redock_and_persist_round_trip(self):
        protected = full_workbench()
        protected_before = protected.serializeLayout()
        self.assertEqual(protected.detachRegionGroup("editor", "main", 50, 60), "")
        self.assertEqual(protected.serializeLayout(), protected_before)

        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertTrue(self.workbench.addRegionGroupItem("editor", readme_group.id, "", "Notes"))
        notes_id = next(
            item_id for item_id, item in self.workbench._layouts["editor"].items.items()
            if item.title == "Notes"
        )
        self.assertTrue(self.workbench.selectRegionGroupItem("editor", readme_group.id, "readme"))
        before_detach = self.workbench.serializeLayout()
        self.assertEqual(self.workbench.detachRegionGroup("invalid", "main", 50, 60), "")
        self.assertEqual(self.workbench.serializeLayout(), before_detach)

        floating_id = self.workbench.detachRegionGroup("editor", readme_group.id, 500, 140)
        self.assertTrue(floating_id.startswith("floating-"))
        self.assertNotIn("readme", self.workbench._layouts["editor"].items)
        floating_rows = json.loads(self.workbench.floatingGroupsJson)
        self.assertEqual(len(floating_rows), 1)
        self.assertEqual(floating_rows[0]["id"], floating_id)
        self.assertEqual(floating_rows[0]["activeTitle"], "Editor Tab 2")
        self.assertTrue(self.workbench.selectFloatingItem(floating_id, notes_id))
        self.workbench.setFloatingGroupBounds(floating_id, 620, 180, 800, 560)

        restored = full_workbench()
        saved = self.workbench.serializeLayout()
        self.assertTrue(restored.restoreLayout(saved))
        restored_float = json.loads(restored.floatingGroupsJson)[0]
        self.assertEqual(restored_float["x"], 620)
        self.assertEqual(restored_float["y"], 180)
        self.assertEqual(restored_float["activeTitle"], "Notes")
        self.assertTrue(
            restored.redockFloatingGroup(
                floating_id, "editor", readme_group.id, 1600, 900
            )
        )
        self.assertEqual(json.loads(restored.floatingGroupsJson), [])
        self.assertEqual(
            set(restored._layouts["editor"]._find_item_group("readme").items),
            {"readme", notes_id},
        )
        self.assertEqual(restored._layouts["editor"]._find_item_group("readme").active_item, notes_id)
        self.assertIsInstance(restored._layouts["editor"].root, SplitNode)

    def test_workbench_schema_eleven_migrates_groups_as_unlocked(self):
        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        target_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertTrue(self.workbench.setRegionGroupLocked("editor", target_group.id, True))
        legacy = json.loads(self.workbench.serializeLayout())
        legacy["version"] = 11

        def downgrade_region(layout_data):
            layout_data["version"] = 4

            def strip_lock(node):
                if node["type"] == "group":
                    node.pop("locked", None)
                else:
                    for child in node["children"]:
                        strip_lock(child)

            strip_lock(layout_data["root"])

        for region_layout in legacy["regions"].values():
            downgrade_region(region_layout)
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(legacy)))
        self.assertFalse(restored._layouts["editor"]._find_group(target_group.id).locked)
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_workbench_schema_twelve_migrates_with_no_floating_groups(self):
        legacy = json.loads(self.workbench.serializeLayout())
        legacy["version"] = 12
        legacy.pop("floating_groups")
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(legacy)))
        self.assertEqual(json.loads(restored.floatingGroupsJson), [])
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_configured_dock_items_expose_content_close_and_target_behavior(self):
        self.assertFalse(self.workbench.addDockItemFromJson(
            "editor", "main", json.dumps({"id": "preview-item", "title": "Preview", "preview": True})
        ))
        descriptor = {
            "id": "custom-search",
            "title": "Custom Search",
            "icon": "⌕",
            "content": "Search provider content",
            "min_width": 600,
            "min_height": 220,
            "close_behavior": "hide",
            "allowed_targets": ["sidebar"],
            "actions": [
                {"id": "refresh", "title": "Refresh", "icon": "↻", "placement": "toolbar"},
                {"id": "details", "title": "Details", "placement": "overflow"},
            ],
        }
        triggered = []
        self.workbench.itemActionTriggered.connect(
            lambda region, item_id, action_id: triggered.append((region, item_id, action_id))
        )
        self.assertTrue(
            self.workbench.addDockItemFromJson("sidebar", "main", json.dumps(descriptor))
        )
        row = next(row for row in self.workbench.tabRows("sidebar") if row["itemId"] == "custom-search")
        self.assertEqual(row["icon"], "⌕")
        self.assertEqual(row["content"], "Search provider content")
        self.assertEqual(row["closeBehavior"], "hide")
        self.assertEqual(row["allowedTargets"], ["sidebar"])
        self.assertEqual([action["id"] for action in row["actions"]], ["refresh", "details"])
        self.assertTrue(self.workbench.triggerItemAction("sidebar", "custom-search", "refresh"))
        self.assertEqual(triggered, [("sidebar", "custom-search", "refresh")])
        self.assertFalse(self.workbench.triggerItemAction("sidebar", "custom-search", "missing"))
        self.assertEqual(self.workbench.sidebarMinimumWidth, 600)

        before = self.workbench.serializeLayout()
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "custom-search", "panel"))
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertTrue(close_region_item(self.workbench, "sidebar", "custom-search"))
        self.assertIn("custom-search", self.workbench._layouts["sidebar"].items)
        self.assertIn(
            "custom-search", {row["itemId"] for row in json.loads(self.workbench.hiddenViewsJson)}
        )
        self.assertEqual(self.workbench.sidebarMinimumWidth, 180)

        fixed_descriptor = {
            "id": "fixed-view",
            "title": "Fixed View",
            "close_behavior": "none",
            "allowed_targets": ["sidebar"],
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson("sidebar", "main", json.dumps(fixed_descriptor))
        )
        fixed_row = next(row for row in self.workbench.tabRows("sidebar") if row["itemId"] == "fixed-view")
        self.assertFalse(fixed_row["closable"])
        self.assertFalse(close_region_item(self.workbench, "sidebar", "fixed-view"))

    def test_reordering_tabs_updates_model_order_and_active_tab(self):
        self.assertTrue(move_region_item(self.workbench, "sidebar", "source-control", 0))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["source-control", "explorer", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 3")

        before = [tab["itemId"] for tab in self.workbench.tabRows("sidebar")]
        self.assertFalse(move_region_item(self.workbench, "sidebar", "search", 3))
        self.assertFalse(move_region_item(self.workbench, "unknown-region", "search", 0))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("sidebar")], before)

    def test_drop_reorders_before_or_after_target_and_keeps_dragged_tab_active(self):
        self.assertTrue(drop_region_item(self.workbench, "sidebar", "explorer", "source-control", False))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["search", "explorer", "source-control"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 1")

        self.assertTrue(drop_region_item(self.workbench, "sidebar", "search", "source-control", True))
        self.assertEqual(
            [tab["itemId"] for tab in self.workbench.tabRows("sidebar")],
            ["explorer", "source-control", "search"],
        )
        self.assertEqual(self.workbench.activeSidebarTitle, "Sidebar Tab 2")

    def test_drop_rejects_unknown_items_and_regions_without_mutation(self):
        before = [tab["itemId"] for tab in self.workbench.tabRows("editor")]
        self.assertFalse(drop_region_item(self.workbench, "editor", "missing", "welcome", False))
        self.assertFalse(drop_region_item(self.workbench, "editor", "welcome", "missing", True))
        self.assertFalse(drop_region_item(self.workbench, "unknown-region", "welcome", "readme", False))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], before)

    def test_external_drop_forwards_payload_without_interpreting_it(self):
        urls = [QUrl("file:///host-owned/path"), QUrl("https://example.test/item")]
        before = self.workbench.serializeLayout()
        received = QSignalSpy(self.workbench.externalDropReceived)

        self.assertFalse(self.workbench.routeExternalDrop("invalid", "main", urls))
        self.assertFalse(self.workbench.routeExternalDrop("editor", "missing", urls))
        self.assertFalse(self.workbench.routeExternalDrop("editor", "main", []))
        self.assertTrue(self.workbench.routeExternalDrop("editor", "main", urls))

        self.assertEqual(received.count(), 1)
        region, group_id, payload = received.at(0)
        self.assertEqual((region, group_id), ("editor", "main"))
        self.assertEqual(payload, urls)
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertFalse(hasattr(self.workbench, "openDroppedFile"))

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
        self.assertEqual(self.workbench.activePanelTitle, "Sidebar Tab 2")
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "explorer", "panel"))
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "source-control", "editor"))
        self.assertFalse(self.workbench.moveItemToRegion("sidebar", "missing", "editor"))
        self.assertFalse(self.workbench.moveItemToRegion("panel", "terminal", "panel"))

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.tabRows("panel"), self.workbench.tabRows("panel"))

    def test_editor_edge_split_builds_tree_and_group_moves_collapse_it(self):
        split_id = self.workbench.splitRegionGroup("editor", "main", "readme", "main", "vertical", True)
        layout = self.workbench._layouts["editor"]
        self.assertIsInstance(layout.root, SplitNode)
        self.assertEqual(layout.root.id, split_id)
        self.assertEqual(layout.root.orientation, "vertical")
        self.assertIsInstance(layout.root.children[0], GroupNode)
        new_group_id = layout.root.children[0].id
        self.assertEqual(layout.root.children[0].items, ["readme"])
        self.assertEqual(layout.root.children[1].items, ["welcome"])

        self.assertTrue(self.workbench.moveRegionItemToGroup("editor", new_group_id, "readme", "main"))
        self.assertIsInstance(layout.root, GroupNode)
        self.assertEqual(layout.root.items, ["welcome", "readme"])
        self.assertEqual(self.workbench.tabRows("editor")[-1]["itemId"], "readme")

        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        replacement_group_id = layout.root.children[1].id
        self.assertTrue(self.workbench.moveRegionItemToGroup("editor", "main", "welcome", replacement_group_id))
        self.assertIsInstance(layout.root, GroupNode)
        self.assertEqual(layout.root.id, replacement_group_id)
        self.assertEqual(self.workbench._group_ids["editor"], replacement_group_id)
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("editor")], ["readme", "welcome"])

    def test_move_group_to_region_preserves_tabs_active_item_and_other_splits(self):
        sidebar = self.workbench._layouts["sidebar"]
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        search_group = sidebar._find_item_group("search")
        sidebar.add_item(DockItem("search-notes", "Search Notes"), search_group.id)
        sidebar.select_item(search_group.id, "search")
        self.workbench.splitRegionGroup(
            "sidebar", "main", "source-control", "main", "horizontal", False
        )
        self.workbench.splitRegionGroup("panel", "main", "output", "main", "horizontal", False)
        source_group_id = sidebar._find_item_group("search").id
        panel_root = self.workbench._layouts["panel"].root

        self.assertTrue(
            self.workbench.moveRegionGroupToRegion("sidebar", source_group_id, "panel")
        )
        sidebar_after = self.workbench._layouts["sidebar"]
        sidebar_after.validate()
        self.workbench._layouts["panel"].validate()
        self.assertIsInstance(sidebar_after.root, SplitNode)
        self.assertEqual(sidebar_after.root.orientation, "horizontal")
        self.assertEqual(sidebar_after.root.children[0].id, "main")
        self.assertEqual(sidebar_after.root.children[1].items, ["source-control"])
        self.assertNotIn("search", sidebar_after.items)
        self.assertNotIn("search-notes", sidebar_after.items)

        panel = self.workbench._layouts["panel"]
        self.assertIsInstance(panel.root, SplitNode)
        self.assertEqual(panel.root.children[0].id, panel_root.id)
        moved_group = panel._find_item_group("search")
        self.assertEqual(moved_group.items, ["search", "search-notes"])
        self.assertEqual(moved_group.active_item, "search")
        self.assertFalse(self.workbench.moveRegionGroupToRegion("panel", moved_group.id, "panel"))

        protected = full_workbench()
        before = protected.serializeLayout()
        self.assertFalse(protected.moveRegionGroupToRegion("editor", "main", "panel"))
        self.assertFalse(protected.moveRegionGroupToRegion("missing", "main", "panel"))
        self.assertEqual(protected.serializeLayout(), before)

    def test_move_group_to_empty_secondary_sidebar(self):
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        search_group = self.workbench._layouts["sidebar"]._find_item_group("search")
        self.assertTrue(
            self.workbench.moveRegionGroupToRegion("sidebar", search_group.id, "secondary")
        )
        self.assertTrue(self.workbench.secondaryVisible)
        self.assertEqual(self.workbench._layouts["secondary"].root.items, ["search"])
        self.assertNotIn("search", self.workbench._layouts["sidebar"].items)

    def test_reset_group_location_merges_into_base_and_preserves_nested_splits(self):
        self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        self.assertTrue(
            self.workbench.dockItemToGroup("sidebar", "search", "editor", "main", "", False)
        )
        self.workbench.splitRegionGroup("editor", "main", "search", "main", "vertical", False)
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.workbench.selectRegionGroupItem("editor", readme_group.id, "readme")

        self.assertTrue(self.workbench.resetRegionGroupLocation("editor", readme_group.id))
        layout = self.workbench._layouts["editor"]
        layout.validate()
        self.assertIsInstance(layout.root, SplitNode)
        self.assertEqual(layout.root.orientation, "vertical")
        self.assertEqual(layout._find_group("main").items, ["welcome", "readme"])
        self.assertEqual(layout._find_group("main").active_item, "readme")
        self.assertEqual(layout._find_item_group("search").items, ["search"])
        self.assertTrue(self.workbench.resetRegionGroupLocation("editor", "main"))

    def test_equalize_region_group_resets_its_parent_split(self):
        split_id = self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.7, 0.3])
        readme_group = self.workbench._layouts["editor"]._find_item_group("readme")
        self.assertTrue(self.workbench.equalizeRegionGroup("editor", readme_group.id))
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, [0.5, 0.5])
        self.assertFalse(self.workbench.equalizeRegionGroup("editor", "missing"))
        self.assertFalse(full_workbench().equalizeRegionGroup("editor", "main"))

    def test_maximize_editor_group_is_transient_and_preserves_split_dimensions(self):
        split_id = self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.7, 0.3])
        target_group = self.workbench._layouts["editor"]._find_item_group("readme")
        before = self.workbench.serializeLayout()

        self.assertFalse(self.workbench.toggleEditorGroupMaximized("missing"))
        self.assertTrue(self.workbench.toggleEditorGroupMaximized(target_group.id))
        self.assertEqual(self.workbench.maximizedEditorGroupId, target_group.id)
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertTrue(self.workbench.toggleEditorGroupMaximized("main"))
        self.assertEqual(self.workbench.maximizedEditorGroupId, "main")
        self.assertTrue(self.workbench.toggleEditorGroupMaximized("main"))
        self.assertEqual(self.workbench.maximizedEditorGroupId, "")
        self.assertEqual(self.workbench.serializeLayout(), before)

        self.assertTrue(self.workbench.toggleEditorGroupMaximized(target_group.id))
        self.assertTrue(self.workbench.closeRegionGroup("editor", target_group.id, "readme"))
        self.assertEqual(self.workbench.maximizedEditorGroupId, "")

    def test_pinned_tab_prefix_and_persistence(self):
        self.assertTrue(self.workbench.setItemPinned("editor", "main", "readme", True))
        group = self.workbench._layouts["editor"]._find_group("main")
        self.assertEqual(group.items, ["readme", "welcome"])
        self.assertTrue(self.workbench._layouts["editor"].items["readme"].pinned)

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        restored_group = restored._layouts["editor"]._find_group("main")
        self.assertEqual(restored_group.items, ["readme", "welcome"])
        self.assertTrue(restored._layouts["editor"].items["readme"].pinned)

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

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored._layouts["sidebar"].to_dict(), sidebar.to_dict())
        self.assertEqual(restored._layouts["panel"].to_dict(), panel.to_dict())

    def test_panel_group_move_to_editor_preserves_tabs_active_item_and_panel_root(self):
        split_id = self.workbench.splitRegionGroup(
            "panel", "main", "output", "main", "horizontal", False
        )
        panel = self.workbench._layouts["panel"]
        output_group = panel._find_item_group("output")
        self.assertEqual(panel.root.id, split_id)
        self.assertTrue(
            self.workbench.addRegionGroupItem(
                "panel", output_group.id, "panel-log", "Panel Log"
            )
        )
        self.assertTrue(
            self.workbench.selectRegionGroupItem("panel", output_group.id, "output")
        )

        self.assertTrue(
            self.workbench.moveRegionGroupToRegion("panel", output_group.id, "editor")
        )
        editor = self.workbench._layouts["editor"]
        panel = self.workbench._layouts["panel"]
        moved_group = editor._find_item_group("output")
        self.assertEqual(moved_group.items, ["output", "panel-log"])
        self.assertEqual(moved_group.active_item, "output")
        self.assertIsInstance(panel.root, GroupNode)
        self.assertEqual(panel.root.id, "main")
        self.assertEqual(panel.root.items, ["terminal", "problems"])
        self.assertNotIn("output", panel.items)
        self.assertNotIn("panel-log", panel.items)

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        restored_group = restored._layouts["editor"]._find_item_group("output")
        self.assertEqual(restored_group.items, ["output", "panel-log"])
        self.assertEqual(restored_group.active_item, "output")
        self.assertEqual(restored._layouts["panel"].to_dict(), panel.to_dict())

    def test_edge_drop_from_view_region_can_create_editor_group(self):
        self.assertTrue(self.workbench.dockItemToGroup("sidebar", "search", "editor", "main", "horizontal", False))
        editor = self.workbench._layouts["editor"]
        self.assertIsInstance(editor.root, SplitNode)
        self.assertEqual(editor.root.orientation, "horizontal")
        self.assertEqual(editor.root.children[0].items, ["welcome", "readme"])
        self.assertEqual(editor.root.children[1].items, ["search"])
        self.assertNotIn("search", self.workbench._layouts["sidebar"].items)
        split_id = editor.root.id
        self.workbench.setRegionSplitSizes("editor", split_id, "[0.35, 0.65]")
        self.assertAlmostEqual(editor.root.sizes[0], 0.35)

        state = self.workbench.serializeLayout()
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(state))
        self.assertEqual(restored._layouts["editor"].to_dict(), editor.to_dict())

    def test_editor_tree_propagates_minimums_and_rejects_constrained_ratios(self):
        tree = json.loads(self.workbench.editorTreeJson)
        self.assertEqual(tree["minimumWidth"], 320)
        self.assertEqual(tree["minimumHeight"], 258)

        split_id = self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        tree = json.loads(self.workbench.editorTreeJson)
        self.assertEqual(tree["minimumWidth"], 600)
        self.assertEqual(tree["minimumHeight"], 258)
        before = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)

        self.workbench.setRegionSplitSizes("editor", split_id, '{"sizes":[0.1,0.9],"extent":800}')
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, before)
        self.workbench.setRegionSplitSizes("editor", split_id, '{"sizes":[0.4,0.6],"extent":800}')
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

        panel_workbench = full_workbench()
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
            self.workbench.dockItemToGroup("sidebar", "search", "editor", "main", "horizontal", False, 499, 500)
        )
        self.assertEqual(self.workbench.serializeLayout(), before)
        self.assertTrue(
            self.workbench.dockItemToGroup("sidebar", "search", "editor", "main", "horizontal", False, 500, 500)
        )

    def test_can_dock_item_to_group_reports_minimum_aware_edge_targets(self):
        before = self.workbench.serializeLayout()
        self.assertFalse(
            self.workbench.canDockItemToGroup("editor", "readme", "editor", "main", "horizontal", 599, 258)
        )
        self.assertTrue(
            self.workbench.canDockItemToGroup("editor", "readme", "editor", "main", "horizontal", 600, 258)
        )
        self.assertFalse(
            self.workbench.canDockItemToGroup("editor", "readme", "editor", "main", "vertical", 320, 475)
        )
        self.assertTrue(
            self.workbench.canDockItemToGroup("editor", "readme", "editor", "main", "vertical", 320, 476)
        )
        self.assertFalse(
            self.workbench.canDockItemToGroup("editor", "missing", "editor", "main", "vertical", 500, 500)
        )
        self.assertEqual(self.workbench.serializeLayout(), before)

    def test_region_visibility_toggles_independently(self):
        self.workbench.toggleRegion("sidebar")
        self.assertFalse(self.workbench.sidebarVisible)
        self.assertTrue(self.workbench.panelVisible)

        self.workbench.setRegionVisible("panel", False)
        self.assertFalse(self.workbench.panelVisible)
        self.workbench.setRegionVisible("panel", False)
        self.workbench.toggleRegion("unknown-region")
        self.assertFalse(self.workbench.panelVisible)

    def test_hidden_regions_preserve_nested_groups_tabs_and_sizes(self):
        self.workbench.splitRegionGroup("sidebar", "main", "search", "main", "vertical", False)
        self.workbench.splitRegionGroup("panel", "main", "output", "main", "horizontal", False)
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.addRegionGroupItem("secondary", "main", "outline", "Secondary Tab")
        self.workbench.setRegionSize("sidebar", 320)
        self.workbench.setRegionSize("secondary", 340)
        self.workbench.setPanelExtent("height", 280)

        expected_regions = {
            region: layout.to_dict()
            for region, layout in self.workbench._layouts.items()
        }
        for region in ("sidebar", "secondary", "panel"):
            self.workbench.setRegionVisible(region, False)
        self.assertEqual(self.workbench._layouts["sidebar"].to_dict(), expected_regions["sidebar"])

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertFalse(restored.sidebarVisible)
        self.assertFalse(restored.secondaryVisible)
        self.assertFalse(restored.panelVisible)
        for region, expected in expected_regions.items():
            self.assertEqual(restored._layouts[region].to_dict(), expected)

        restored.setRegionVisible("sidebar", True)
        restored.setRegionVisible("secondary", True)
        restored.setRegionVisible("panel", True)
        for region, expected in expected_regions.items():
            self.assertEqual(restored._layouts[region].to_dict(), expected)
        self.assertEqual(restored.sidebarWidth, 320)
        self.assertEqual(restored.secondaryWidth, 340)
        self.assertEqual(restored.panelHeight, 280)

    def test_secondary_sidebar_is_independent_and_persistent(self):
        self.assertFalse(self.workbench.secondaryVisible)
        self.assertEqual(self.workbench.tabRows("secondary"), [])
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setRegionSize("secondary", 340)
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "search", "secondary", 340, 500))
        self.assertEqual([tab["itemId"] for tab in self.workbench.tabRows("secondary")], ["search"])
        self.assertTrue(self.workbench.moveItemToRegion("secondary", "search", "sidebar"))
        self.assertEqual(self.workbench.tabRows("secondary"), [])
        self.assertTrue(self.workbench.moveItemToRegion("sidebar", "search", "secondary", 340, 500))

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored.secondaryVisible)
        self.assertEqual(restored.secondaryWidth, 340)
        self.assertEqual(restored.tabRows("secondary"), self.workbench.tabRows("secondary"))

    def test_secondary_sidebar_group_tree_hides_moves_and_persists_independently(self):
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setRegionSize("secondary", 340)
        self.assertTrue(
            self.workbench.addRegionGroupItem("secondary", "main", "outline", "Secondary Tab")
        )
        self.assertTrue(
            self.workbench.addRegionGroupItem("secondary", "main", "", "Notes")
        )
        notes_id = next(
            item_id for item_id, item in self.workbench._layouts["secondary"].items.items()
            if item.title == "Notes"
        )
        self.assertTrue(
            self.workbench.splitRegionGroup("secondary", "main", "outline", "main", "vertical", False)
        )
        outline_group = self.workbench._layouts["secondary"]._find_item_group("outline")
        self.assertNotEqual(outline_group.id, "main")

        self.workbench.setRegionVisible("secondary", False)
        self.workbench.setRegionVisible("secondary", True)
        saved = self.workbench.serializeLayout()
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(saved))
        self.assertTrue(restored.secondaryVisible)
        self.assertEqual(restored.secondaryWidth, 340)
        self.assertEqual(restored._layouts["secondary"].to_dict(), self.workbench._layouts["secondary"].to_dict())
        self.assertTrue(
            restored.moveRegionGroupToRegion("secondary", outline_group.id, "editor", 1200, 700)
        )
        self.assertIn("outline", restored._layouts["editor"].items)
        self.assertEqual(restored._layouts["secondary"]._find_group("main").items, [notes_id])
        round_trip = full_workbench()
        self.assertTrue(round_trip.restoreLayout(restored.serializeLayout()))
        self.assertIn("outline", round_trip._layouts["editor"].items)
        self.assertEqual(round_trip._layouts["secondary"]._find_group("main").items, [notes_id])

    def test_primary_sidebar_position_keeps_secondary_opposite_and_persists(self):
        self.assertEqual(
            self.workbench.outerRegions,
            ["sidebar", "center", "secondary"],
        )
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setSidebarPosition("right")
        self.assertEqual(
            self.workbench.outerRegions,
            ["secondary", "center", "sidebar"],
        )

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.sidebarPosition, "right")
        self.assertEqual(restored.outerRegions, self.workbench.outerRegions)

    def test_unified_workbench_tree_composes_regions_and_panel_splits(self):
        tree = json.loads(self.workbench.workbenchLayoutJson)
        root = tree["root"]
        self.assertEqual(root["orientation"], "horizontal")
        self.assertEqual(
            [child.get("region", "center") for child in root["children"]],
            ["sidebar", "center", "secondary"],
        )
        center = root["children"][1]
        self.assertEqual(center["orientation"], "vertical")
        self.assertEqual([child["region"] for child in center["children"]], ["editor", "panel"])

        self.workbench.setSidebarPosition("right")
        self.workbench.setPanelPosition("left")
        tree = json.loads(self.workbench.workbenchLayoutJson)["root"]
        self.assertEqual(
            [child.get("region", "center") for child in tree["children"]],
            ["secondary", "center", "sidebar"],
        )
        self.assertEqual(tree["children"][1]["orientation"], "horizontal")
        self.assertEqual(
            [child["region"] for child in tree["children"][1]["children"]],
            ["panel", "editor"],
        )

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertEqual(restored.workbenchLayoutJson, self.workbench.workbenchLayoutJson)

    def test_workbench_schema_five_migrates_without_activity_bar_state(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 5
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        state = json.loads(restored.serializeLayout())
        self.assertEqual(state["version"], 15)
        self.assertNotIn("activity_bar", state)
        self.assertNotIn("catalog_order", state)

    def test_workbench_schema_six_migrates_primary_sidebar_position(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 6
        old_state.pop("sidebar_position")
        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.sidebarPosition, "left")
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_workbench_schema_seven_migrates_unified_region_tree(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 7
        old_state.pop("layout_tree")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.outerRegions, self.workbench.outerRegions)
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)
        self.assertTrue(json.loads(restored.serializeLayout())["layout_tree"]["root"])

    def test_workbench_schema_nine_migrates_hidden_view_state(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 9
        old_state.pop("hidden_items")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(json.loads(restored.hiddenViewsJson), [])
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_workbench_schema_thirteen_discards_obsolete_activity_and_catalog_state(self):
        legacy_catalog_item = {
            "id": "outline",
            "title": "Outline",
            "icon": "≡",
            "content": "Outline view content",
            "metadata": {"catalog_view_id": "outline"},
        }
        self.assertTrue(
            self.workbench.addDockItemFromJson(
                "sidebar", "main", json.dumps(legacy_catalog_item)
            )
        )
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 13
        old_state["activity_bar"] = {"visible": False, "position": "right"}
        old_state["catalog_order"] = ["extensions", "outline", "timeline"]
        old_state["regions"]["sidebar"]["items"]["explorer"].update(
            title="Explorer", content="Explorer file tree", icon="▣"
        )

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        state = json.loads(restored.serializeLayout())
        self.assertEqual(state["version"], 15)
        self.assertNotIn("activity_bar", state)
        self.assertNotIn("catalog_order", state)
        self.assertEqual(restored._layouts["sidebar"].items["explorer"].title, "Sidebar Tab 1")
        self.assertEqual(restored._layouts["sidebar"].items["explorer"].content, "")
        self.assertEqual(restored._layouts["sidebar"].items["outline"].title, "Dock Item")
        self.assertNotIn("catalog_view_id", restored._layouts["sidebar"].items["outline"].metadata)

    def test_workbench_schema_fourteen_migrates_previewless_dock_items(self):
        legacy = json.loads(self.workbench.serializeLayout())
        legacy["version"] = 14
        for region in legacy["regions"].values():
            region["version"] = 6
            for item in region["items"].values():
                item["preview"] = False
        legacy["regions"]["editor"]["items"]["readme"]["preview"] = True

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(legacy)))
        state = json.loads(restored.serializeLayout())
        self.assertEqual(state["version"], 15)
        self.assertTrue(all(
            "preview" not in item
            for region in state["regions"].values()
            for item in region["items"].values()
        ))

    def test_panel_position_order_and_dimensions_round_trip(self):
        self.workbench.setPanelPosition("left")
        self.assertEqual(self.workbench.centerRegions, ["panel", "editor"])
        self.workbench.setPanelPosition("right")
        self.assertEqual(self.workbench.centerRegions, ["editor", "panel"])
        self.workbench.setPanelExtent("width", 410)
        self.workbench.setPanelAlignment("justify")
        self.workbench.setPanelPosition("top")
        state = self.workbench.serializeLayout()

        restored = full_workbench()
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

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(self.workbench.serializeLayout()))
        self.assertTrue(restored.panelMaximized)
        self.assertEqual((restored.panelWidth, restored.panelHeight), original_sizes)
        restored.setRegionVisible("panel", False)
        self.assertFalse(restored.panelMaximized)
        restored.setPanelMaximized(True)
        self.assertFalse(restored.panelMaximized)

    def test_centered_editor_layout_is_transient_and_preserves_saved_dimensions(self):
        split_id = self.workbench.splitRegionGroup("editor", "main", "readme", "main", "horizontal", False)
        self.workbench._layouts["editor"].resize_split(split_id, [0.65, 0.35])
        saved = self.workbench.serializeLayout()
        sizes = list(self.workbench._layouts["editor"]._find_split(split_id).sizes)
        sidebar_width = self.workbench.sidebarWidth
        panel_height = self.workbench.panelHeight

        self.workbench.setCenteredEditorLayout(True)
        self.assertTrue(self.workbench.centeredEditorLayout)
        self.assertEqual(self.workbench.serializeLayout(), saved)
        self.workbench.setCenteredEditorLayout(False)
        self.assertFalse(self.workbench.centeredEditorLayout)
        self.assertEqual(self.workbench._layouts["editor"]._find_split(split_id).sizes, sizes)
        self.assertEqual(self.workbench.sidebarWidth, sidebar_width)
        self.assertEqual(self.workbench.panelHeight, panel_height)

    def test_reset_layout_restores_default_regions_and_dock_items(self):
        default = full_workbench().serializeLayout()
        self.workbench.setRegionVisible("secondary", True)
        self.workbench.setSidebarPosition("right")
        self.workbench.setPanelPosition("left")
        self.workbench.addRegionGroupItem("secondary", "main", "outline", "Secondary Tab")
        self.workbench.addRegionGroupItem("editor", "main", "", "Scratch")
        self.workbench.setItemVisible("sidebar", "search", False)
        self.assertNotEqual(self.workbench.serializeLayout(), default)

        self.assertTrue(self.workbench.resetLayout())
        self.assertEqual(self.workbench.serializeLayout(), default)

    def test_workbench_schema_two_migrates_panel_position_and_width(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 2
        old_state["sizes"].pop("panel_width")
        old_state.pop("panel_position")
        old_state.pop("panel_alignment")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.panelPosition, "bottom")
        self.assertEqual(restored.panelWidth, 320)

    def test_workbench_schema_three_migrates_panel_alignment(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 3
        old_state.pop("panel_alignment")

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertEqual(restored.panelAlignment, "center")
        self.assertFalse(restored.panelMaximized)
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_workbench_schema_four_migrates_panel_maximize_state(self):
        old_state = json.loads(self.workbench.serializeLayout())
        old_state["version"] = 4
        old_state.pop("panel_maximized")
        restored = full_workbench()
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

        restored = full_workbench()
        self.assertTrue(restored.restoreLayout(json.dumps(old_state)))
        self.assertFalse(restored.secondaryVisible)
        self.assertEqual(restored.secondaryWidth, 250)
        self.assertEqual(restored.tabRows("secondary"), [])
        self.assertEqual(json.loads(restored.serializeLayout())["version"], 15)

    def test_workbench_layout_round_trip_preserves_tabs_visibility_and_sizes(self):
        move_region_item(self.workbench, "sidebar", "source-control", 0)
        select_region_item(self.workbench, "editor", "readme")
        close_region_item(self.workbench, "panel", "output")
        self.workbench.setRegionVisible("sidebar", False)
        self.workbench.setRegionVisible("panel", False)
        self.workbench.setRegionSize("sidebar", 320)
        self.workbench.setRegionSize("panel", 275)
        self.workbench.setPanelPosition("left")
        self.workbench.setPanelExtent("width", 370)
        self.workbench.setPanelAlignment("right")

        restored = full_workbench()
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
        self.assertEqual(restored.activeEditorTitle, "Editor Tab 2")

    def test_corrupt_workbench_layout_is_rejected_without_partial_restore(self):
        original = self.workbench.serializeLayout()
        corrupt = json.loads(original)
        corrupt["sizes"]["sidebar_width"] = "wide"
        self.assertFalse(self.workbench.restoreLayout(json.dumps(corrupt)))
        self.assertEqual(self.workbench.serializeLayout(), original)
        corrupt = json.loads(original)
        corrupt["hidden_items"] = ["missing-item"]
        self.assertFalse(self.workbench.restoreLayout(json.dumps(corrupt)))
        self.assertEqual(self.workbench.serializeLayout(), original)
        corrupt = json.loads(original)
        corrupt["panel_alignment"] = "diagonal"
        self.assertFalse(self.workbench.restoreLayout(json.dumps(corrupt)))
        self.assertEqual(self.workbench.serializeLayout(), original)
        corrupt = json.loads(original)
        corrupt["layout_tree"]["root"]["children"].pop()
        self.assertFalse(self.workbench.restoreLayout(json.dumps(corrupt)))
        self.assertEqual(self.workbench.serializeLayout(), original)
        self.assertFalse(self.workbench.restoreLayout("not json"))
        self.assertFalse(self.workbench.restoreLayout('{"version":999}'))
        self.assertFalse(self.workbench.restoreLayout('{"version":NaN}'))
        self.assertEqual(self.workbench.serializeLayout(), original)


if __name__ == "__main__":
    unittest.main()
