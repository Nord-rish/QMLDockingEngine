"""Host-configurable presentation density and motion preferences."""

import math
from collections.abc import Mapping
from typing import Dict, Optional

from PySide6.QtCore import QObject, Property, Signal, Slot


DEFAULT_DOCKING_METRICS = {
    "toolbarSpacing": {"regular": 6, "compact": 2},
    "sidebarHeadingLeftPadding": {"regular": 14, "compact": 10},
    "sidebarHeadingRightPadding": {"regular": 14, "compact": 10},
    "sidebarHeadingTopPadding": {"regular": 14, "compact": 8},
    "sidebarHeadingBottomPadding": {"regular": 10, "compact": 6},
    "sidebarHeadingFontSize": {"regular": 11, "compact": 11},
    "tabStripHeight": {"regular": 38, "compact": 30},
    "tabButtonHeight": {"regular": -1, "compact": 28},
    "tabButtonHorizontalPadding": {"regular": 12, "compact": 8},
    "tabButtonFontSize": {"regular": 14, "compact": 12},
    "tabActionButtonWidth": {"regular": -1, "compact": 26},
    "tabActionButtonHeight": {"regular": -1, "compact": 26},
    "addTabButtonHeight": {"regular": -1, "compact": 28},
    "contentCardSpacing": {"regular": 14, "compact": 8},
    "contentTitleFontSize": {"regular": 24, "compact": 20},
    "itemToolbarSpacing": {"regular": 4, "compact": 2},
    "horizontalTabSpacing": {"regular": 1, "compact": 0},
    "verticalTabSpacing": {"regular": 2, "compact": 0},
    "floatingWindowSpacing": {"regular": 4, "compact": 0},
    "floatingTabSpacing": {"regular": 1, "compact": 0},
    "workbenchSplitterThickness": {"regular": 6, "compact": 6},
    "panelSplitterThickness": {"regular": 6, "compact": 6},
    "nestedSplitterThickness": {"regular": 6, "compact": 6},
}


def _validate_metrics(metrics: Optional[Mapping]) -> Dict[str, Dict[str, float]]:
    if metrics is None:
        return {}
    if not isinstance(metrics, Mapping):
        raise TypeError("metrics must be a mapping")

    validated = {}
    for name, modes in metrics.items():
        if name not in DEFAULT_DOCKING_METRICS:
            raise ValueError("unknown docking metric: {}".format(name))
        if not isinstance(modes, Mapping) or not modes:
            raise TypeError("each docking metric must map density names to numbers")
        if any(density not in ("regular", "compact") for density in modes):
            raise ValueError("docking metric density must be regular or compact")
        values = {}
        for density, value in modes.items():
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < -1
            ):
                raise ValueError("docking metric values must be finite and at least -1")
            values[density] = float(value)
        validated[name] = values
    return validated


class DockingPresentation(QObject):
    """Presentation settings supplied by the embedding host, not layout state.

    A host can override metrics by density. A regular-only override is also
    used in compact mode; compact-only overrides leave the regular library
    default unchanged. ``-1`` retains Qt Quick Controls' implicit sizing for
    metrics whose regular default delegates sizing to Qt.
    """

    densityChanged = Signal()
    metricsChanged = Signal()
    reducedMotionChanged = Signal()

    def __init__(
        self,
        parent: QObject = None,
        *,
        density: str = "regular",
        metrics: Optional[Mapping] = None,
        reduced_motion: bool = False,
    ) -> None:
        super().__init__(parent)
        if density not in ("regular", "compact"):
            raise ValueError("density must be regular or compact")
        if type(reduced_motion) is not bool:
            raise TypeError("reduced_motion must be a boolean")
        self._density = density
        self._metrics_overrides = _validate_metrics(metrics)
        self._reduced_motion = reduced_motion

    @Property(str, notify=densityChanged)
    def density(self) -> str:
        return self._density

    @Property(bool, notify=densityChanged)
    def compactMode(self) -> bool:
        return self._density == "compact"

    @Property(bool, notify=reducedMotionChanged)
    def reducedMotion(self) -> bool:
        return self._reduced_motion

    @Property("QVariantMap", notify=metricsChanged)
    def metrics(self) -> dict:
        resolved = {}
        for name, defaults in DEFAULT_DOCKING_METRICS.items():
            overrides = self._metrics_overrides.get(name, {})
            if self._density in overrides:
                value = overrides[self._density]
            elif self._density == "compact" and "regular" in overrides:
                value = overrides["regular"]
            else:
                value = defaults[self._density]
            resolved[name] = value
        return resolved

    @Slot(str)
    def setDensity(self, density: str) -> None:
        if density not in ("regular", "compact") or density == self._density:
            return
        self._density = density
        self.densityChanged.emit()
        self.metricsChanged.emit()

    @Slot(bool)
    def setCompactMode(self, compact: bool) -> None:
        self.setDensity("compact" if compact else "regular")

    @Slot(bool)
    def setReducedMotion(self, reduced: bool) -> None:
        reduced = bool(reduced)
        if self._reduced_motion == reduced:
            return
        self._reduced_motion = reduced
        self.reducedMotionChanged.emit()
