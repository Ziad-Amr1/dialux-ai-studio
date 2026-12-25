"""Lighting engine: local catalog, photometry, calculation and layout proposals."""

from .calculation import (
    CalculationError,
    CalculationResult,
    IesPhotometry,
    LuminaireInstance,
    calculate_horizontal_grid,
    candela_at,
    load_ies_photometry,
    parse_ies_photometry,
)
from .catalog import PROVENANCE as CATALOG_PROVENANCE
from .catalog import (
    Catalog,
    CatalogError,
    Luminaire,
    load_catalog,
    parse_ies,
    parse_ldt,
    parse_photometry,
)
from .catalog_intelligence import search_local_catalog
from .configuration import ConfigurationError, LuminaireConfiguration
from .dialux_bridge import (
    DialuxBridgeError,
    dump_dialux_ui,
    import_luminaire_file,
    inspect_dialux_ui,
    inspect_dialux_version,
    launch_dialux,
    open_dialux_working_copy,
    prepare_dialux_import_handoff,
    run_dialux_calculation,
    select_dialux_mode,
    select_dialux_tool,
)
from .facade import (
    FacadeGeometry,
    FacadeLightingError,
    FacadeLuminaire,
    calculate_facade_grid,
    optimize_facade_aiming,
    propose_facade_layout,
)
from .gldf import GldfError, RgbChannel, build_rgb_gldf, validate_gldf_package
from .layout import PROVENANCE as PROPOSAL_PROVENANCE
from .layout import Area, LayoutError, Placement, Proposal, propose_layout
from .plan import PlanError, edit_plan, load_plan, new_plan, save_plan
from .requirements import LEVELS, METRICS, Requirement, RequirementError, parse_requirements

__all__ = [
    "CATALOG_PROVENANCE",
    "LEVELS",
    "METRICS",
    "PROPOSAL_PROVENANCE",
    "Area",
    "CalculationError",
    "DialuxBridgeError",
    "GldfError",
    "RgbChannel",
    "FacadeGeometry",
    "FacadeLightingError",
    "FacadeLuminaire",
    "CalculationResult",
    "Catalog",
    "CatalogError",
    "ConfigurationError",
    "IesPhotometry",
    "LayoutError",
    "Luminaire",
    "LuminaireConfiguration",
    "LuminaireInstance",
    "Placement",
    "Proposal",
    "Requirement",
    "RequirementError",
    "calculate_horizontal_grid",
    "calculate_facade_grid",
    "propose_facade_layout",
    "optimize_facade_aiming",
    "build_rgb_gldf",
    "validate_gldf_package",
    "prepare_dialux_import_handoff",
    "launch_dialux",
    "open_dialux_working_copy",
    "select_dialux_mode",
    "select_dialux_tool",
    "inspect_dialux_ui",
    "inspect_dialux_version",
    "import_luminaire_file",
    "dump_dialux_ui",
    "search_local_catalog",
    "candela_at",
    "load_catalog",
    "load_ies_photometry",
    "parse_ies",
    "parse_ies_photometry",
    "parse_ldt",
    "parse_photometry",
    "parse_requirements",
    "propose_layout",
    "PlanError",
    "edit_plan",
    "load_plan",
    "new_plan",
    "save_plan",
    "run_dialux_calculation",
]
