"""Tests for the external calculation and luminaire configuration MCP handlers."""
from dialux_mcp import dispatch, list_tools

IES = """IESNA:LM-63-2002
[MANUFAC] Synthetic Test
TILT=NONE
1 1000 1 3 1 1 2 0 0 0 1 0 50
0 90 180
0
100 50 0
"""


def test_external_calculation_tool_is_registered_and_honest(tmp_path):
    ies_path = tmp_path / "synthetic.ies"
    ies_path.write_text(IES, encoding="utf-8")
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["design_calculate_external"]["status"] == "implemented"
    result = dispatch(
        "design_calculate_external",
        {
            "width_m": 1,
            "length_m": 1,
            "grid_spacing_m": 1,
            "luminaires": [
                {
                    "ies_path": str(ies_path),
                    "x_m": 0.5,
                    "y_m": 0.5,
                    "mounting_height_m": 2,
                }
            ],
        },
    )
    assert result["ok"] is True
    assert result["provenance"] == "external-photometric-calculation"
    assert result["data"]["average_lux"] > 0
    assert "not a native DIALux" in result["data"]["warnings"][1]


def test_luminaire_variant_tool_keeps_photometry_unchanged():
    result = dispatch(
        "luminaire_configure_variant",
        {
            "photometry_id": "synthetic:001",
            "cct_k": 4000,
            "dimming_fraction": 0.7,
        },
    )
    assert result["ok"] is True
    assert result["data"]["photometry_mutated"] is False
    assert result["data"]["cct_is_spectral_simulation"] is False


def test_native_calculation_stays_gated():
    result = dispatch("dialux_run_calculation", {})
    assert result["ok"] is False
    assert result["error"]["code"] == "EXECUTION_POLICY_BLOCKED"

IES_FACADE = """IESNA:LM-63-2002
[MANUFAC] Synthetic Wall Washer
TILT=NONE
1 1000 1 3 4 1 2 0.1 0.2 0.1 1 0 10
0 90 180
0 90 180 270
100 100 100 100
50 50 50 50
0 0 0 0
"""


def test_facade_calculation_tool_is_registered_and_external(tmp_path):
    ies_path = tmp_path / "wall-washer.ies"
    ies_path.write_text(IES_FACADE, encoding="utf-8")
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["design_calculate_facade"]["status"] == "partial"
    result = dispatch(
        "design_calculate_facade",
        {
            "facade": {"width_m": 1, "height_m": 1, "grid_spacing_m": 1},
            "luminaires": [
                {
                    "ies_path": str(ies_path),
                    "luminaire_type": "wall_washer",
                    "x_m": 2,
                    "y_m": 0,
                    "z_m": 0.5,
                    "aim_x_m": 0,
                    "aim_y_m": 0,
                    "aim_z_m": 0.5,
                }
            ],
        },
    )
    assert result["ok"] is True
    assert result["provenance"] == "external-photometric-calculation"
    assert result["data"]["average_vertical_lux"] > 0
    assert "not a native DIALux" in result["data"]["warnings"][-1]


def test_local_catalog_search_tool_is_registered(tmp_path):
    (tmp_path / "sample.ies").write_text(IES_FACADE, encoding="utf-8")
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["catalog_search_local"]["status"] == "implemented"
    result = dispatch("catalog_search_local", {"path": str(tmp_path), "sort_by": "name"})
    assert result["ok"] is True
    assert result["data"]["count"] == 1


def test_facade_and_dialux_handoff_tools_are_registered():
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["facade_build_rgb_gldf"]["status"] == "implemented"
    assert tools["dialux_prepare_import_handoff"]["status"] == "implemented"
    assert tools["dialux_launch"]["status"] == "partial"
    assert tools["dialux_run_calculation"]["status"] == "partial"


def test_rgb_gldf_handler_rejects_incomplete_channels(tmp_path, monkeypatch):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    result = dispatch(
        "facade_build_rgb_gldf",
        {
            "output_path": str(tmp_path / "fixture.gldf"),
            "manufacturer": "Test",
            "product_number": "RGB-1",
            "product_name": "RGB test",
            "rated_input_power_w": 30,
            "channels": [],
        },
    )
    assert result["ok"] is False
    assert result["error"]["code"] == "GLDF_BUILD_ERROR"


def test_dialux_launch_is_denied_without_standing_permission(monkeypatch):
    monkeypatch.delenv("DIALUX_AI_ALLOW_LAUNCH", raising=False)
    result = dispatch("dialux_launch", {"executable_path": "C:/DIALux/DIALux.exe"})
    assert result["ok"] is False
    assert result["error"]["code"] == "EXECUTION_POLICY_BLOCKED"


def test_dialux_ui_actions_use_workspace_policy_and_run_without_per_call_confirmation(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    open_result = dispatch(
        "dialux_open_working_copy",
        {"project_path": "C:/projects/test.evo"},
    )
    assert open_result["ok"] is False
    assert open_result["error"]["code"] == "DIALUX_OPEN_COPY_ERROR"

    mode_result = dispatch("dialux_select_mode", {"mode": "LightingDesignMode"})
    assert mode_result["ok"] is False
    assert mode_result["error"]["code"] == "DIALUX_UI_ACTION_ERROR"


def test_dialux_evo_version_preflight_is_registered_as_partial():
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_evo_version"]["status"] == "partial"


def test_facade_rgb_and_dialux_ui_tool_statuses_are_truthful():
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["facade_build_rgb_gldf"]["status"] == "implemented"
    assert tools["dialux_prepare_import_handoff"]["status"] == "implemented"
    assert tools["dialux_open_working_copy"]["status"] == "partial"
    assert tools["dialux_select_mode"]["status"] == "partial"
    assert tools["dialux_ui_status"]["status"] == "partial"
    assert tools["dialux_ui_dump"]["status"] == "partial"
    assert tools["dialux_run_calculation"]["status"] == "partial"


def test_native_report_reader_is_registered_and_rejects_missing_pdf():
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_read_native_report"]["status"] == "implemented"
    result = dispatch("dialux_read_native_report", {"pdf_path": "missing-dialux-report.pdf"})
    assert result["ok"] is False
    assert result["error"]["code"] == "DIALUX_REPORT_ERROR"



def test_dialux_luminaire_import_is_denied_without_catalog_opt_in(monkeypatch):
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_import_luminaire_file"]["status"] == "partial"
    monkeypatch.delenv("DIALUX_AI_ALLOW_CATALOG_IMPORT", raising=False)
    result = dispatch(
        "dialux_import_luminaire_file",
        {"file_path": "C:/lighting/test.ies"},
    )
    assert result["ok"] is False
    assert result["error"]["code"] == "EXECUTION_POLICY_BLOCKED"


def test_facade_layout_proposal_tool_generates_external_placements(tmp_path):
    ies_path = tmp_path / "wall-washer.ies"
    ies_path.write_text(IES_FACADE, encoding="utf-8")
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["design_propose_facade_layout"]["status"] == "implemented"
    result = dispatch(
        "design_propose_facade_layout",
        {
            "facade": {"width_m": 1, "height_m": 1, "grid_spacing_m": 1},
            "ies_path": str(ies_path),
            "luminaire_type": "wall_washer",
            "count": 1,
            "setback_m": 2,
            "mounting_height_m": 0.5,
            "aim_height_m": 0.5,
            "margin_m": 0.1,
        },
    )
    assert result["ok"] is True
    assert result["provenance"] == "external-facade-layout-proposal"
    assert result["data"]["native_dialux"] is False
    assert len(result["data"]["placements"]) == 1
    assert result["data"]["placements"][0]["position_m"]["x"] == 2


def test_facade_optimizer_tool_adjusts_only_external_aim_points(tmp_path):
    ies_path = tmp_path / "wall-washer.ies"
    ies_path.write_text(IES_FACADE, encoding="utf-8")
    base = {
        "facade": {"width_m": 1, "height_m": 1, "grid_spacing_m": 1},
        "luminaires": [
            {
                "ies_path": str(ies_path),
                "luminaire_type": "wall_washer",
                "x_m": 2,
                "y_m": 0,
                "z_m": 0.5,
                "aim_x_m": 0,
                "aim_y_m": 0,
                "aim_z_m": 0.5,
            }
        ],
    }
    baseline = dispatch("design_calculate_facade", base)
    assert baseline["ok"] is True
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["design_optimize_facade"]["status"] == "implemented"
    optimized = dispatch(
        "design_optimize_facade",
        {
            **base,
            "target_average_lux": baseline["data"]["average_vertical_lux"],
            "minimum_uniformity_u0": 1.0,
            "max_iterations": 2,
            "aim_step_m": 0.5,
        },
    )
    assert optimized["ok"] is True
    assert optimized["provenance"] == "external-facade-optimization"
    assert optimized["data"]["optimization_scope"] == "aim_points_only"
    assert optimized["data"]["final"]["all_targets_met"] is True
    assert optimized["data"]["native_dialux"] is False


def test_dialux_select_tool_is_session_only_and_uses_allow_list(monkeypatch):
    from dialux_mcp import handlers

    seen = {}
    def fake_select(**kwargs):
        seen.update(kwargs)
        return {"status": "tool_selected", "automation_id": kwargs["tool_id"]}

    monkeypatch.setattr(handlers, "select_dialux_tool", fake_select)
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_select_tool"]["status"] == "partial"
    result = dispatch("dialux_select_tool", {"tool_id": "LuminaireArrangementTool"})
    assert result["ok"] is True
    assert seen["tool_id"] == "LuminaireArrangementTool"
    assert seen["user_confirmed"] is True
    assert result["provenance"] == "local-user-session-ui-automation"


def test_native_tool_action_requires_local_opt_in_and_is_reported_as_partial(monkeypatch, tmp_path):
    from dialux_mcp import handlers, list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_invoke_tool_action"]["status"] == "partial"

    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    monkeypatch.delenv("DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS", raising=False)
    blocked = dispatch(
        "dialux_invoke_tool_action",
        {"tool_id": "LuminaireArrangementTool", "tool_action_id": "aid_DrawPoint"},
    )
    assert blocked["ok"] is False
    assert blocked["error"]["code"] == "EXECUTION_POLICY_BLOCKED"

    seen = {}
    def fake_invoke(**kwargs):
        seen.update(kwargs)
        return {
            "status": "native_tool_command_invoked",
            "tool_id": kwargs["tool_id"],
            "tool_action_id": kwargs["tool_action_id"],
            "viewport_gesture_required": True,
            "scene_interaction_completed": False,
            "project_element_created": False,
        }

    monkeypatch.setenv("DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS", "1")
    monkeypatch.setattr(handlers, "invoke_dialux_tool_action", fake_invoke)
    result = dispatch(
        "dialux_invoke_tool_action",
        {"tool_id": "LuminaireArrangementTool", "tool_action_id": "aid_DrawPoint"},
    )
    assert result["ok"] is True
    assert result["provenance"] == "local-user-session-ui-automation"
    assert seen["user_confirmed"] is True
    assert result["data"]["scene_interaction_completed"] is False


def test_native_report_render_action_has_a_distinct_allowlisted_tool_pair(monkeypatch, tmp_path):
    from dialux_mcp import handlers

    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS", "1")
    seen = {}
    def fake_invoke(**kwargs):
        seen.update(kwargs)
        return {
            "status": "native_tool_command_invoked",
            "tool_id": kwargs["tool_id"],
            "tool_action_id": kwargs["tool_action_id"],
            "report_view_ready": True,
            "pdf_export_performed": False,
        }

    monkeypatch.setattr(handlers, "invoke_dialux_tool_action", fake_invoke)
    result = dispatch(
        "dialux_invoke_tool_action",
        {"tool_id": "OutputTreeTool", "tool_action_id": "aid_RenderProjectDocument"},
    )
    assert result["ok"] is True
    assert seen["tool_id"] == "OutputTreeTool"
    assert seen["tool_action_id"] == "aid_RenderProjectDocument"
    assert result["data"]["report_view_ready"] is True
    assert result["data"]["pdf_export_performed"] is False


def test_project_tree_inspection_is_registered_as_read_only(monkeypatch):
    from dialux_mcp import handlers, list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_inspect_project_tree"]["status"] == "partial"
    assert tools["dialux_inspect_project_tree"]["kind"] == "read"

    seen = {}
    def fake_inspect(**kwargs):
        seen.update(kwargs)
        return {
            "status": "project_tree_inspected",
            "visible_node_count": 2,
            "filters_active": True,
            "nodes": [
                {"label": "Site 1", "automation_id": "Site 1"},
                {"label": "Furniture and objects", "automation_id": "Site 1_Furniture and objects"},
            ],
            "read_only": True,
            "project_modified": False,
        }

    monkeypatch.setattr(handlers, "inspect_dialux_project_tree", fake_inspect)
    result = dispatch("dialux_inspect_project_tree", {"process_id": 31128})
    assert result["ok"] is True
    assert result["data"]["read_only"] is True
    assert result["data"]["filters_active"] is True
    assert seen["process_id"] == 31128


def test_import_menu_inspection_is_read_only_mcp_tool(monkeypatch):
    from dialux_mcp import handlers, list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_inspect_import_menu"]["status"] == "partial"
    assert tools["dialux_inspect_import_menu"]["kind"] == "read"

    seen = {}
    def fake_inspect(**kwargs):
        seen.update(kwargs)
        return {
            "status": "import_menu_inspected",
            "menu_path": "File > Import",
            "option_count": 2,
            "options": [
                {"name": "IFC", "automation_id": "ImportIfc", "enabled": True},
                {"name": "DWG/DXF", "automation_id": "ImportDwgDxf", "enabled": True},
            ],
            "import_started": False,
            "project_modified": False,
            "read_only": True,
        }

    monkeypatch.setattr(handlers, "inspect_dialux_import_menu", fake_inspect)
    result = dispatch("dialux_inspect_import_menu", {"process_id": 31128})
    assert result["ok"] is True
    assert result["data"]["read_only"] is True
    assert result["data"]["import_started"] is False
    assert seen["process_id"] == 31128


def test_active_luminaire_inspection_is_read_only_mcp_tool(monkeypatch):
    from dialux_mcp import handlers, list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_inspect_active_luminaire"]["status"] == "partial"
    assert tools["dialux_inspect_active_luminaire"]["kind"] == "read"

    seen = {}
    def fake_inspect(**kwargs):
        seen.update(kwargs)
        return {
            "status": "active_luminaire_inspected",
            "identity_texts": ["Dialight", "DuroSite LED", "LAE2MB3BNANNGN"],
            "fields": {
                "LuminaireIndex": "1",
                "LuminaireLabel": "Wall washer",
                "TotalLuminaireFlux_1": "4000",
                "Load_1": "32",
                "LightEfficiency_1": "125",
            },
            "selected_equipment": "Normal operation",
            "read_only": True,
            "placement_instance_verified": False,
        }

    monkeypatch.setattr(handlers, "inspect_dialux_active_luminaire", fake_inspect)
    result = dispatch("dialux_inspect_active_luminaire", {"process_id": 31128})
    assert result["ok"] is True
    assert result["data"]["read_only"] is True
    assert result["data"]["placement_instance_verified"] is False
    assert result["data"]["fields"]["TotalLuminaireFlux_1"] == "4000"
    assert seen["process_id"] == 31128


def test_report_save_menu_inspection_is_read_only_mcp_tool(monkeypatch):
    from dialux_mcp import handlers, list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_inspect_report_save_menu"]["status"] == "partial"
    assert tools["dialux_inspect_report_save_menu"]["kind"] == "read"

    seen = {}
    def fake_inspect(**kwargs):
        seen.update(kwargs)
        return {
            "status": "report_save_menu_inspected",
            "report_viewer_confirmed": True,
            "print_button_enabled": True,
            "save_menu_expanded": True,
            "format_option_count": 2,
            "format_options": [
                {"name": "PDF", "automation_id": "ExportPdf", "enabled": True},
                {"name": "HTML", "automation_id": "ExportHtml", "enabled": True},
            ],
            "save_dialog_opened": False,
            "file_written": False,
            "read_only": True,
        }

    monkeypatch.setattr(handlers, "inspect_dialux_report_save_menu", fake_inspect)
    result = dispatch("dialux_inspect_report_save_menu", {"process_id": 31128})
    assert result["ok"] is True
    assert result["data"]["read_only"] is True
    assert result["data"]["file_written"] is False
    assert result["data"]["save_dialog_opened"] is False
    assert seen["process_id"] == 31128


def test_report_save_menu_tool_is_exposed_read_only():
    from dialux_mcp import list_tools

    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["dialux_inspect_report_save_menu"]["kind"] == "read"
    assert tools["dialux_inspect_report_save_menu"]["status"] == "partial"
