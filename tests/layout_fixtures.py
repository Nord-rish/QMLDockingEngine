"""Deterministic workbench layouts used as serialization regressions."""


try:
    from .workbench_test_support import full_workbench
except ImportError:
    from workbench_test_support import full_workbench


def default_layout_fixture():
    return full_workbench().serializeLayout()


def nested_multi_region_layout_fixture():
    workbench = full_workbench()

    editor = workbench._layouts["editor"]
    editor.split_group("main", "readme", "editor-readme", "horizontal", False)
    editor.root.id = "editor-split"
    editor.resize_split(editor.root.id, [0.58, 0.42])

    sidebar = workbench._layouts["sidebar"]
    sidebar.split_group("main", "search", "sidebar-search", "vertical", False)
    sidebar.root.id = "sidebar-split"
    sidebar.resize_split(sidebar.root.id, [0.62, 0.38])

    panel = workbench._layouts["panel"]
    panel.split_group("main", "problems", "panel-problems", "horizontal", False)
    panel.root.id = "panel-split"
    panel.resize_split(panel.root.id, [0.7, 0.3])

    workbench.setRegionVisible("secondary", True)
    workbench.setRegionSize("secondary", 340)
    workbench.setSidebarPosition("right")
    workbench.setPanelPosition("top")
    workbench.setPanelExtent("height", 280)
    workbench.addRegionGroupItem("secondary", "main", "secondary-tab", "Secondary Tab")
    workbench.selectRegionGroupItem("editor", "main", "readme")
    return workbench.serializeLayout()


def restored_layout_fixture():
    restored = full_workbench()
    if not restored.restoreLayout(nested_multi_region_layout_fixture()):
        raise AssertionError("nested multi-region fixture should restore")
    return restored.serializeLayout()
