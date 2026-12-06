"""UI-independent state and operations for a dock layout.

The model deliberately knows nothing about Qt.  QML can observe or adapt this
state without making presentation objects the source of truth.
"""

from __future__ import annotations

import copy
import json
import math
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union


SCHEMA_VERSION = 2


class LayoutError(ValueError):
    """Base class for invalid layout operations or serialized state."""


class LayoutFormatError(LayoutError):
    """Serialized layout is malformed or incompatible."""


def _new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class DockItem:
    """A dockable view/editor, identified independently of its title/location."""

    id: str
    title: str
    min_width: float = 0
    min_height: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    pinned: bool = False
    preview: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise LayoutError("dock item id must be a non-empty string")
        if not isinstance(self.title, str):
            raise LayoutError("dock item title must be a string")
        for name in ("min_width", "min_height"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise LayoutError("{} must be a finite non-negative number".format(name))
            if not math.isfinite(value) or value < 0:
                raise LayoutError("{} must be a finite non-negative number".format(name))
        if not isinstance(self.metadata, dict):
            raise LayoutError("dock item metadata must be an object")
        if type(self.pinned) is not bool or type(self.preview) is not bool:
            raise LayoutError("pinned and preview flags must be booleans")
        if self.pinned and self.preview:
            raise LayoutError("a dock item cannot be pinned and preview at the same time")


@dataclass
class GroupNode:
    """A tab group; exactly one member is active when the group is non-empty."""

    id: str = field(default_factory=_new_id)
    items: List[str] = field(default_factory=list)
    active_item: Optional[str] = None


@dataclass
class SplitNode:
    """A split whose sizes are normalized proportions (left-right/top-bottom)."""

    id: str = field(default_factory=_new_id)
    orientation: str = "horizontal"
    children: List[Union["GroupNode", "SplitNode"]] = field(default_factory=list)
    sizes: List[float] = field(default_factory=list)


LayoutNode = Union[GroupNode, SplitNode]


class DockLayout:
    """Mutable dock tree with validated, transactional public mutations."""

    def __init__(self, root: Optional[LayoutNode] = None, items: Optional[Dict[str, DockItem]] = None) -> None:
        self.root: LayoutNode = root if root is not None else GroupNode(id="main")
        self.items: Dict[str, DockItem] = dict(items or {})
        self.validate()

    def add_item(self, item: DockItem, group_id: str, index: Optional[int] = None) -> None:
        """Register and place a new item in a group's tab sequence."""
        item.__post_init__()
        if item.id in self.items:
            raise LayoutError("duplicate dock item id: {}".format(item.id))
        if self._find_node(item.id) is not None:
            raise LayoutError("duplicate layout id: {}".format(item.id))
        group = self._find_group(group_id)
        if item.preview and any(self.items[item_id].preview for item_id in group.items):
            raise LayoutError("a group can contain at most one preview item")
        requested = self._insertion_index(index, len(group.items))
        pinned_count = sum(1 for item_id in group.items if self.items[item_id].pinned)
        position = pinned_count if item.pinned or item.preview else max(pinned_count, requested)
        self.items[item.id] = item
        group.items.insert(position, item.id)
        group.active_item = item.id
        self.validate()

    def remove_item(self, item_id: str) -> DockItem:
        """Remove an item, pruning empty groups and redundant split branches."""
        if item_id not in self.items:
            raise LayoutError("unknown dock item id: {}".format(item_id))
        group = self._find_item_group(item_id)
        group.items.remove(item_id)
        if group.active_item == item_id:
            group.active_item = group.items[min(len(group.items) - 1, 0)] if group.items else None
        item = self.items.pop(item_id)
        if not group.items and group is not self.root:
            self._prune_empty_group(group.id)
        self.validate()
        return item

    def move_item(self, item_id: str, target_group_id: str, index: Optional[int] = None) -> None:
        """Move an item between groups or reorder it in its existing group."""
        source = self._find_item_group(item_id)
        target = self._find_group(target_group_id)
        item = self.items[item_id]
        if source is target:
            old_index = source.items.index(item_id)
            remaining = [existing for existing in source.items if existing != item_id]
            pinned_count = sum(1 for existing in remaining if self.items[existing].pinned)
            position = pinned_count if index is None and (item.pinned or item.preview) else self._insertion_index(index, len(remaining))
            if (item.pinned and position > pinned_count) or (not item.pinned and position < pinned_count):
                raise LayoutError("tab reordering cannot cross the pinned-tab boundary")
            source.items.pop(old_index)
            source.items.insert(position, item_id)
            source.active_item = item_id
        else:
            if item.preview and any(self.items[existing].preview for existing in target.items):
                raise LayoutError("target group already has a preview item")
            target_pinned_count = sum(1 for existing in target.items if self.items[existing].pinned)
            requested = self._insertion_index(index, len(target.items))
            position = target_pinned_count if item.pinned or item.preview else max(target_pinned_count, requested)
            source.items.remove(item_id)
            if source.active_item == item_id:
                source.active_item = source.items[min(len(source.items) - 1, 0)] if source.items else None
            target.items.insert(position, item_id)
            target.active_item = item_id
            if not source.items and source is not self.root:
                self._prune_empty_group(source.id)
        self.validate()

    def set_pinned(self, item_id: str, pinned: bool = True) -> None:
        if type(pinned) is not bool:
            raise LayoutError("pinned flag must be a boolean")
        if item_id not in self.items:
            raise LayoutError("unknown dock item id: {}".format(item_id))
        item = self.items[item_id]
        group = self._find_item_group(item_id)
        if item.pinned == pinned and not item.preview:
            return
        group.items.remove(item_id)
        item.pinned = pinned
        if pinned:
            item.preview = False
        pinned_count = sum(1 for existing in group.items if self.items[existing].pinned)
        group.items.insert(pinned_count, item_id)
        self.validate()

    def promote_preview(self, item_id: str) -> None:
        if item_id not in self.items:
            raise LayoutError("unknown dock item id: {}".format(item_id))
        self.items[item_id].preview = False
        self.validate()

    def replace_preview(self, group_id: str, item: DockItem) -> None:
        """Open/replace a group's transient preview, or add it if none exists."""
        item.__post_init__()
        if item.id in self.items or self._find_node(item.id) is not None:
            raise LayoutError("duplicate dock item id: {}".format(item.id))
        group = self._find_group(group_id)
        item.pinned = False
        item.preview = True
        preview_ids = [existing for existing in group.items if self.items[existing].preview]
        if not preview_ids:
            self.add_item(item, group_id)
            return

        old_id = preview_ids[0]
        index = group.items.index(old_id)
        group.items[index] = item.id
        self.items.pop(old_id)
        self.items[item.id] = item
        group.active_item = item.id
        self.validate()

    def select_item(self, group_id: str, item_id: str) -> None:
        group = self._find_group(group_id)
        if item_id not in group.items:
            raise LayoutError("item {} is not in group {}".format(item_id, group_id))
        group.active_item = item_id
        self.validate()

    def split_group(
        self,
        group_id: str,
        item_id: str,
        new_group_id: str,
        orientation: str = "horizontal",
        before: bool = False,
    ) -> str:
        """Move one tab to a new adjacent group and return the split node id."""
        if orientation not in ("horizontal", "vertical"):
            raise LayoutError("orientation must be 'horizontal' or 'vertical'")
        source = self._find_group(group_id)
        if item_id not in source.items:
            raise LayoutError("item {} is not in group {}".format(item_id, group_id))
        if len(source.items) < 2:
            raise LayoutError("splitting a group must leave at least one source tab")
        if not isinstance(new_group_id, str) or not new_group_id.strip():
            raise LayoutError("new group id must be a non-empty string")
        if self._find_node(new_group_id) is not None or new_group_id in self.items:
            raise LayoutError("duplicate layout id: {}".format(new_group_id))

        new_group = GroupNode(id=new_group_id, items=[item_id], active_item=item_id)
        source.items.remove(item_id)
        if source.active_item == item_id:
            source.active_item = source.items[0]
        split = SplitNode(
            orientation=orientation,
            children=[new_group, source] if before else [source, new_group],
            sizes=[0.5, 0.5],
        )
        self._replace_node(source.id, split)
        self.validate()
        return split.id

    def merge_groups(self, source_group_id: str, target_group_id: str, index: Optional[int] = None) -> None:
        """Append/move all source tabs into target, then remove the source group."""
        source = self._find_group(source_group_id)
        target = self._find_group(target_group_id)
        if source is target:
            raise LayoutError("cannot merge a group into itself")
        if sum(1 for item_id in source.items + target.items if self.items[item_id].preview) > 1:
            raise LayoutError("merged group would contain multiple preview items")
        position = self._insertion_index(index, len(target.items))
        moved = list(source.items)
        target.items[position:position] = moved
        target.items.sort(key=lambda item_id: not self.items[item_id].pinned)
        if moved:
            target.active_item = moved[-1]
        source.items.clear()
        source.active_item = None
        self._prune_empty_group(source.id)
        self.validate()

    def resize_split(self, split_id: str, sizes: List[float], extent: Optional[float] = None) -> None:
        """Set split proportions, optionally enforcing child minimum sizes in pixels."""
        split = self._find_split(split_id)
        if len(sizes) != len(split.children):
            raise LayoutError("size count must match split child count")
        if any(isinstance(size, bool) or not isinstance(size, (int, float)) for size in sizes):
            raise LayoutError("split sizes must be finite positive numbers")
        values = [float(size) for size in sizes]
        if any(not math.isfinite(size) or size <= 0 for size in values):
            raise LayoutError("split sizes must be finite positive numbers")
        largest = max(values)
        scaled = [size / largest for size in values]
        total = sum(scaled)
        normalized = [size / total for size in scaled]
        if extent is not None:
            if isinstance(extent, bool) or not isinstance(extent, (int, float)):
                raise LayoutError("extent must be a finite positive number")
            if not math.isfinite(extent) or extent <= 0:
                raise LayoutError("extent must be a finite positive number")
            minimums = [self._minimum(child, split.orientation)[0] for child in split.children]
            if sum(minimums) > extent + 1e-9:
                raise LayoutError("available extent is smaller than the children minimum sizes")
            actual = [size * extent for size in normalized]
            if any(size + 1e-9 < minimum for size, minimum in zip(actual, minimums)):
                raise LayoutError("resize would violate a child minimum size")
        split.sizes = normalized
        self.validate()

    def validate(self) -> None:
        """Raise LayoutError unless the complete tree and item registry are sound."""
        if not isinstance(self.root, (GroupNode, SplitNode)):
            raise LayoutError("root must be a group or split")
        node_ids = set()
        occurrences: Dict[str, int] = {}
        seen_objects = set()

        def visit(node: LayoutNode, is_root: bool = False) -> None:
            identity = id(node)
            if identity in seen_objects:
                raise LayoutError("layout tree contains a cycle or shared node")
            seen_objects.add(identity)
            if not isinstance(node.id, str) or not node.id.strip():
                raise LayoutError("layout node id must be a non-empty string")
            if node.id in node_ids or node.id in self.items:
                raise LayoutError("duplicate layout id: {}".format(node.id))
            node_ids.add(node.id)
            if isinstance(node, GroupNode):
                if not isinstance(node.items, list):
                    raise LayoutError("group items must be a list")
                if node.items and node.active_item not in node.items:
                    raise LayoutError("non-empty group must select one of its items")
                if not node.items and node.active_item is not None:
                    raise LayoutError("empty group cannot have an active item")
                if not node.items and not is_root:
                    raise LayoutError("non-root groups cannot be empty")
                regular_seen = False
                preview_count = 0
                for item_id in node.items:
                    if not isinstance(item_id, str) or item_id not in self.items:
                        raise LayoutError("group references an unknown dock item")
                    item = self.items[item_id]
                    if item.pinned and regular_seen:
                        raise LayoutError("pinned tabs must precede regular tabs")
                    if not item.pinned:
                        regular_seen = True
                    if item.preview:
                        preview_count += 1
                        if preview_count > 1:
                            raise LayoutError("a group can contain at most one preview item")
                    occurrences[item_id] = occurrences.get(item_id, 0) + 1
            else:
                if node.orientation not in ("horizontal", "vertical"):
                    raise LayoutError("split orientation must be horizontal or vertical")
                if not isinstance(node.children, list) or len(node.children) < 2:
                    raise LayoutError("split nodes must have at least two children")
                if len(node.sizes) != len(node.children):
                    raise LayoutError("split sizes must match child count")
                if any(not isinstance(size, (int, float)) or isinstance(size, bool) or
                       not math.isfinite(size) or size <= 0 for size in node.sizes):
                    raise LayoutError("split sizes must be finite positive numbers")
                if not math.isclose(sum(node.sizes), 1.0, rel_tol=1e-7, abs_tol=1e-7):
                    raise LayoutError("split sizes must sum to 1")
                for child in node.children:
                    if not isinstance(child, (GroupNode, SplitNode)):
                        raise LayoutError("split child must be a group or split")
                    visit(child)

        visit(self.root, is_root=True)
        if not isinstance(self.items, dict):
            raise LayoutError("item registry must be an object")
        for item_id, item in self.items.items():
            if not isinstance(item, DockItem) or item_id != item.id:
                raise LayoutError("item registry key must match a DockItem id")
            # Reuse the public value checks in case an item was mutated directly.
            item.__post_init__()
            if occurrences.get(item_id, 0) != 1:
                raise LayoutError("each registered item must occur in exactly one group")
        if set(occurrences) != set(self.items):
            raise LayoutError("layout references and registered items do not match")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return {
            "version": SCHEMA_VERSION,
            "items": {
                item_id: {
                    "title": item.title,
                    "min_width": item.min_width,
                    "min_height": item.min_height,
                    "metadata": copy.deepcopy(item.metadata),
                    "pinned": item.pinned,
                    "preview": item.preview,
                }
                for item_id, item in self.items.items()
            },
            "root": self._node_to_dict(self.root),
        }

    def to_json(self) -> str:
        try:
            return json.dumps(self.to_dict(), allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as error:
            raise LayoutError("layout contains non-JSON-serializable item metadata") from error

    @classmethod
    def from_dict(cls, data: Any) -> "DockLayout":
        try:
            if not isinstance(data, dict):
                raise LayoutFormatError("layout must be a JSON object")
            if data.get("version") not in (1, SCHEMA_VERSION):
                raise LayoutFormatError("unsupported layout schema version")
            raw_items = data.get("items")
            if not isinstance(raw_items, dict):
                raise LayoutFormatError("items must be an object")
            items = {}
            for item_id, raw in raw_items.items():
                if not isinstance(raw, dict):
                    raise LayoutFormatError("item data must be an object")
                items[item_id] = DockItem(
                    id=item_id,
                    title=raw.get("title"),
                    min_width=raw.get("min_width", 0),
                    min_height=raw.get("min_height", 0),
                    metadata=raw.get("metadata", {}),
                    pinned=raw.get("pinned", False),
                    preview=raw.get("preview", False),
                )
            root = cls._node_from_dict(data.get("root"))
            return cls(root, items)
        except LayoutError:
            raise
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            raise LayoutFormatError("malformed layout data: {}".format(error)) from error

    @classmethod
    def from_json(cls, serialized: str) -> "DockLayout":
        try:
            return cls.from_dict(json.loads(serialized))
        except LayoutError:
            raise
        except (TypeError, ValueError) as error:
            raise LayoutFormatError("invalid layout JSON: {}".format(error)) from error

    @classmethod
    def from_json_or_default(cls, serialized: str) -> "DockLayout":
        """Restore valid state, falling back to an empty usable layout on failure."""
        try:
            return cls.from_json(serialized)
        except (LayoutError, TypeError, ValueError):
            return cls()

    def minimum_size(self, node_id: Optional[str] = None) -> Tuple[float, float]:
        """Return the required (width, height) for the root or a named subtree."""
        node = self.root if node_id is None else self._find_node(node_id)
        if node is None:
            raise LayoutError("unknown layout node id: {}".format(node_id))
        return self._minimum(node, "horizontal")[1]

    @staticmethod
    def _insertion_index(index: Optional[int], length: int) -> int:
        if index is None:
            return length
        if isinstance(index, bool) or not isinstance(index, int) or index < 0 or index > length:
            raise LayoutError("tab index is out of range")
        return index

    def _minimum(self, node: LayoutNode, axis: str) -> Tuple[float, Tuple[float, float]]:
        if isinstance(node, GroupNode):
            width = max((self.items[item].min_width for item in node.items), default=0)
            height = max((self.items[item].min_height for item in node.items), default=0)
        else:
            child_sizes = [self._minimum(child, node.orientation)[1] for child in node.children]
            if node.orientation == "horizontal":
                width = sum(size[0] for size in child_sizes)
                height = max(size[1] for size in child_sizes)
            else:
                width = max(size[0] for size in child_sizes)
                height = sum(size[1] for size in child_sizes)
        along = width if axis == "horizontal" else height
        return along, (width, height)

    def _find_group(self, group_id: str) -> GroupNode:
        node = self._find_node(group_id)
        if not isinstance(node, GroupNode):
            raise LayoutError("unknown group id: {}".format(group_id))
        return node

    def _find_split(self, split_id: str) -> SplitNode:
        node = self._find_node(split_id)
        if not isinstance(node, SplitNode):
            raise LayoutError("unknown split id: {}".format(split_id))
        return node

    def _find_node(self, node_id: str) -> Optional[LayoutNode]:
        def find(node: LayoutNode) -> Optional[LayoutNode]:
            if node.id == node_id:
                return node
            if isinstance(node, SplitNode):
                for child in node.children:
                    result = find(child)
                    if result is not None:
                        return result
            return None
        return find(self.root)

    def _find_item_group(self, item_id: str) -> GroupNode:
        def find(node: LayoutNode) -> Optional[GroupNode]:
            if isinstance(node, GroupNode):
                return node if item_id in node.items else None
            for child in node.children:
                result = find(child)
                if result is not None:
                    return result
            return None
        result = find(self.root)
        if result is None:
            raise LayoutError("unknown dock item id: {}".format(item_id))
        return result

    def _replace_node(self, node_id: str, replacement: LayoutNode) -> None:
        if self.root.id == node_id:
            self.root = replacement
            return
        def replace(parent: LayoutNode) -> bool:
            if not isinstance(parent, SplitNode):
                return False
            for index, child in enumerate(parent.children):
                if child.id == node_id:
                    parent.children[index] = replacement
                    return True
                if replace(child):
                    return True
            return False
        if not replace(self.root):
            raise LayoutError("unknown layout node id: {}".format(node_id))

    def _prune_empty_group(self, group_id: str) -> None:
        if self.root.id == group_id:
            return

        def prune(parent: SplitNode) -> bool:
            for index, child in enumerate(parent.children):
                if child.id == group_id:
                    del parent.children[index]
                    del parent.sizes[index]
                    if len(parent.children) == 1:
                        self._replace_node(parent.id, parent.children[0])
                    else:
                        total = sum(parent.sizes)
                        parent.sizes = [size / total for size in parent.sizes]
                    return True
                if isinstance(child, SplitNode) and prune(child):
                    return True
            return False

        if isinstance(self.root, SplitNode):
            prune(self.root)

    @staticmethod
    def _node_to_dict(node: LayoutNode) -> Dict[str, Any]:
        if isinstance(node, GroupNode):
            return {"type": "group", "id": node.id, "items": list(node.items), "active_item": node.active_item}
        return {
            "type": "split",
            "id": node.id,
            "orientation": node.orientation,
            "sizes": list(node.sizes),
            "children": [DockLayout._node_to_dict(child) for child in node.children],
        }

    @staticmethod
    def _node_from_dict(data: Any) -> LayoutNode:
        if not isinstance(data, dict):
            raise LayoutFormatError("layout node must be an object")
        kind = data.get("type")
        if kind == "group":
            items = data.get("items")
            if not isinstance(items, list):
                raise LayoutFormatError("group items must be a list")
            return GroupNode(id=data.get("id"), items=list(items), active_item=data.get("active_item"))
        if kind == "split":
            children = data.get("children")
            sizes = data.get("sizes")
            if not isinstance(children, list) or not isinstance(sizes, list):
                raise LayoutFormatError("split children and sizes must be lists")
            return SplitNode(
                id=data.get("id"),
                orientation=data.get("orientation"),
                children=[DockLayout._node_from_dict(child) for child in children],
                sizes=list(sizes),
            )
        raise LayoutFormatError("unknown layout node type")
