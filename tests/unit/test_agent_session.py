from dialux_agent import AgentWorkflowSession, Capability, TaskCheckpoint, build_handoff
from dialux_agent.capability_router import Route


def test_workflow_session_compacts_tool_results_and_preserves_provenance() -> None:
    session = AgentWorkflowSession(
        TaskCheckpoint(task_id="t1", goal="Calculate facade lighting"),
        system_rules=("Never claim native DIALux output without verification.",),
    )
    session.record_tool_result(
        tool="design_calculate_facade",
        status="success",
        summary="Grid calculated",
        provenance="external-photometric-calculation",
        warnings=("Direct light only",),
        artifact_refs=("reports/facade.json",),
    )
    payload = session.before_model_call()
    assert "external-photometric-calculation" in payload
    assert "Direct light only" in payload
    assert "reports/facade.json" in payload
    assert "Never claim native DIALux output" in payload


def test_workflow_session_handoff_updates_checkpoint() -> None:
    session = AgentWorkflowSession(
        TaskCheckpoint(task_id="t2", goal="Read local manufacturer files")
    )
    handoff = build_handoff(
        title="Select the catalog folder",
        reason="The local folder picker is faster for the user.",
        steps=("Open the folder picker", "Select the IES/LDT folder"),
        expected_return="Selected folder path",
        resume_prompt="Resume catalog indexing with this folder path.",
    )
    decision = session.route_capability(
        Capability("local_folder_picker", "needs_user_file"),
        user_can_perform_quickly=True,
        human_action=handoff,
    )
    assert decision.route is Route.ASK_USER
    assert session.checkpoint.user_action_required == "Select the catalog folder"
    assert session.snapshot()["checkpoint"]["task_id"] == "t2"
