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


SCHEMA_VERSION = 7
DOCK_TARGETS = ("sidebar", "secondary", "editor", "panel")


class LayoutError(ValueError):
    """Base class for invalid layout operations or serialized state."""


class LayoutFormatError(LayoutError):
    """Serialized layout is malformed or incompatible."""


def _new_id() -> str:
    return str(uuid.uuid4())


def dock_minimum(
    existing: Tuple[float, float], incoming: Tuple[float, float], orientation: str, splitter: float = 0,
) -> Tuple[float, float]:
    """Combine two pane minima for a tab merge or an adjacent split."""
    width, height = existing
    other_width, other_height = incoming
    if orientation == "horizontal":
        return width + splitter + other_width, max(height, other_height)
    if orientation == "vertical":
        return max(width, other_width), height + splitter + other_height
    return max(width, other_width), max(height, other_height)


def fits_dock_extent(minimum: Tuple[float, float], width: float, height: float) -> bool:
    """Zero indicates an unspecified dimension for programmatic commands."""
    try:
        return all(
            type(available) in (int, float) and math.isfinite(available)
            and (available == 0 or (available > 0 and available + 1e-7 >= required))
            for required, available in zip(minimum, (width, height))
        )
    except OverflowError:
        return False


@dataclass
class DockItem:
    """A dockable view/editor, identified independently of its title/location."""

    id: str
    title: str
    min_width: float = 0
    min_height: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    pinned: bool = False
    icon: str = ""
    content: str = ""
    close_behavior: str = "close"
    allowed_targets: List[str] = field(default_factory=lambda: list(DOCK_TARGETS))
    actions: List[Dict[str, Any]] = field(default_factory=list)
    supports_split: bool = False
    split_mode: str = "none"

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise LayoutError("dock item id must be a non-empty string")
        if not isinstance(self.title, str):
            raise LayoutError("dock item title must be a string")
        for name in ("min_width", "min_height"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise LayoutError("{} must be a finite non-negative number".format(name))
            try:
                valid = math.isfinite(value) and value >= 0
            except OverflowError:
                valid = False
            if not valid:
                raise LayoutError("{} must be a finite non-negative number".format(name))
        if not isinstance(self.metadata, dict):
            raise LayoutError("dock item metadata must be an object")
        if type(self.pinned) is not bool:
            raise LayoutError("pinned flag must be a boolean")
        if not isinstance(self.icon, str) or not isinstance(self.content, str):
            raise LayoutError("dock item icon and content must be strings")
        if self.close_behavior not in ("close", "hide", "none"):
            raise LayoutError("dock item close behavior must be close, hide, or none")
        if (
            not isinstance(self.allowed_targets, list)
            or any(not isinstance(target, str) or target not in DOCK_TARGETS for target in self.allowed_targets)
            or len(self.allowed_targets) != len(set(self.allowed_targets))
        ):
            raise LayoutError("dock item allowed targets must be unique known regions")
        if not isinstance(self.actions, list):
            raise LayoutError("dock item actions must be a list")
        action_ids = set()
        for action in self.actions:
            if not isinstance(action, dict):
                raise LayoutError("dock item actions must be objects")
            action_id = action.get("id")
            title = action.get("title")
            icon = action.get("icon", "")
            placement = action.get("placement", "toolbar")
            if not isinstance(action_id, str) or not action_id.strip() or action_id in action_ids:
                raise LayoutError("dock item action ids must be unique non-empty strings")
            if not isinstance(title, str) or not title.strip() or not isinstance(icon, str):
                raise LayoutError("dock item action title and icon must be strings")
            if placement not in ("toolbar", "overflow"):
                raise LayoutError("dock item action placement must be toolbar or overflow")
            action_ids.add(action_id)
        if type(self.supports_split) is not bool:
            raise LayoutError("supports_split must be a boolean")
        if self.split_mode not in ("none", "synchronized", "independent"):
            raise LayoutError("split mode must be none, synchronized, or independent")
        if not self.supports_split and self.split_mode != "none":
            raise LayoutError("split mode requires split-capable item")

    def validate_payload(self) -> None:
        """Check arbitrary host data before it enters a serializable layout."""
        try:
            json.dumps((self.metadata, self.actions), allow_nan=False, sort_keys=True)
        except (TypeError, ValueError, RecursionError) as error:
            raise LayoutError("item metadata and actions must be JSON-serializable") from error


@dataclass
class GroupNode:
    """A tab group with optional incoming-drop protection."""

    id: str = field(default_factory=_new_id)
    items: List[str] = field(default_factory=list)
    active_item: Optional[str] = None
    locked: bool = False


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
        for item in self.items.values():
            item.validate_payload()

    def add_item(self, item: DockItem, group_id: str, index: Optional[int] = None) -> None:
        """Register and place a new item in a group's tab sequence."""
        item.__post_init__()
        item.validate_payload()
        if item.id in self.items:
            raise LayoutError("duplicate dock item id: {}".format(item.id))
        if self._find_node(item.id) is not None:
            raise LayoutError("duplicate layout id: {}".format(item.id))
        group = self._find_group(group_id)
        if group.locked:
            raise LayoutError("target group is locked")
        requested = self._insertion_index(index, len(group.items))
        pinned_count = sum(1 for item_id in group.items if self.items[item_id].pinned)
        position = pinned_count if item.pinned else max(pinned_count, requested)
        self.items[item.id] = item
        group.items.insert(position, item.id)
        group.active_item = item.id
        self.validate()

    def remove_item(self, item_id: str) -> DockItem:
        """Remove an item; retain an empty root as a drop target and prune split children."""
        if item_id not in self.items:
            raise LayoutError("unknown dock item id: {}".format(item_id))
        group = self._find_item_group(item_id)
        removed_index = group.items.index(item_id)
        group.items.remove(item_id)
        if group.active_item == item_id:
            group.active_item = group.items[min(removed_index, len(group.items) - 1)] if group.items else None
        item = self.items.pop(item_id)
        if not group.items and group is not self.root:
            self._prune_empty_group(group.id)
        self.validate()
        return item

    def can_reorder_item(self, item_id: str, peer_ids: List[str]) -> bool:
        """A tab can only reorder among tabs on its side of the pin boundary."""
        item = self.items.get(item_id)
        return item is not None and any(
            peer_id != item_id and self.items[peer_id].pinned == item.pinned
            for peer_id in peer_ids
        )

    def move_item(self, item_id: str, target_group_id: str, index: Optional[int] = None) -> None:
        """Move/reorder an item, retaining an emptied root but pruning non-root groups."""
        source = self._find_item_group(item_id)
        target = self._find_group(target_group_id)
        item = self.items[item_id]
        if source is target:
            old_index = source.items.index(item_id)
            remaining = [existing for existing in source.items if existing != item_id]
            pinned_count = sum(1 for existing in remaining if self.items[existing].pinned)
            position = pinned_count if index is None and item.pinned else self._insertion_index(index, len(remaining))
            if (item.pinned and position > pinned_count) or (not item.pinned and position < pinned_count):
                raise LayoutError("tab reordering cannot cross the pinned-tab boundary")
            source.items.pop(old_index)
            source.items.insert(position, item_id)
            source.active_item = item_id
        else:
            if target.locked:
                raise LayoutError("target group is locked")
            target_pinned_count = sum(1 for existing in target.items if self.items[existing].pinned)
            requested = self._insertion_index(index, len(target.items))
            position = target_pinned_count if item.pinned else max(target_pinned_count, requested)
            source_index = source.items.index(item_id)
            source.items.remove(item_id)
            if source.active_item == item_id:
                source.active_item = source.items[min(source_index, len(source.items) - 1)] if source.items else None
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
        if item.pinned == pinned:
            return
        group.items.remove(item_id)
        item.pinned = pinned
        pinned_count = sum(1 for existing in group.items if self.items[existing].pinned)
        group.items.insert(pinned_count, item_id)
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

    def dock_item_to_split(
        self,
        item_id: str,
        target_group_id: str,
        new_group_id: str,
        orientation: str = "horizontal",
        before: bool = False,
    ) -> str:
        """Move an item into a target group and split it out atomically.

        This is the public operation for a tab dragged from one group onto a
        split edge in another. If either the move or split is invalid, the
        layout is restored to its original state and the validation error is
        re-raised.
        """
        if type(before) is not bool:
            raise LayoutError("split ordering flag must be a boolean")
        source = self._find_item_group(item_id)
        target = self._find_group(target_group_id)
        if source is target:
            return self.split_group(target_group_id, item_id, new_group_id, orientation, before)
        previous_root = copy.deepcopy(self.root)
        try:
            self.move_item(item_id, target_group_id)
            return self.split_group(
                target_group_id,
                item_id,
                new_group_id,
                orientation=orientation,
                before=before,
            )
        except LayoutError:
            self.root = previous_root
            raise

    def merge_groups(self, source_group_id: str, target_group_id: str, index: Optional[int] = None) -> None:
        """Append/move all source tabs into target, then remove the source group."""
        source = self._find_group(source_group_id)
        target = self._find_group(target_group_id)
        if source is target:
            raise LayoutError("cannot merge a group into itself")
        if target.locked:
            raise LayoutError("target group is locked")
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

    def set_group_locked(self, group_id: str, locked: bool) -> None:
        if type(locked) is not bool:
            raise LayoutError("group lock state must be a boolean")
        group = self._find_group(group_id)
        group.locked = locked
        self.validate()

    def swap_groups(self, first_group_id: str, second_group_id: str) -> None:
        """Swap two group nodes in the tree without changing their split ratios."""
        first = self._find_group(first_group_id)
        second = self._find_group(second_group_id)
        if first is second:
            raise LayoutError("cannot swap a group with itself")

        def swapped(node: LayoutNode) -> LayoutNode:
            if isinstance(node, GroupNode):
                if node is first:
                    return second
                if node is second:
                    return first
                return node
            return SplitNode(
                id=node.id,
                orientation=node.orientation,
                children=[swapped(child) for child in node.children],
                sizes=list(node.sizes),
            )

        previous_root = self.root
        self.root = swapped(self.root)
        try:
            self.validate()
        except LayoutError:
            self.root = previous_root
            raise

    def distribute_split(self, split_id: str, extent: Optional[float] = None) -> None:
        """Set all children of a split to equal proportions, respecting minima."""
        split = self._find_split(split_id)
        self.resize_split(split_id, [1.0] * len(split.children), extent)

    def neighboring_group(self, group_id: str, direction: str) -> Optional[str]:
        """Find the closest group in a direction using normalized tree geometry."""
        if direction not in ("left", "right", "up", "down"):
            raise LayoutError("direction must be left, right, up, or down")
        self._find_group(group_id)
        boxes = {}

        def visit(node: LayoutNode, x: float, y: float, width: float, height: float) -> None:
            if isinstance(node, GroupNode):
                boxes[node.id] = (x, y, width, height)
                return
            cursor = 0.0
            for child, size in zip(node.children, node.sizes):
                if node.orientation == "horizontal":
                    visit(child, x + width * cursor, y, width * size, height)
                else:
                    visit(child, x, y + height * cursor, width, height * size)
                cursor += size

        visit(self.root, 0.0, 0.0, 1.0, 1.0)
        source = boxes[group_id]
        source_x, source_y, source_width, source_height = source
        source_center_x = source_x + source_width / 2
        source_center_y = source_y + source_height / 2
        candidates = []
        for candidate_id, (x, y, width, height) in boxes.items():
            if candidate_id == group_id:
                continue
            center_x = x + width / 2
            center_y = y + height / 2
            if direction == "left":
                if center_x >= source_center_x:
                    continue
                distance = source_x - (x + width)
                overlap = min(source_y + source_height, y + height) - max(source_y, y)
                offset = abs(center_y - source_center_y)
            elif direction == "right":
                if center_x <= source_center_x:
                    continue
                distance = x - (source_x + source_width)
                overlap = min(source_y + source_height, y + height) - max(source_y, y)
                offset = abs(center_y - source_center_y)
            elif direction == "up":
                if center_y >= source_center_y:
                    continue
                distance = source_y - (y + height)
                overlap = min(source_x + source_width, x + width) - max(source_x, x)
                offset = abs(center_x - source_center_x)
            else:
                if center_y <= source_center_y:
                    continue
                distance = y - (source_y + source_height)
                overlap = min(source_x + source_width, x + width) - max(source_x, x)
                offset = abs(center_x - source_center_x)
            candidates.append((overlap <= 0, max(0.0, distance), offset, candidate_id))
        if not candidates:
            return None
        return min(candidates)[3]

    def resize_split(self, split_id: str, sizes: List[float], extent: Optional[float] = None) -> None:
        """Set split proportions, optionally enforcing child minimum sizes in pixels."""
        split = self._find_split(split_id)
        if len(sizes) != len(split.children):
            raise LayoutError("size count must match split child count")
        if any(isinstance(size, bool) or not isinstance(size, (int, float)) for size in sizes):
            raise LayoutError("split sizes must be finite positive numbers")
        try:
            values = [float(size) for size in sizes]
        except OverflowError as error:
            raise LayoutError("split sizes must be finite positive numbers") from error
        if any(not math.isfinite(size) or size <= 0 for size in values):
            raise LayoutError("split sizes must be finite positive numbers")
        largest = max(values)
        scaled = [size / largest for size in values]
        total = sum(scaled)
        normalized = [size / total for size in scaled]
        if any(size <= 0 for size in normalized):
            raise LayoutError("split size ratios must be positive")
        if extent is not None:
            if isinstance(extent, bool) or not isinstance(extent, (int, float)):
                raise LayoutError("extent must be a finite positive number")
            try:
                valid_extent = math.isfinite(extent) and extent > 0
            except OverflowError:
                valid_extent = False
            if not valid_extent:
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
                if type(node.locked) is not bool:
                    raise LayoutError("group lock state must be a boolean")
                if not isinstance(node.items, list):
                    raise LayoutError("group items must be a list")
                if node.items and node.active_item not in node.items:
                    raise LayoutError("non-empty group must select one of its items")
                if not node.items and node.active_item is not None:
                    raise LayoutError("empty group cannot have an active item")
                if not node.items and not is_root:
                    raise LayoutError("non-root groups cannot be empty")
                regular_seen = False
                for item_id in node.items:
                    if not isinstance(item_id, str) or item_id not in self.items:
                        raise LayoutError("group references an unknown dock item")
                    item = self.items[item_id]
                    if item.pinned and regular_seen:
                        raise LayoutError("pinned tabs must precede regular tabs")
                    if not item.pinned:
                        regular_seen = True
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
                    "icon": item.icon,
                    "content": item.content,
                    "close_behavior": item.close_behavior,
                    "allowed_targets": list(item.allowed_targets),
                    "actions": copy.deepcopy(item.actions),
                    "supports_split": item.supports_split,
                    "split_mode": item.split_mode,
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
            version = data.get("version")
            if type(version) is not int or version not in (1, 2, 3, 4, 5, 6, SCHEMA_VERSION):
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
                    icon=raw.get("icon", ""),
                    content=raw.get("content", ""),
                    close_behavior=raw.get("close_behavior", "close"),
                    allowed_targets=raw.get("allowed_targets", list(DOCK_TARGETS)),
                    actions=copy.deepcopy(raw.get("actions", [])),
                    supports_split=raw.get("supports_split", False),
                    split_mode=raw.get("split_mode", "none"),
                )
            root = cls._node_from_dict(data.get("root"))
            return cls(root, items)
        except LayoutError:
            raise
        except (KeyError, TypeError, ValueError, OverflowError, RecursionError) as error:
            raise LayoutFormatError("malformed layout data: {}".format(error)) from error

    @classmethod
    def from_json(cls, serialized: str) -> "DockLayout":
        try:
            return cls.from_dict(json.loads(serialized))
        except LayoutError:
            raise
        except (TypeError, ValueError, RecursionError) as error:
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
        """Remove an empty non-root group and collapse its one-child split ancestors."""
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
            return {
                "type": "group",
                "id": node.id,
                "items": list(node.items),
                "active_item": node.active_item,
                "locked": node.locked,
            }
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
            return GroupNode(
                id=data.get("id"),
                items=list(items),
                active_item=data.get("active_item"),
                locked=data.get("locked", False),
            )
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


@dataclass
class WorkbenchRegionNode:
    """A leaf in the workbench-wide tree that owns one region layout."""

    id: str
    region: str


@dataclass
class WorkbenchSplitNode:
    """A split in the workbench shell tree, above the per-region dock trees."""

    id: str
    orientation: str
    children: List[Union["WorkbenchRegionNode", "WorkbenchSplitNode"]]
    sizes: List[float]


WorkbenchTreeNode = Union[WorkbenchRegionNode, WorkbenchSplitNode]


class WorkbenchLayout:
    """Unified shell tree that composes the workbench's dock-region layouts."""

    REGIONS = frozenset(("sidebar", "secondary", "editor", "panel"))

    def __init__(self, regions: Dict[str, DockLayout], root: WorkbenchTreeNode) -> None:
        self.regions = regions
        self.root = root
        self.validate()

    @classmethod
    def from_preferences(
        cls,
        regions: Dict[str, DockLayout],
        sidebar_position: str,
        panel_position: str,
        sidebar_width: float,
        secondary_width: float,
        panel_width: float,
        panel_height: float,
        center_extent: float = 800.0,
    ) -> "WorkbenchLayout":
        if sidebar_position not in ("left", "right"):
            raise LayoutError("sidebar position is invalid")
        if panel_position not in ("bottom", "top", "left", "right"):
            raise LayoutError("panel position is invalid")
        dimensions = (sidebar_width, secondary_width, panel_width, panel_height, center_extent)
        if any(
            isinstance(size, bool) or not isinstance(size, (int, float))
            or not math.isfinite(size) or size <= 0
            for size in dimensions
        ):
            raise LayoutError("workbench layout dimensions must be finite and positive")
        left_region = "sidebar" if sidebar_position == "left" else "secondary"
        right_region = "secondary" if sidebar_position == "left" else "sidebar"
        panel_first = panel_position in ("left", "top")
        center_orientation = "horizontal" if panel_position in ("left", "right") else "vertical"
        panel_extent = panel_width if center_orientation == "horizontal" else panel_height
        center_children: List[WorkbenchTreeNode] = [
            WorkbenchRegionNode("region-panel", "panel"),
            WorkbenchRegionNode("region-editor", "editor"),
        ]
        if not panel_first:
            center_children.reverse()
        center_sizes = [panel_extent, center_extent]
        if not panel_first:
            center_sizes.reverse()
        center_total = sum(center_sizes)
        center_split = WorkbenchSplitNode(
            "split-center",
            center_orientation,
            center_children,
            [size / center_total for size in center_sizes],
        )
        outer_sizes = [
            sidebar_width if left_region == "sidebar" else secondary_width,
            center_extent + panel_extent,
            secondary_width if right_region == "secondary" else sidebar_width,
        ]
        outer_total = sum(outer_sizes)
        root = WorkbenchSplitNode(
            "split-workbench",
            "horizontal",
            [
                WorkbenchRegionNode("region-{}".format(left_region), left_region),
                center_split,
                WorkbenchRegionNode("region-{}".format(right_region), right_region),
            ],
            [size / outer_total for size in outer_sizes],
        )
        return cls(regions, root)

    @property
    def outer_region_order(self) -> List[str]:
        return [
            child.region if isinstance(child, WorkbenchRegionNode) else "center"
            for child in self.root.children
        ]

    @property
    def center_region_order(self) -> List[str]:
        center = next(
            child for child in self.root.children
            if isinstance(child, WorkbenchSplitNode)
        )
        return [child.region for child in center.children if isinstance(child, WorkbenchRegionNode)]

    def matches_preferences(self, sidebar_position: str, panel_position: str) -> bool:
        left_region = "sidebar" if sidebar_position == "left" else "secondary"
        right_region = "secondary" if sidebar_position == "left" else "sidebar"
        center_order = ["panel", "editor"] if panel_position in ("left", "top") else ["editor", "panel"]
        return (
            self.outer_region_order == [left_region, "center", right_region]
            and self.center_region_order == center_order
            and self.root.orientation == "horizontal"
            and isinstance(self.root.children[1], WorkbenchSplitNode)
            and self.root.children[1].orientation == (
                "horizontal" if panel_position in ("left", "right") else "vertical"
            )
        )

    def validate(self) -> None:
        if not isinstance(self.regions, dict) or set(self.regions) != self.REGIONS:
            raise LayoutError("workbench layout must contain all four dock regions")
        item_ids = set()
        for layout in self.regions.values():
            if not isinstance(layout, DockLayout):
                raise LayoutError("workbench regions must contain dock layouts")
            layout.validate()
            if item_ids.intersection(layout.items):
                raise LayoutError("dock item ids must be unique across workbench regions")
            item_ids.update(layout.items)

        node_ids = set()
        region_ids = []

        def visit(node: WorkbenchTreeNode) -> None:
            if not isinstance(node, (WorkbenchRegionNode, WorkbenchSplitNode)):
                raise LayoutError("workbench tree node type is invalid")
            if not isinstance(node.id, str) or not node.id.strip() or node.id in node_ids:
                raise LayoutError("workbench tree node ids must be unique non-empty strings")
            node_ids.add(node.id)
            if isinstance(node, WorkbenchRegionNode):
                if not isinstance(node.region, str) or node.region not in self.REGIONS:
                    raise LayoutError("workbench tree references an unknown region")
                region_ids.append(node.region)
                return
            if not isinstance(node, WorkbenchSplitNode):
                raise LayoutError("workbench tree node type is invalid")
            if node.orientation not in ("horizontal", "vertical"):
                raise LayoutError("workbench split orientation is invalid")
            if not isinstance(node.children, list) or len(node.children) < 2:
                raise LayoutError("workbench splits must have at least two children")
            if not isinstance(node.sizes, list) or len(node.sizes) != len(node.children):
                raise LayoutError("workbench split sizes must match the child count")
            if any(
                not isinstance(size, (int, float)) or isinstance(size, bool)
                or not math.isfinite(size) or size <= 0
                for size in node.sizes
            ) or not math.isclose(sum(node.sizes), 1.0, rel_tol=1e-7, abs_tol=1e-7):
                raise LayoutError("workbench split sizes must be positive proportions")
            for child in node.children:
                visit(child)

        visit(self.root)
        if set(region_ids) != self.REGIONS or len(region_ids) != len(self.REGIONS):
            raise LayoutError("workbench tree must contain every region exactly once")

    def to_dict(self) -> Dict[str, Any]:
        self.validate()
        return {"version": 1, "root": self._node_to_dict(self.root)}

    @classmethod
    def from_dict(cls, regions: Dict[str, DockLayout], data: Any) -> "WorkbenchLayout":
        if (
            not isinstance(data, dict)
            or set(data) != {"version", "root"}
            or type(data.get("version")) is not int
            or data.get("version") != 1
        ):
            raise LayoutFormatError("workbench tree schema is invalid")
        return cls(regions, cls._node_from_dict(data["root"]))

    @classmethod
    def _node_from_dict(cls, data: Any) -> WorkbenchTreeNode:
        if not isinstance(data, dict):
            raise LayoutFormatError("workbench tree node must be an object")
        kind = data.get("type")
        if kind == "region" and set(data) == {"type", "id", "region"}:
            return WorkbenchRegionNode(id=data["id"], region=data["region"])
        if kind == "split" and set(data) == {"type", "id", "orientation", "children", "sizes"}:
            if not isinstance(data["children"], list) or not isinstance(data["sizes"], list):
                raise LayoutFormatError("workbench split children and sizes must be lists")
            return WorkbenchSplitNode(
                id=data["id"],
                orientation=data["orientation"],
                children=[cls._node_from_dict(child) for child in data["children"]],
                sizes=list(data["sizes"]),
            )
        raise LayoutFormatError("workbench tree node is malformed")

    @classmethod
    def _node_to_dict(cls, node: WorkbenchTreeNode) -> Dict[str, Any]:
        if isinstance(node, WorkbenchRegionNode):
            return {"type": "region", "id": node.id, "region": node.region}
        return {
            "type": "split",
            "id": node.id,
            "orientation": node.orientation,
            "sizes": list(node.sizes),
            "children": [cls._node_to_dict(child) for child in node.children],
        }
