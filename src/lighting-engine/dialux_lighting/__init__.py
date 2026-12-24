"""Lighting engine: local catalog, requirement schema and placement proposals."""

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
from .layout import PROVENANCE as PROPOSAL_PROVENANCE
from .layout import Area, LayoutError, Placement, Proposal, propose_layout
from .requirements import LEVELS, METRICS, Requirement, RequirementError, parse_requirements

__all__ = [
    "CATALOG_PROVENANCE",
    "LEVELS",
    "METRICS",
    "PROPOSAL_PROVENANCE",
    "Area",
    "Catalog",
    "CatalogError",
    "LayoutError",
    "Luminaire",
    "Placement",
    "Proposal",
    "Requirement",
    "RequirementError",
    "load_catalog",
    "parse_ies",
    "parse_ldt",
    "parse_photometry",
    "parse_requirements",
    "propose_layout",
]
