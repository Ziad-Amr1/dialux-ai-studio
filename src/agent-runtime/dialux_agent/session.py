"""Small orchestration adapter for checkpointed, compact agent workflows.

The repository currently has no model-provider/orchestrator implementation. This adapter
provides the exact boundary API for a future orchestrator; it does not itself call an LLM,
persist state to a database, or claim measured token savings.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from .capability_router import Capability, HumanAction, RouteDecision, assess_capability
from .efficiency import TaskCheckpoint, compact_context, serialize_compact_context


class AgentWorkflowSession:
    """Serializable workflow state and compact model-call context builder."""

    def __init__(
        self,
        checkpoint: TaskCheckpoint,
        *,
        system_rules: tuple[str, ...] = (),
        recent_events: tuple[dict[str, Any], ...] = (),
        max_events: int = 5,
    ) -> None:
        self.checkpoint = checkpoint
        self.system_rules = system_rules
        self.recent_events = list(recent_events)
        self.max_events = max_events

    def before_model_call(self) -> str:
        """Return compact JSON context for the next model request."""
        return serialize_compact_context(
            system_rules=self.system_rules,
            checkpoint=self.checkpoint,
            recent_events=self.recent_events,
            max_events=self.max_events,
        )

    def record_tool_result(
        self,
        *,
        tool: str,
        status: str,
        summary: str,
        provenance: str | None = None,
        warnings: tuple[str, ...] = (),
        artifact_refs: tuple[str, ...] = (),
    ) -> None:
        """Record only a concise tool outcome; never replay the full raw tool payload."""
        event = {
            "type": "tool_result",
            "tool": tool,
            "status": status,
            "summary": summary,
            "provenance": provenance,
            "warnings": list(warnings),
            "artifact_refs": list(artifact_refs),
        }
        self.recent_events.append(event)
        self.recent_events = self.recent_events[-self.max_events :] if self.max_events else []

    def update_checkpoint(
        self,
        *,
        status: str | None = None,
        completed: tuple[str, ...] | None = None,
        decisions: tuple[str, ...] | None = None,
        constraints: tuple[str, ...] | None = None,
        blockers: tuple[str, ...] | None = None,
        next_action: str | None = None,
        user_action_required: str | None = None,
    ) -> TaskCheckpoint:
        """Replace only supplied checkpoint fields while retaining prior critical state."""
        changes: dict[str, Any] = {}
        for key, value in {
            "status": status,
            "completed": completed,
            "decisions": decisions,
            "constraints": constraints,
            "blockers": blockers,
            "next_action": next_action,
            "user_action_required": user_action_required,
        }.items():
            if value is not None:
                changes[key] = value
        self.checkpoint = replace(self.checkpoint, **changes)
        return self.checkpoint

    def route_capability(
        self,
        capability: Capability,
        *,
        user_can_perform_quickly: bool = False,
        missing_setup_is_safe: bool = False,
        user_has_approved_setup: bool = False,
        human_action: HumanAction | None = None,
    ) -> RouteDecision:
        """Decide once; callers must not retry a blocked capability without new evidence."""
        decision = assess_capability(
            capability,
            user_can_perform_quickly=user_can_perform_quickly,
            missing_setup_is_safe=missing_setup_is_safe,
            user_has_approved_setup=user_has_approved_setup,
            human_action=human_action,
        )
        if decision.route.value in {"ask_user", "blocked"}:
            self.update_checkpoint(
                blockers=(decision.reason,),
                next_action="Wait for the user or a newly available capability.",
                user_action_required=(
                    decision.human_action.title if decision.human_action else None
                ),
            )
        return decision

    def snapshot(self) -> dict[str, Any]:
        """Return state that the host orchestrator can persist between process turns."""
        return {
            "checkpoint": self.checkpoint.to_dict(),
            "system_rules": list(self.system_rules),
            "recent_events": list(self.recent_events),
            "max_events": self.max_events,
        }
