"""Luminaire placement proposal engine (interior + exterior).

Produces *proposals only* in a neutral coordinate frame (metres, origin at area corner).
It never writes into DIALux, never claims native results, and tags every output
``provenance: external-proposal`` so it cannot be mistaken for a DIALux calculation.
Execution in DIALux remains a gated, approval-bound write operation (Phases 4-6).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Literal

PROVENANCE = "external-proposal"
STRATEGIES = ("grid", "perimeter", "exterior_street")
Surface = Literal["interior", "exterior"]


class LayoutError(ValueError):
    """The placement request is invalid."""

@dataclass(frozen=True)
class Area:
    width_m: float
    length_m: float
    name: str = "Area"
    surface: Surface = "interior"

    def __post_init__(self) -> None:
        if self.width_m <= 0 or self.length_m <= 0:
            raise LayoutError("area width and length must be > 0")
        if self.surface not in ("interior", "exterior"):
            raise LayoutError(f"invalid surface: {self.surface!r}")


@dataclass(frozen=True)
class Placement:
    index: int
    x_m: float
    y_m: float
    z_m: float
    row: int
    column: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Proposal:
    area: dict
    strategy: str
    spacing_m: float
    mounting_height_m: float
    placements: list[Placement] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    requires_approval: bool = True
    native_dialux: bool = False
    provenance: str = PROVENANCE

    @property
    def count(self) -> int:
        return len(self.placements)

    def to_dict(self) -> dict:
        return {
            "area": self.area,
            "strategy": self.strategy,
            "spacing_m": self.spacing_m,
            "mounting_height_m": self.mounting_height_m,
            "count": len(self.placements),
            "placements": [p.to_dict() for p in self.placements],
            "warnings": self.warnings,
            "requires_approval": self.requires_approval,
            "native_dialux": self.native_dialux,
            "provenance": self.provenance,
        }


def _axis_positions(extent: float, spacing: float, margin: float) -> list[float]:
    usable = extent - 2 * margin
    if usable <= 0:
        return []
    count = max(1, int(math.floor(usable / spacing)) + 1)
    if count == 1:
        return [round(extent / 2, 3)]
    step = usable / (count - 1)
    return [round(margin + i * step, 3) for i in range(count)]


def propose_layout(
    area: Area,
    *,
    strategy: str = "grid",
    spacing_m: float = 3.0,
    mounting_height_m: float = 3.0,
    margin_m: float | None = None,
) -> Proposal:
    """Compute a luminaire placement proposal for the given rectangular area."""
    if strategy not in STRATEGIES:
        raise LayoutError(f"unknown strategy: {strategy!r}")
    if spacing_m <= 0 or mounting_height_m < 0:
        raise LayoutError("spacing_m must be > 0 and mounting_height_m >= 0")
    if strategy == "exterior_street" and area.surface != "exterior":
        raise LayoutError("exterior_street strategy requires an exterior area")

    margin = spacing_m / 2 if margin_m is None else margin_m
    if margin < 0 or 2 * margin >= min(area.width_m, area.length_m):
        raise LayoutError("margin_m too large for area")

    placements: list[Placement] = []
    warnings: list[str] = []

    if strategy == "grid":
        xs = _axis_positions(area.width_m, spacing_m, margin)
        ys = _axis_positions(area.length_m, spacing_m, margin)
        for r, y in enumerate(ys):
            for c, x in enumerate(xs):
                placements.append(Placement(len(placements), x, y, mounting_height_m, r, c))
    elif strategy == "perimeter":
        xs = _axis_positions(area.width_m, spacing_m, margin)
        ys = _axis_positions(area.length_m, spacing_m, margin)
        seen: set[tuple[float, float]] = set()
        ordered = (
            [(x, ys[0]) for x in xs]
            + [(x, ys[-1]) for x in xs]
            + [(xs[0], y) for y in ys]
            + [(xs[-1], y) for y in ys]
        )
        for x, y in ordered:
            key = (x, y)
            if key in seen:
                continue
            seen.add(key)
            placements.append(
                Placement(len(placements), x, y, mounting_height_m, 0, len(placements))
            )
    else:  # exterior_street: two rows of poles along the long axis
        xs = _axis_positions(area.width_m, spacing_m, margin)
        rows_y = [
            round(area.length_m * 0.15, 3),
            round(area.length_m * 0.85, 3),
        ]
        for r, y in enumerate(rows_y):
            for c, x in enumerate(xs):
                placements.append(Placement(len(placements), x, y, mounting_height_m, r, c))

    if not placements:
        warnings.append("no placements fit inside the area with the given spacing/margin")
    if spacing_m > mounting_height_m * 3 and strategy == "exterior_street":
        warnings.append("pole spacing exceeds 3x mounting height; check uniformity")

    return Proposal(
        area={
            "name": area.name,
            "width_m": area.width_m,
            "length_m": area.length_m,
            "surface": area.surface,
        },
        strategy=strategy,
        spacing_m=spacing_m,
        mounting_height_m=mounting_height_m,
        placements=placements,
        warnings=warnings,
    )
