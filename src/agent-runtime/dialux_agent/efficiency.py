"""Deterministic context compression and checkpointing for agent workflows.

This module does not alter model tokenization. It reduces prompt payload by retaining
structured task state, decisions, blockers and only the most recent relevant events.
Callers remain responsible for measuring tokens with their model's tokenizer.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True)
class TaskCheckpoint:
    task_id: str
    goal: str
    status: str = "in_progress"
    completed: tuple[str, ...] = ()
    decisions: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    next_action: str | None = None
    user_action_required: str | None = None
    updated_at: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compact_context(
    *,
    system_rules: Iterable[str] = (),
    checkpoint: TaskCheckpoint | None = None,
    recent_events: Iterable[dict[str, Any]] = (),
    max_events: int = 5,
    max_event_chars: int = 500,
) -> dict[str, Any]:
    """Return a compact, structured prompt payload without losing task-critical state."""
    if max_events < 0 or max_event_chars < 40:
        raise ValueError("max_events must be >= 0 and max_event_chars >= 40")

    events = list(recent_events)[-max_events:] if max_events else []
    compact_events = []
    for event in events:
        compact_events.append(
            {
                key: _clip(value, max_event_chars)
                for key, value in event.items()
                if key in {\n                    "type", "summary", "result", "timestamp", "tool", "status",\n                    "provenance", "warnings", "artifact_refs",\n                }
                and value is not None
            }
        )

    payload: dict[str, Any] = {
        "system_rules": list(dict.fromkeys(rule.strip() for rule in system_rules if rule.strip())),
        "checkpoint": checkpoint.to_dict() if checkpoint else None,
        "recent_events": compact_events,
        "compression_policy": {
            "preserve": [
                "goal", "constraints", "decisions", "completed", "blockers",
                "next_action", "user_action_required",
            ],
            "discard": [
                "repeated tool output",
                "verbose logs",
                "superseded intermediate reasoning",
                "duplicate file contents",
            ],
            "warning": (
                    "Do not remove safety rules, approval requirements, provenance "
                    "or unresolved blockers."
                ),
        },
    }
    return payload


def serialize_compact_context(**kwargs: Any) -> str:
    """Serialize compact context as stable, low-overhead JSON."""
    return json.dumps(
        compact_context(**kwargs),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _clip(value: Any, limit: int) -> Any:
    if not isinstance(value, str):
        return value
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"
