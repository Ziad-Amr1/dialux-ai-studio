"""Capability routing and low-friction human handoff.

The planner prevents agents from retrying unsupported work or spending tokens explaining
a task that the user can complete faster. It never executes privileged installs itself.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class Route(StrEnum):
    EXECUTE = "execute"
    ASK_USER = "ask_user"
    CONFIGURE = "configure"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class Capability:
    name: str
    status: str
    description: str = ""
    setup_hint: str | None = None
    requires_privilege: bool = False


@dataclass(frozen=True)
class HumanAction:
    title: str
    why_user_is_faster: str
    exact_steps: tuple[str, ...]
    expected_return: str
    resume_prompt: str


@dataclass(frozen=True)
class RouteDecision:
    route: Route
    capability: str
    reason: str
    human_action: HumanAction | None = None
    setup_steps: tuple[str, ...] = ()
    approval_required: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["route"] = self.route.value
        return data


def assess_capability(
    capability: Capability,
    *,
    user_can_perform_quickly: bool = False,
    missing_setup_is_safe: bool = False,
    user_has_approved_setup: bool = False,
    human_action: HumanAction | None = None,
) -> RouteDecision:
    """Choose one route and make the next action explicit."""
    status = capability.status.lower()

    if status in {"implemented", "available", "ready"}:
        return RouteDecision(
            route=Route.EXECUTE,
            capability=capability.name,
            reason="Capability is available; execute once and verify the result.",
        )

    if status in {"needs_user_file", "needs_user_input", "manual_step"}:
        if human_action is None:
            return RouteDecision(
                route=Route.BLOCKED,
                capability=capability.name,
                reason="A user action is required but no exact handoff instructions were supplied.",
            )
        return RouteDecision(
            route=Route.ASK_USER,
            capability=capability.name,
            reason=(\n                "The user can supply the missing input or perform the local UI step "
                "faster than repeated retries."\n            ),
            human_action=human_action,
        )

    if status in {"missing_setup", "not_configured"}:
        if missing_setup_is_safe and not capability.requires_privilege:
            return RouteDecision(
                route=Route.CONFIGURE,
                capability=capability.name,
                reason="Safe, local, non-privileged setup can be configured automatically.",
                setup_steps=(\n                    capability.setup_hint\n                    or "Inspect the local setup instructions and configure the missing setting."\n                ),
            )
        if user_has_approved_setup:
            return RouteDecision(
                route=Route.CONFIGURE,
                capability=capability.name,
                reason="User approved setup; perform only the declared setup steps.",
                setup_steps=(\n                    capability.setup_hint or "Configure the explicitly approved capability."\n                ),
                approval_required=capability.requires_privilege,
            )
        return RouteDecision(
            route=Route.ASK_USER,
            capability=capability.name,
            reason=(\n                "Setup is missing. Ask for approval before installing software, changing "
                "permissions, or accessing privileged locations."\n            ),
            setup_steps=(capability.setup_hint,) if capability.setup_hint else (),
            approval_required=True,
        )

    if user_can_perform_quickly and human_action is not None:
        return RouteDecision(
            route=Route.ASK_USER,
            capability=capability.name,
            reason=(\n                "Capability is unavailable; provide a concise handoff instead of retrying "
                "or generating speculative workarounds."\n            ),
            human_action=human_action,
        )

    return RouteDecision(
        route=Route.BLOCKED,
        capability=capability.name,
        reason=(
            "Capability is unavailable. Stop retries, report the exact limitation, "
            "and identify the smallest required tool or integration."
        ),
    )


def build_handoff(
    *,
    title: str,
    reason: str,
    steps: Iterable[str],
    expected_return: str,
    resume_prompt: str,
) -> HumanAction:
    clean_steps = tuple(step.strip() for step in steps if step.strip())
    if not clean_steps:
        raise ValueError("at least one actionable step is required")
    if not expected_return.strip() or not resume_prompt.strip():
        raise ValueError("expected_return and resume_prompt are required")
    return HumanAction(
        title=title.strip(),
        why_user_is_faster=reason.strip(),
        exact_steps=clean_steps,
        expected_return=expected_return.strip(),
        resume_prompt=resume_prompt.strip(),
    )
