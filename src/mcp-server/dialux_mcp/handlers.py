"""Local tool handler registry for DIALux AI Studio.

External calculations are clearly labeled and never presented as native DIALux results.
Native DIALux writes remain gated behind the approved bridge.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from dialux_lighting import (
    Area,
    CalculationError,
    CatalogError,
    ConfigurationError,
    DialuxBridgeError,
    FacadeGeometry,
    FacadeLightingError,
    FacadeLuminaire,
    GldfError,
    LayoutError,
    LuminaireConfiguration,
    LuminaireInstance,
    PlanError,
    RequirementError,
    RgbChannel,
    build_rgb_gldf,
    calculate_facade_grid,
    calculate_horizontal_grid,
    dump_dialux_ui,
    edit_plan,
    import_luminaire_file,
    inspect_dialux_active_luminaire,
    inspect_dialux_import_menu,
    inspect_dialux_project_tree,
    inspect_dialux_report_save_menu,
    inspect_dialux_ui,
    inspect_dialux_version,
    invoke_dialux_tool_action,
    launch_dialux,
    load_catalog,
    load_ies_photometry,
    load_plan,
    new_plan,
    open_dialux_working_copy,
    optimize_facade_aiming,
    parse_requirements,
    prepare_dialux_import_handoff,
    propose_facade_layout,
    propose_layout,
    run_dialux_calculation,
    save_plan,
    search_local_catalog,
    select_dialux_mode,
    select_dialux_tool,
    validate_gldf_package,
)
from dialux_project.report_pdf import DialuxReportError, parse_report_pdf
from ifc_materials import IfcMaterialError, inspect_ifc_materials, propose_material_plan

UNSUPPORTED_ERROR = "CAPABILITY_UNSUPPORTED"
WRITE_TOOLS = frozenset(
    {
        "dialux_create_project",
        "dialux_create_room",
        "dialux_modify_room",
        "dialux_place_luminaires",
        "dialux_apply_facade_design",
        "dialux_configure_luminaire",
        "dialux_configure_calculation",
        "design_apply_proposal",
        "dialux_restore_backup",
    }
)


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    kind: str
    status: str
    handler: Callable[[dict[str, Any]], dict[str, Any]] | None
    description: str

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "status": self.status,
            "description": self.description,
        }


def _ok(data: dict[str, Any], provenance: str) -> dict[str, Any]:
    return {"ok": True, "data": data, "provenance": provenance}


def _err(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def _handle_catalog_load(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("path"):
        return _err("INVALID_ARGUMENTS", "path is required")
    try:
        catalog = load_catalog(args["path"], max_files=int(args.get("max_files", 500)))
    except (CatalogError, ValueError) as exc:
        return _err("CATALOG_ERROR", str(exc))
    return _ok(catalog.to_dict(), "local-user-photometry")


def _handle_catalog_search(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("path"):
        return _err("INVALID_ARGUMENTS", "path is required")
    try:
        catalog = load_catalog(args["path"], max_files=int(args.get("max_files", 500)))
        result = search_local_catalog(
            catalog,
            query=str(args.get("query", "")),
            manufacturer=args.get("manufacturer"),
            format=args.get("format"),
            min_flux_lm=float(args["min_flux_lm"]) if args.get("min_flux_lm") is not None else None,
            max_power_w=float(args["max_power_w"]) if args.get("max_power_w") is not None else None,
            sort_by=str(args.get("sort_by", "name")),
        )
    except (CatalogError, TypeError, ValueError, OSError) as exc:
        return _err("CATALOG_ERROR", str(exc))
    return _ok(result, "local-user-photometry")


def _handle_facade_calculation(args: dict[str, Any]) -> dict[str, Any]:
    facade_spec = args.get("facade")
    items = args.get("luminaires")
    if not isinstance(facade_spec, dict) or not isinstance(items, list) or not items:
        return _err("INVALID_ARGUMENTS", "facade object and non-empty luminaires list are required")
    try:
        facade = FacadeGeometry(
            width_m=float(facade_spec["width_m"]),
            height_m=float(facade_spec["height_m"]),
            origin_x_m=float(facade_spec.get("origin_x_m", 0.0)),
            origin_y_m=float(facade_spec.get("origin_y_m", 0.0)),
            origin_z_m=float(facade_spec.get("origin_z_m", 0.0)),
            azimuth_deg=float(facade_spec.get("azimuth_deg", 0.0)),
            grid_spacing_m=float(facade_spec.get("grid_spacing_m", 0.5)),
            name=str(facade_spec.get("name", "Facade")),
        )
        fixtures = []
        for item in items:
            if not isinstance(item, dict) or not item.get("ies_path"):
                raise FacadeLightingError("each facade luminaire requires an ies_path")
            photometry = load_ies_photometry(item["ies_path"])
            fixtures.append(
                FacadeLuminaire(
                    photometry=photometry,
                    luminaire_type=str(item["luminaire_type"]),
                    x_m=float(item["x_m"]),
                    y_m=float(item["y_m"]),
                    z_m=float(item["z_m"]),
                    aim_x_m=float(item["aim_x_m"]),
                    aim_y_m=float(item["aim_y_m"]),
                    aim_z_m=float(item["aim_z_m"]),
                    roll_deg=float(item.get("roll_deg", 0.0)),
                    dimming=float(item.get("dimming", 1.0)),
                    quantity=int(item.get("quantity", 1)),
                    cct_k=int(item["cct_k"]) if item.get("cct_k") is not None else None,
                    rgb_hex=item.get("rgb_hex"),
                    product_id=item.get("product_id"),
                )
            )
        result = calculate_facade_grid(
            facade,
            fixtures,
            maintenance_factor=float(args.get("maintenance_factor", 1.0)),
            hotspot_threshold_ratio=float(args.get("hotspot_threshold_ratio", 1.8)),
            hotspot_local_prominence_ratio=float(
                args.get("hotspot_local_prominence_ratio", 1.25)
            ),
        )
    except (FacadeLightingError, CalculationError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("FACADE_CALCULATION_ERROR", str(exc))
    return _ok(result.to_dict(), "external-photometric-calculation")


def _handle_propose_facade_layout(args: dict[str, Any]) -> dict[str, Any]:
    facade_spec = args.get("facade")
    if not isinstance(facade_spec, dict) or not args.get("ies_path"):
        return _err("INVALID_ARGUMENTS", "facade object and ies_path are required")
    try:
        facade = FacadeGeometry(
            width_m=float(facade_spec["width_m"]),
            height_m=float(facade_spec["height_m"]),
            origin_x_m=float(facade_spec.get("origin_x_m", 0.0)),
            origin_y_m=float(facade_spec.get("origin_y_m", 0.0)),
            origin_z_m=float(facade_spec.get("origin_z_m", 0.0)),
            azimuth_deg=float(facade_spec.get("azimuth_deg", 0.0)),
            grid_spacing_m=float(facade_spec.get("grid_spacing_m", 0.5)),
            name=str(facade_spec.get("name", "Facade")),
        )
        photometry = load_ies_photometry(args["ies_path"])
        result = propose_facade_layout(
            facade,
            photometry,
            luminaire_type=str(args["luminaire_type"]),
            count=int(args["count"]),
            setback_m=float(args["setback_m"]),
            mounting_height_m=float(args["mounting_height_m"]),
            aim_height_m=float(args["aim_height_m"]),
            margin_m=float(args.get("margin_m", 0.25)),
            roll_deg=float(args.get("roll_deg", 0.0)),
            dimming=float(args.get("dimming", 1.0)),
            cct_k=int(args["cct_k"]) if args.get("cct_k") is not None else None,
            rgb_hex=args.get("rgb_hex"),
            product_id=args.get("product_id"),
            maintenance_factor=float(args.get("maintenance_factor", 1.0)),
            hotspot_threshold_ratio=float(args.get("hotspot_threshold_ratio", 1.8)),
            hotspot_local_prominence_ratio=float(
                args.get("hotspot_local_prominence_ratio", 1.25)
            ),
        )
    except (FacadeLightingError, CalculationError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("FACADE_LAYOUT_ERROR", str(exc))
    return _ok(result, "external-facade-layout-proposal")


def _handle_optimize_facade(args: dict[str, Any]) -> dict[str, Any]:
    facade_spec = args.get("facade")
    items = args.get("luminaires")
    if not isinstance(facade_spec, dict) or not isinstance(items, list) or not items:
        return _err("INVALID_ARGUMENTS", "facade object and non-empty luminaires list are required")
    try:
        facade = FacadeGeometry(
            width_m=float(facade_spec["width_m"]),
            height_m=float(facade_spec["height_m"]),
            origin_x_m=float(facade_spec.get("origin_x_m", 0.0)),
            origin_y_m=float(facade_spec.get("origin_y_m", 0.0)),
            origin_z_m=float(facade_spec.get("origin_z_m", 0.0)),
            azimuth_deg=float(facade_spec.get("azimuth_deg", 0.0)),
            grid_spacing_m=float(facade_spec.get("grid_spacing_m", 0.5)),
            name=str(facade_spec.get("name", "Facade")),
        )
        fixtures = []
        for item in items:
            if not isinstance(item, dict) or not item.get("ies_path"):
                raise FacadeLightingError("each facade luminaire requires an ies_path")
            fixtures.append(
                FacadeLuminaire(
                    photometry=load_ies_photometry(item["ies_path"]),
                    luminaire_type=str(item["luminaire_type"]),
                    x_m=float(item["x_m"]),
                    y_m=float(item["y_m"]),
                    z_m=float(item["z_m"]),
                    aim_x_m=float(item["aim_x_m"]),
                    aim_y_m=float(item["aim_y_m"]),
                    aim_z_m=float(item["aim_z_m"]),
                    roll_deg=float(item.get("roll_deg", 0.0)),
                    dimming=float(item.get("dimming", 1.0)),
                    quantity=int(item.get("quantity", 1)),
                    cct_k=int(item["cct_k"]) if item.get("cct_k") is not None else None,
                    rgb_hex=item.get("rgb_hex"),
                    product_id=item.get("product_id"),
                )
            )
        result = optimize_facade_aiming(
            facade,
            fixtures,
            target_average_lux=(
                float(args["target_average_lux"])
                if args.get("target_average_lux") is not None else None
            ),
            minimum_uniformity_u0=(
                float(args["minimum_uniformity_u0"])
                if args.get("minimum_uniformity_u0") is not None else None
            ),
            max_hotspots=(
                int(args["max_hotspots"]) if args.get("max_hotspots") is not None else None
            ),
            aim_step_m=float(args.get("aim_step_m", 0.5)),
            max_iterations=int(args.get("max_iterations", 4)),
            average_tolerance_fraction=float(args.get("average_tolerance_fraction", 0.1)),
            maintenance_factor=float(args.get("maintenance_factor", 1.0)),
            hotspot_threshold_ratio=float(args.get("hotspot_threshold_ratio", 1.8)),
            hotspot_local_prominence_ratio=float(
                args.get("hotspot_local_prominence_ratio", 1.25)
            ),
        )
    except (FacadeLightingError, CalculationError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("FACADE_OPTIMIZATION_ERROR", str(exc))
    return _ok(result, "external-facade-optimization")


def _handle_select_dialux_tool(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = select_dialux_tool(
            tool_id=str(args["tool_id"]),
            user_confirmed=bool(args.get("user_confirmed", False)),
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_UI_ACTION_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _handle_invoke_dialux_tool_action(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = invoke_dialux_tool_action(
            tool_id=str(args["tool_id"]),
            tool_action_id=str(args["tool_action_id"]),
            user_confirmed=bool(args.get("user_confirmed", False)),
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
            wait_seconds=int(args.get("wait_seconds", 30)),
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_UI_ACTION_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _handle_build_rgb_gldf(args: dict[str, Any]) -> dict[str, Any]:
    items = args.get("channels")
    if not isinstance(items, list):
        return _err("INVALID_ARGUMENTS", "channels list with Red, Green and Blue is required")
    try:
        channels = tuple(
            RgbChannel(
                name=str(item["name"]),
                photometry_path=str(item["photometry_path"]),
                spectrum_path=str(item["spectrum_path"]),
                rated_luminous_flux_lm=float(item["rated_luminous_flux_lm"]),
            )
            for item in items
        )
        output = build_rgb_gldf(
            str(args["output_path"]),
            manufacturer=str(args["manufacturer"]),
            product_number=str(args["product_number"]),
            product_name=str(args["product_name"]),
            channels=channels,
            rated_input_power_w=float(args["rated_input_power_w"]),
            description=str(args.get("description", "")),
        )
    except (GldfError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("GLDF_BUILD_ERROR", str(exc))
    return _ok(
        {"path": str(output), "validation": validate_gldf_package(output)},
        "user-supplied-photometry-and-spectra",
    )


def _handle_prepare_dialux_handoff(args: dict[str, Any]) -> dict[str, Any]:
    paths = args.get("gldf_paths", [])
    if not isinstance(paths, list):
        return _err("INVALID_ARGUMENTS", "gldf_paths must be a list")
    try:
        manifest = prepare_dialux_import_handoff(
            ifc_path=str(args["ifc_path"]),
            gldf_paths=tuple(str(path) for path in paths),
            output_manifest_path=str(args["output_manifest_path"]),
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_HANDOFF_ERROR", str(exc))
    return _ok(manifest, "supported-ifc-gldf-file-exchange")


def _handle_launch_dialux(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = launch_dialux(
            executable_path=str(args["executable_path"]),
            user_confirmed=bool(args.get("user_confirmed", False)),
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_LAUNCH_ERROR", str(exc))
    return _ok(result, "local-windows-process-launch")


def _handle_open_dialux_copy(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = open_dialux_working_copy(
            project_path=str(args["project_path"]),
            work_dir=str(args["work_dir"]) if args.get("work_dir") else None,
            user_confirmed=bool(args.get("user_confirmed", False)),
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_OPEN_COPY_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _handle_select_dialux_mode(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = select_dialux_mode(
            mode=str(args["mode"]),
            user_confirmed=bool(args.get("user_confirmed", False)),
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_UI_ACTION_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")



def _handle_import_luminaire_file(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = import_luminaire_file(
            file_path=str(args["file_path"]),
            user_confirmed=bool(args.get("user_confirmed", False)),
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_LUMINAIRE_IMPORT_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _handle_dialux_inspect_active_luminaire(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_active_luminaire(
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_ACTIVE_LUMINAIRE_ERROR", str(exc))
    return _ok(result, "native-dialux-ui-automation")


def _handle_dialux_inspect_import_menu(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_import_menu(
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_IMPORT_MENU_ERROR", str(exc))
    return _ok(result, "native-dialux-ui-automation")


def _handle_dialux_inspect_report_save_menu(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_report_save_menu(
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_REPORT_SAVE_MENU_ERROR", str(exc))
    return _ok(result, "native-dialux-ui-automation")


def _handle_dialux_inspect_project_tree(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_project_tree(
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_PROJECT_TREE_ERROR", str(exc))
    return _ok(result, "native-dialux-ui-automation")


def _handle_dialux_version(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_version()
    except (DialuxBridgeError, OSError) as exc:
        return _err("DIALUX_VERSION_ERROR", str(exc))
    return _ok(result, "local-running-executable-version")


def _handle_dialux_ui_status(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = inspect_dialux_ui()
    except (DialuxBridgeError, OSError) as exc:
        return _err("DIALUX_UI_STATUS_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")



def _handle_read_native_report(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("pdf_path"):
        return _err("INVALID_ARGUMENTS", "pdf_path is required")
    try:
        report = parse_report_pdf(str(args["pdf_path"]))
    except (DialuxReportError, OSError, ValueError) as exc:
        return _err("DIALUX_REPORT_ERROR", str(exc))
    return _ok(report.to_dict(), "native-dialux-report")



def _handle_dialux_ui_dump(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = dump_dialux_ui(
            depth=int(args.get("depth", 5)),
            max_nodes=int(args.get("max_nodes", 1000)),
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_UI_DUMP_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _handle_propose_layout(args: dict[str, Any]) -> dict[str, Any]:
    area_spec = args.get("area")
    if not isinstance(area_spec, dict):
        return _err("INVALID_ARGUMENTS", "area object is required")
    try:
        area = Area(
            width_m=float(area_spec["width_m"]),
            length_m=float(area_spec["length_m"]),
            name=str(area_spec.get("name", "Area")),
            surface=str(area_spec.get("surface", "interior")),
        )
        proposal = propose_layout(
            area,
            strategy=str(args.get("strategy", "grid")),
            spacing_m=float(args.get("spacing_m", 3.0)),
            mounting_height_m=float(args.get("mounting_height_m", 3.0)),
            margin_m=args.get("margin_m"),
        )
    except (LayoutError, KeyError, TypeError, ValueError) as exc:
        return _err("LAYOUT_ERROR", str(exc))
    return _ok(proposal.to_dict(), "external-proposal")


def _handle_parse_requirements(args: dict[str, Any]) -> dict[str, Any]:
    items = args.get("requirements")
    if not isinstance(items, list):
        return _err("INVALID_ARGUMENTS", "requirements list is required")
    try:
        parsed = parse_requirements(items)
    except RequirementError as exc:
        return _err("REQUIREMENT_ERROR", str(exc))
    return _ok({"requirements": [r.to_dict() for r in parsed]}, "project-target")


def _handle_configure_variant(args: dict[str, Any]) -> dict[str, Any]:
    try:
        config = LuminaireConfiguration(
            photometry_id=str(args.get("photometry_id") or ""),
            quantity=int(args.get("quantity", 1)),
            dimming_fraction=float(args.get("dimming_fraction", 1.0)),
            mounting_height_m=float(args.get("mounting_height_m", 3.0)),
            tilt_deg=float(args.get("tilt_deg", 0.0)),
            rotation_deg=float(args.get("rotation_deg", 0.0)),
            cct_k=int(args["cct_k"]) if args.get("cct_k") is not None else None,
            cri=int(args["cri"]) if args.get("cri") is not None else None,
            light_color_mode=str(args.get("light_color_mode", "white")),
            rgb_hex=args.get("rgb_hex"),
            luminous_flux_override_lm=args.get("luminous_flux_override_lm"),
            power_override_w=args.get("power_override_w"),
        )
    except (ConfigurationError, TypeError, ValueError) as exc:
        return _err("CONFIGURATION_ERROR", str(exc))
    return _ok(config.to_dict(), "user-luminaire-variant-metadata")


def _handle_external_calculation(args: dict[str, Any]) -> dict[str, Any]:
    items = args.get("luminaires")
    if not isinstance(items, list) or not items:
        return _err("INVALID_ARGUMENTS", "non-empty luminaires list is required")
    try:
        instances = []
        for item in items:
            if not isinstance(item, dict) or not item.get("ies_path"):
                raise CalculationError("each luminaire requires an ies_path")
            photometry = load_ies_photometry(item["ies_path"])
            instances.append(
                LuminaireInstance(
                    photometry=photometry,
                    x_m=float(item["x_m"]),
                    y_m=float(item["y_m"]),
                    mounting_height_m=float(item["mounting_height_m"]),
                    rotation_deg=float(item.get("rotation_deg", 0.0)),
                    tilt_deg=float(item.get("tilt_deg", 0.0)),
                    dimming=float(item.get("dimming", 1.0)),
                    quantity=int(item.get("quantity", 1)),
                    power_override_w=(
                        float(item["power_override_w"])
                        if item.get("power_override_w") is not None
                        else None
                    ),
                )
            )
        result = calculate_horizontal_grid(
            instances,
            width_m=float(args["width_m"]),
            length_m=float(args["length_m"]),
            grid_spacing_m=float(args.get("grid_spacing_m", 1.0)),
            plane_height_m=float(args.get("plane_height_m", 0.0)),
            maintenance_factor=float(args.get("maintenance_factor", 1.0)),
        )
    except (CalculationError, KeyError, TypeError, ValueError, OSError) as exc:
        return _err("CALCULATION_ERROR", str(exc))
    return _ok(result.to_dict(), "external-photometric-calculation")


def _handle_inspect_ifc_materials(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("ifc_path"):
        return _err("INVALID_ARGUMENTS", "ifc_path is required")
    try:
        result = inspect_ifc_materials(str(args["ifc_path"]))
    except (IfcMaterialError, OSError, TypeError, ValueError) as exc:
        return _err("IFC_MATERIAL_INSPECTION_ERROR", str(exc))
    return _ok(result, "read-only-ifc-step-inspection")


def _handle_propose_material_plan(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("ifc_path"):
        return _err("INVALID_ARGUMENTS", "ifc_path is required")
    overrides = args.get("overrides", {})
    if not isinstance(overrides, dict):
        return _err(
            "INVALID_ARGUMENTS",
            "overrides must be an object keyed by material name or profile",
        )
    try:
        result = propose_material_plan(str(args["ifc_path"]), overrides=overrides)
    except (IfcMaterialError, OSError, TypeError, ValueError) as exc:
        return _err("IFC_MATERIAL_PLAN_ERROR", str(exc))
    return _ok(result, "approval-gated-material-plan")


def _plan_result(plan: dict[str, Any], path: str) -> dict[str, Any]:
    return _ok({"path": path, "plan": plan}, "external-lighting-plan")


def _handle_plan_create(args: dict[str, Any]) -> dict[str, Any]:
    try:
        plan = new_plan(str(args["name"]), args["room"], args.get("luminaires"))
        path = save_plan(plan, str(args["output_path"]))
    except (PlanError, KeyError, TypeError) as exc:
        return _err("LIGHTING_PLAN_ERROR", str(exc))
    return _plan_result(plan, path)


def _handle_plan_edit(args: dict[str, Any]) -> dict[str, Any]:
    operations = args.get("operations")
    if not isinstance(operations, list) or not operations:
        return _err("INVALID_ARGUMENTS", "non-empty operations list is required")
    try:
        plan = edit_plan(load_plan(str(args["plan_path"])), operations)
        path = save_plan(plan, str(args["output_path"]))
    except (PlanError, KeyError, TypeError) as exc:
        return _err("LIGHTING_PLAN_ERROR", str(exc))
    return _plan_result(plan, path)


def _handle_plan_read(args: dict[str, Any]) -> dict[str, Any]:
    try:
        path = str(args["plan_path"])
        plan = load_plan(path)
    except (PlanError, KeyError) as exc:
        return _err("LIGHTING_PLAN_ERROR", str(exc))
    return _plan_result(plan, path)


def _handle_run_calculation(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = run_dialux_calculation(
            user_confirmed=bool(args.get("user_confirmed", False)),
            process_id=int(args["process_id"]) if args.get("process_id") is not None else None,
            wait_seconds=int(args.get("wait_seconds", 30)),
        )
    except (DialuxBridgeError, TypeError, ValueError, OSError) as exc:
        return _err("DIALUX_CALCULATION_ERROR", str(exc))
    return _ok(result, "local-user-session-ui-automation")


def _unsupported(name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        return _err(
            UNSUPPORTED_ERROR,
            f"{name} requires a verified, approval-gated DIALux backend; not implemented",
        )

    return handler


def build_registry() -> dict[str, ToolDefinition]:
    entries: list[ToolDefinition] = [
        ToolDefinition(
            "dialux_list_capabilities",
            "read",
            "implemented",
            lambda a: _ok({"tools": [t.to_dict() for t in REGISTRY.values()]}, "local"),
            "List implemented, partial and planned capabilities",
        ),
        ToolDefinition(
            "catalog_load_local",
            "read",
            "implemented",
            _handle_catalog_load,
            "Load user-supplied local LDT/IES photometry files",
        ),
        ToolDefinition(
            "catalog_search_local",
            "read",
            "implemented",
            _handle_catalog_search,
            "Search and rank metadata from user-supplied local IES/LDT files (no web search)",
        ),
        ToolDefinition(
            "bim_inspect_ifc_materials",
            "read",
            "implemented",
            _handle_inspect_ifc_materials,
            "Read IFC building elements, material associations and explicit reflectance properties",
        ),
        ToolDefinition(
            "bim_propose_material_plan",
            "read",
            "implemented",
            _handle_propose_material_plan,
            (
                "Create an approval-only reflectance proposal from IFC materials; "
                "does not apply changes"
            ),
        ),
        ToolDefinition(
            "design_calculate_facade",
            "read",
            "partial",
            _handle_facade_calculation,
            (
                "Calculate direct vertical illuminance on a facade grid from Type-C "
                "IES photometry; external result only"
            ),
        ),
        ToolDefinition(
            "design_propose_facade_layout",
            "read",
            "implemented",
            _handle_propose_facade_layout,
            (
                "Generate explicit facade luminaire positions and aim points, then "
                "evaluate them externally"
            ),
        ),
        ToolDefinition(
            "design_optimize_facade",
            "read",
            "implemented",
            _handle_optimize_facade,
            (
                "Iteratively adjust facade aim points against external illuminance targets; "
                "no DIALux writes"
            ),
        ),
        ToolDefinition(
            "dialux_evo_version",
            "read",
            "partial",
            _handle_dialux_version,
            (
                "Read the running DIALux executable version; exact match does not "
                "enable unverified UI writes"
            ),
        ),
        ToolDefinition(
            "dialux_open_working_copy",
            "action",
            "partial",
            _handle_open_dialux_copy,
            "Open a hash-verified working copy through the allow-listed local Windows UI bridge",
        ),

        ToolDefinition(
            "dialux_import_luminaire_file",
            "action",
            "partial",
            _handle_import_luminaire_file,
            (
                "Submit a local IES/LDT/GLDF/ULD photometry file through File > Import; "
                "does not place a fixture"
            ),
        ),
        ToolDefinition(
            "dialux_select_mode",
            "action",
            "partial",
            _handle_select_dialux_mode,
            "Select an allow-listed DIALux UI mode; does not run or save calculations",
        ),
        ToolDefinition(
            "dialux_select_tool",
            "action",
            "partial",
            _handle_select_dialux_tool,
            "Select one captured allow-listed DIALux tool tab; does not edit project data",
        ),
        ToolDefinition(
            "dialux_invoke_tool_action",
            "action",
            "partial",
            _handle_invoke_dialux_tool_action,
            (
                "Arm captured DIALux draw commands or render the native report "
                "preview on a verified disposable copy; viewport placement and "
                "PDF export are not performed"
            ),
        ),
        ToolDefinition(
            "dialux_inspect_active_luminaire",
            "read",
            "partial",
            _handle_dialux_inspect_active_luminaire,
            (
                "Read active luminaire product identity and photometry fields from the selected "
                "LuminaireArrangementTool panel; does not place or edit a luminaire instance"
            ),
        ),
        ToolDefinition(
            "dialux_inspect_import_menu",
            "read",
            "partial",
            _handle_dialux_inspect_import_menu,
            (
                "Expand File > Import and list available import menu options; does not select "
                "an option, open a file or modify the DIALux project"
            ),
        ),
        ToolDefinition(
            "dialux_inspect_report_save_menu",
            "read",
            "partial",
            _handle_dialux_inspect_report_save_menu,
            (
                "Read the native OutputTree Save as menu formats after report preview is ready; "
                "does not select a format, open a dialog or write a file"
            ),
        ),
        ToolDefinition(
            "dialux_inspect_project_tree",
            "read",
            "partial",
            _handle_dialux_inspect_project_tree,
            (
                "Read visible Project Tree nodes from the selected native DIALux ProjectTreeTool; "
                "does not expand, clear filters or modify the project"
            ),
        ),
        ToolDefinition(
            "dialux_ui_status",
            "read",
            "partial",
            _handle_dialux_ui_status,
            "Read DIALux process and UI status from the current interactive Windows session",
        ),
        ToolDefinition(
            "facade_build_rgb_gldf",
            "write",
            "implemented",
            _handle_build_rgb_gldf,
            "Build a GLDF RGB luminaire package from measured per-channel photometry and SPDs",
        ),
        ToolDefinition(
            "dialux_prepare_import_handoff",
            "write",
            "implemented",
            _handle_prepare_dialux_handoff,
            "Validate IFC/GLDF inputs and prepare a manual DIALux evo import handoff",
        ),
        ToolDefinition(
            "dialux_launch",
            "action",
            "partial",
            _handle_launch_dialux,
            "Launch a supplied DIALux executable after explicit confirmation; no calculation",
        ),
        ToolDefinition(
            "dialux_read_native_report",
            "read",
            "implemented",
            _handle_read_native_report,
            "Parse a PDF exported by DIALux evo with native report provenance",
        ),
        ToolDefinition(
            "dialux_ui_dump",
            "read",
            "partial",
            _handle_dialux_ui_dump,
            "Read a bounded DIALux UI control tree for exact version-specific automation discovery",
        ),
        ToolDefinition(
            "design_propose_layout",
            "read",
            "implemented",
            _handle_propose_layout,
            "Propose interior/exterior luminaire placements (no DIALux writes)",
        ),
        ToolDefinition(
            "design_parse_requirements",
            "read",
            "implemented",
            _handle_parse_requirements,
            "Validate tagged lighting requirements",
        ),
        ToolDefinition(
            "luminaire_configure_variant",
            "read",
            "implemented",
            _handle_configure_variant,
            "Validate non-destructive CCT/RGB/dimming and luminaire variant metadata",
        ),
        ToolDefinition(
            "design_calculate_external",
            "read",
            "implemented",
            _handle_external_calculation,
            "Calculate direct horizontal illuminance from local IES files (not native DIALux)",
        ),
        ToolDefinition(
            "lighting_plan_create",
            "write",
            "implemented",
            _handle_plan_create,
            "Create an external lighting plan (room and luminaires); not a DIALux project",
        ),
        ToolDefinition(
            "lighting_plan_edit",
            "write",
            "implemented",
            _handle_plan_edit,
            (
                "Place, move, rotate, aim or remove luminaires in an external lighting plan "
                "and save a new revision; does not edit the DIALux 3D scene"
            ),
        ),
        ToolDefinition(
            "lighting_plan_read",
            "read",
            "implemented",
            _handle_plan_read,
            "Read an external lighting plan",
        ),
        ToolDefinition(
            "dialux_run_calculation",
            "action",
            "partial",
            _handle_run_calculation,
            (
                "Press DIALux's calculation button on a working copy; does not wait for or "
                "verify completion"
            ),
        ),
    ]
    for name in sorted(WRITE_TOOLS):
        entries.append(
            ToolDefinition(name, "write", "planned", _unsupported(name), "Gated DIALux write")
        )
    return {entry.name: entry for entry in entries}


REGISTRY: dict[str, ToolDefinition] = build_registry()


def list_tools() -> list[dict[str, Any]]:
    return [tool.to_dict() for tool in REGISTRY.values()]


def dispatch(name: str, arguments: dict[str, Any] | None = None, request_id: str = "") -> dict:
    """Invoke a registered tool and attach request_id to the response."""
    args = arguments or {}
    tool = REGISTRY.get(name)
    if tool is None or tool.handler is None:
        result = _err("UNKNOWN_TOOL", f"tool not registered: {name}")
    else:
        try:
            from .execution_policy import ExecutionPolicyError, authorize_tool

            authorized_args = authorize_tool(
                name, args, status=tool.status, kind=tool.kind
            )
            result = tool.handler(authorized_args)
        except ExecutionPolicyError as exc:
            result = _err("EXECUTION_POLICY_BLOCKED", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            result = _err("INTERNAL_ERROR", str(exc))
    result["request_id"] = request_id
    result["tool"] = name
    return result
