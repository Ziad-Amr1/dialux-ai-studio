"""Requirement schema for lighting design checks.

Every target carries a tagged level so normative code values, project targets and
advisory preferences are never conflated (see docs/MCP_TOOL_SPECIFICATION.md).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

LEVELS = frozenset({"normative", "project-target", "advisory"})
METRICS = frozenset(
    {
        "illuminance_avg",
        "uniformity_u0",
        "ugr",
        "lpd_w_m2",
        "color_temperature_k",
        "color_rendering_index",
    }
)


class RequirementError(ValueError):
    """A requirement entry failed schema validation."""


@dataclass(frozen=True)
class Requirement:
    metric: str
    value: float
    unit: str
    level: str
    reference: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def parse_requirements(items: list[dict[str, Any]]) -> list[Requirement]:
    result: list[Requirement] = []
    for item in items:
        metric = str(item.get("metric") or "").strip()
        level = str(item.get("level") or "").strip()
        if metric not in METRICS:
            raise RequirementError(f"unknown metric: {metric!r}")
        if level not in LEVELS:
            raise RequirementError(f"invalid level: {level!r}")
        try:
            value = float(item["value"])
        except (KeyError, TypeError, ValueError) as exc:
            raise RequirementError(f"missing/invalid value for {metric!r}") from exc
        unit = str(item.get("unit") or "").strip()
        if not unit:
            raise RequirementError(f"missing unit for {metric!r}")
        result.append(
            Requirement(
                metric=metric,
                value=value,
                unit=unit,
                level=level,
                reference=item.get("reference"),
            )
        )
    return result
