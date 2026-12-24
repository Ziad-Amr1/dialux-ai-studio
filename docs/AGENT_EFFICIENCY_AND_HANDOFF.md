# Agent Runtime Efficiency & Human Handoff

Branch: `feature/agent-efficiency-human-handoff`

## Objectives

1. Reduce repeated prompt payload and verbose tool-result replay.
2. Persist a compact, inspectable task checkpoint between agent turns.
3. Stop immediately when a required capability is unavailable or a local user action is faster.
4. Configure safe, local, non-privileged missing settings automatically when explicitly allowed.
5. Ask for approval before installs, elevated permissions, account access, or system-wide changes.
6. Resume from the exact checkpoint after the user supplies the requested file, path, screenshot, or action result.

## Components added

- `src/agent-runtime/dialux_agent/efficiency.py`
  - Structured checkpoint (goal, completed work, decisions, constraints, blockers, next action).
  - Context compaction retaining only selected event fields and the most recent N events.
  - Compact JSON serialization.
  - Explicit policy to preserve safety rules, approvals, provenance and unresolved blockers.

- `src/agent-runtime/dialux_agent/capability_router.py`
  - Routes capability requests to execute, ask user, configure, or blocked.
  - Generates exact human handoff instructions and a resume prompt.
  - Allows only explicitly classified safe/non-privileged setup to be configured automatically.
  - Requires approval for privileged or consequential setup.
  - Prevents repeated attempts against unavailable capabilities.

## Required orchestration contract

The agent orchestrator must call the efficiency layer at the boundaries below:

1. Before every model call, build a compact context from immutable system rules + latest checkpoint + at most five relevant events.
2. Never place full duplicate tool output in the next prompt. Store large artifacts by path/reference and pass a short summary plus exact reference.
3. After each tool call, persist only: tool, status, concise result, provenance, warnings, artifact references.
4. Update the checkpoint after each completed stage and before any handoff.
5. Before calling a tool, consult the capability registry.
6. If status is `unavailable` or `CAPABILITY_UNSUPPORTED`, do not retry the same action with changed wording. Route to an alternative, human handoff, or blocked response.
7. If a user can complete a local action faster (select file, copy path, export report, open a UI dialog), ask for that exact action in one concise request. Include why, precise steps, expected return and resume prompt.
8. On resume, load the checkpoint and only the new user-supplied result. Do not replay the whole history.
9. Measure actual prompt tokens with the configured model tokenizer when available. The current compaction code reduces text payload but does not itself count or guarantee a specific token saving.

## Safe setup policy

Auto-configure only reversible, local, non-privileged settings that are explicitly declared in a setup manifest. Never silently install applications, drivers, Python packages into global environments, change firewall/security settings, elevate privileges, or access protected folders. For these, produce the exact command/steps and request approval. Never claim a tool has been installed or configured until a verification check passes.

## Handoff response shape

```json
{
  "route": "ask_user",
  "capability": "local_catalog_folder",
  "reason": "The folder picker requires local desktop access.",
  "human_action": {
    "title": "Select the manufacturer catalog folder",
    "exact_steps": ["Open the folder picker", "Select the catalog directory"],
    "expected_return": "The selected local folder path",
    "resume_prompt": "Resume catalog discovery using the supplied path."
  }
}
```

## Token and latency metrics

Record per task:
- prompt_tokens_before / prompt_tokens_after (from provider tokenizer/usage metadata)
- tool_output_bytes_before / tool_output_bytes_after
- model_calls
- tool_calls
- repeated_failed_calls
- handoff_count
- wall_time_ms

Do not claim percentage savings until measured against a representative task corpus. Suggested initial acceptance target: reduce repeated tool-output bytes and prompt tokens by at least 30% on replay-heavy workflows, with zero loss of constraints, approvals, warnings or provenance.

## Facade lighting capability status (current code)

Current external calculator is horizontal-plane only. Existing exterior layout generator can propose generic plan-coordinate points but has no facade surface model, vertical calculation plane, wall-washer optics validation, mounting/aiming constraints, or native DIALux write integration.

Therefore facade lighting is NOT yet implemented as a reliable design workflow. Do not advertise it as available. Required next work:
- vertical facade calculation plane (width, height, orientation, grid spacing)
- luminaire mounting coordinates, setback, tilt, rotation and aiming target
- wall-washer/asymmetric photometry validation from real IES/LDT
- vertical illuminance grid and uniformity metrics
- checks for scalloping, hotspots and spill-light only when their methods are implemented
- separate RGB/spectral workflow; CCT metadata alone is insufficient
- DIALux native integration and report verification before claiming native results

## Verification

Run `python -m pytest -q` and `python -m ruff check src tests/unit` in the project environment. The GitHub content API does not execute tests; do not mark this branch verified until CI or a local run passes.
