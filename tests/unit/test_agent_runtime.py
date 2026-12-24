"""Tests for token-efficiency context packaging and human handoff routing."""
import json

from dialux_agent import (
    Capability,
    Route,
    TaskCheckpoint,
    assess_capability,
    build_handoff,
    compact_context,
    serialize_compact_context,
)


def test_context_compaction_preserves_critical_checkpoint_and_limits_events():
    checkpoint = TaskCheckpoint(
        task_id="lighting-01",
        goal="Calculate exterior lighting",
        completed=("Parsed project boundary",),
        decisions=("Use local IES files only",),
        constraints=("Do not touch production project",),
        blockers=("Native DIALux write bridge unavailable",),
        next_action="Request local IES catalog path",
    )
    events = [{"type": "tool", "summary": f"event-{i}", "debug": "omit"} for i in range(10)]
    result = compact_context(checkpoint=checkpoint, recent_events=events, max_events=2)
    assert result["checkpoint"]["goal"] == "Calculate exterior lighting"
    assert result["checkpoint"]["constraints"] == ("Do not touch production project",)
    assert [event["summary"] for event in result["recent_events"]] == ["event-8", "event-9"]
    assert "debug" not in result["recent_events"][0]


def test_serialized_context_is_compact_json():
    serialized = serialize_compact_context(system_rules=[" Keep approvals ", "Keep approvals"])
    payload = json.loads(serialized)
    assert payload["system_rules"] == ["Keep approvals"]
    assert "compression_policy" in payload


def test_quick_user_action_routes_to_handoff_not_retries():
    handoff = build_handoff(
        title="Select manufacturer catalog folder",
        reason="The folder picker requires local desktop access.",
        steps=["Open DIALux catalog directory", "Copy the folder path"],
        expected_return="A local folder path",
        resume_prompt="Resume catalog discovery using this folder: {path}",
    )
    decision = assess_capability(
        Capability("catalog_folder_access", "needs_user_input"),
        human_action=handoff,
    )
    assert decision.route == Route.ASK_USER
    assert len(decision.human_action.exact_steps) == 2


def test_safe_non_privileged_setup_can_be_configured():
    decision = assess_capability(
        Capability("local_config", "missing_setup", setup_hint="Create local config file"),
        missing_setup_is_safe=True,
    )
    assert decision.route == Route.CONFIGURE
    assert decision.approval_required is False


def test_privileged_setup_requires_approval():
    decision = assess_capability(
        Capability(
            "install_driver",
            "missing_setup",
            setup_hint="Install vendor driver",
            requires_privilege=True,
        ),
        missing_setup_is_safe=True,
    )
    assert decision.route == Route.ASK_USER
    assert decision.approval_required is True


def test_unavailable_capability_blocks_repeated_workarounds():
    decision = assess_capability(Capability("native_dialux_api", "unavailable"))
    assert decision.route == Route.BLOCKED
    assert "Stop retries" in decision.reason
