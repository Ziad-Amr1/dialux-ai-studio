"""Read-only IFC material intelligence and approval-ready reflectance planning.

This module reads the exchange file only. It never edits the IFC model or writes materials
into DIALux. Reflectance suggestions are preliminary design assumptions, not measurements
or standards; the user must approve them before they are used in a lighting calculation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_ENTITY_START = re.compile(r"#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\(", re.IGNORECASE)
_REF = re.compile(r"#(\d+)")
_NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$")
_REFLECTANCE_WORDS = ("reflectance", "reflectionfactor", "reflectancefactor", "lightreflectance")
_OBJECT_TYPES = frozenset(
    {
        "IFCWALL", "IFCWALLSTANDARDCASE", "IFCSLAB", "IFCCURTAINWALL",
        "IFCWINDOW", "IFCDOOR", "IFCCOLUMN", "IFCBEAM", "IFCCOVERING",
        "IFCROOF", "IFCRAILING", "IFCPLATE", "IFCMEMBER", "IFCFURNISHINGELEMENT",
        "IFCBUILDINGELEMENTPART", "IFCDISCRETEACCESSORY",
    }
)

# These are cautious starting points for preliminary calculations, not universal constants.
_PROFILES: dict[str, dict[str, Any]] = {
    "white_ceiling_finish": {
        "label": "White ceiling finish",
        "default": 0.80,
        "range": [0.75, 0.90],
        "basis": "generic matte white ceiling assumption",
    },
    "matte_white_finish": {
        "label": "Matte white paint / plaster",
        "default": 0.75,
        "range": [0.70, 0.85],
        "basis": "generic matte white finish assumption",
    },
    "unpainted_concrete": {
        "label": "Unpainted concrete",
        "default": 0.40,
        "range": [0.30, 0.50],
        "basis": "generic concrete surface assumption",
    },
    "wood_finish": {
        "label": "Wood finish",
        "default": 0.35,
        "range": [0.20, 0.50],
        "basis": "generic wood finish assumption",
    },
    "carpet_finish": {
        "label": "Carpet finish",
        "default": 0.20,
        "range": [0.10, 0.30],
        "basis": "generic carpet surface assumption",
    },
    "light_hard_floor": {
        "label": "Light-coloured hard floor finish",
        "default": 0.45,
        "range": [0.30, 0.60],
        "basis": "generic light hard-floor assumption",
    },
    "dark_matte_finish": {
        "label": "Dark matte finish",
        "default": 0.15,
        "range": [0.08, 0.25],
        "basis": "generic dark matte surface assumption",
    },
}


class IfcMaterialError(ValueError):
    """The IFC input is invalid or cannot be inspected safely."""


@dataclass(frozen=True)
class _Entity:
    entity_id: int
    ifc_type: str
    args: tuple[str, ...]


def _split_top_level(value: str) -> list[str]:
    """Split STEP arguments without splitting nested aggregates or quoted strings."""
    parts: list[str] = []
    start = 0
    depth = 0
    quoted = False
    index = 0
    while index < len(value):
        char = value[index]
        if char == "'":
            if quoted and index + 1 < len(value) and value[index + 1] == "'":
                index += 2
                continue
            quoted = not quoted
        elif not quoted:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == "," and depth == 0:
                parts.append(value[start:index].strip())
                start = index + 1
        index += 1
    parts.append(value[start:].strip())
    return parts


def _skip_step_comment(text: str, index: int) -> int:
    end = text.find("*/", index + 2)
    if end < 0:
        raise IfcMaterialError("unterminated STEP block comment")
    return end + 2


def _next_entity_start(text: str, cursor: int):
    """Find an entity marker outside STEP strings and block comments."""
    index = cursor
    quoted = False
    while index < len(text):
        if text[index] == "'":
            if quoted and index + 1 < len(text) and text[index + 1] == "'":
                index += 2
                continue
            quoted = not quoted
        elif not quoted:
            if text.startswith("/*", index):
                index = _skip_step_comment(text, index)
                continue
            if text[index] == "#":
                match = _ENTITY_START.match(text, index)
                if match:
                    return match
        index += 1
    return None


def _strip_step_comments(value: str) -> str:
    """Remove block comments outside quoted STEP strings."""
    result: list[str] = []
    index = 0
    quoted = False
    while index < len(value):
        if value[index] == "'":
            if quoted and index + 1 < len(value) and value[index + 1] == "'":
                result.append("''")
                index += 2
                continue
            quoted = not quoted
            result.append(value[index])
            index += 1
            continue
        if not quoted and value.startswith("/*", index):
            index = _skip_step_comment(value, index)
            result.append(" ")
            continue
        result.append(value[index])
        index += 1
    return "".join(result)


def _iter_entities(text: str):
    """Yield STEP entity records; strings, comments and nested aggregates are preserved."""
    cursor = 0
    while match := _next_entity_start(text, cursor):
        entity_id = int(match.group(1))
        entity_type = match.group(2).upper()
        open_index = match.end() - 1
        depth = 1
        quoted = False
        index = open_index + 1
        while index < len(text):
            char = text[index]
            if char == "'":
                if quoted and index + 1 < len(text) and text[index + 1] == "'":
                    index += 2
                    continue
                quoted = not quoted
            elif not quoted:
                if text.startswith("/*", index):
                    index = _skip_step_comment(text, index)
                    continue
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                elif char == ";" and depth == 0:
                    raw_args = _strip_step_comments(text[open_index + 1:index - 1])
                    yield _Entity(entity_id, entity_type, tuple(_split_top_level(raw_args)))
                    cursor = index + 1
                    break
            index += 1
        else:
            raise IfcMaterialError(f"unterminated IFC entity #{entity_id}")
    return


def _step_string(token: str | None) -> str | None:
    if token is None:
        return None
    stripped = token.strip()
    if stripped in ("$", "*", ""):
        return None
    if len(stripped) >= 2 and stripped[0] == "'" and stripped[-1] == "'":
        return stripped[1:-1].replace("''", "'")
    return None


def _number_value(token: str | None) -> float | None:
    if token is None:
        return None
    stripped = token.strip()
    if not stripped or stripped in ("$", "*"):
        return None
    if _NUMBER.fullmatch(stripped):
        return float(stripped)
    typed = re.fullmatch(
        r"[A-Z0-9_]+\s*\(\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?)\s*\)",
        stripped,
        re.IGNORECASE,
    )
    return float(typed.group(1)) if typed else None


def _references(token: str | None) -> list[int]:
    return [int(value) for value in _REF.findall(token or "")]


def _parse_schema(text: str) -> str | None:
    match = re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", text, re.IGNORECASE)
    return match.group(1) if match else None


def _association_indices(args: tuple[str, ...]) -> tuple[int, int] | None:
    # IFC4 adds Name and Description to IfcRelAssociatesMaterial /
    # IfcRelDefinesByProperties relative to IFC2x3.
    if len(args) >= 6:
        return 4, 5
    if len(args) >= 4:
        return 2, 3
    return None


def _material_name_ids(
    entity_id: int,
    entities: dict[int, _Entity],
    *,
    depth: int = 0,
    seen: frozenset[int] = frozenset(),
) -> list[str]:
    if depth > 8 or entity_id in seen:
        return []
    entity = entities.get(entity_id)
    if entity is None:
        return []
    kind = entity.ifc_type
    args = entity.args
    if kind == "IFCMATERIAL":
        name = _step_string(args[0]) if args else None
        return [name] if name else []
    next_refs: list[int] = []
    if kind == "IFCMATERIALLAYER" and args:
        next_refs = _references(args[0])
    elif kind == "IFCMATERIALLAYERSET" and args:
        next_refs = _references(args[0])
    elif kind == "IFCMATERIALLAYERSETUSAGE" and args:
        next_refs = _references(args[0])
    elif kind == "IFCMATERIALCONSTITUENT" and len(args) >= 3:
        next_refs = _references(args[2])
    elif kind == "IFCMATERIALCONSTITUENTSET" and args:
        next_refs = _references(args[0])
    elif kind == "IFCMATERIALPROFILE" and len(args) >= 3:
        next_refs = _references(args[2])
    elif kind == "IFCMATERIALPROFILESET" and args:
        next_refs = _references(args[0])
    elif kind == "IFCMATERIALPROFILESETUSAGE" and args:
        next_refs = _references(args[0])
    names: list[str] = []
    for ref_id in next_refs:
        names.extend(
            _material_name_ids(
                ref_id,
                entities,
                depth=depth + 1,
                seen=seen | {entity_id},
            )
        )
    return list(dict.fromkeys(names))


def _reflectance_profile(material_name: str, ifc_type: str) -> str | None:
    name = material_name.casefold()
    if any(word in name for word in ("glass", "glazing", "mirror", "polished metal", "chrome")):
        return None
    if any(word in name for word in ("black", "dark", "charcoal")):
        return "dark_matte_finish"
    if "carpet" in name or "rug" in name:
        return "carpet_finish"
    if any(word in name for word in ("wood", "timber", "veneer", "parquet")):
        return "wood_finish"
    if any(word in name for word in ("concrete", "cement", "render")):
        return "unpainted_concrete"
    if any(word in name for word in ("white", "plaster", "gypsum", "matte paint", "matt paint")):
        if "ceiling" in name:
            return "white_ceiling_finish"
        return "matte_white_finish"
    if any(word in name for word in ("tile", "ceramic", "marble", "limestone", "terrazzo")):
        return "light_hard_floor"
    return None


def _reflectance_properties(
    property_set_id: int,
    entities: dict[int, _Entity],
) -> list[dict[str, Any]]:
    pset = entities.get(property_set_id)
    if pset is None or pset.ifc_type != "IFCPROPERTYSET" or len(pset.args) < 5:
        return []
    values: list[dict[str, Any]] = []
    for property_id in _references(pset.args[4]):
        prop = entities.get(property_id)
        if prop is None or prop.ifc_type != "IFCPROPERTYSINGLEVALUE" or len(prop.args) < 3:
            continue
        name = (_step_string(prop.args[0]) or "").casefold()
        compact = re.sub(r"[^a-z]", "", name)
        if not any(word in compact for word in _REFLECTANCE_WORDS):
            continue
        value = _number_value(prop.args[2])
        if value is None:
            continue
        source_value = value
        if value > 1 and value <= 100:
            value = value / 100.0
        if not 0 <= value <= 1:
            continue
        values.append(
            {
                "property": _step_string(prop.args[0]),
                "value": round(value, 5),
                "source_value": source_value,
                "source_entity_id": property_id,
                "source_property_set_id": property_set_id,
            }
        )
    return values


def _read_entities(path: str | Path) -> tuple[dict[int, _Entity], str | None]:
    source = Path(path).expanduser().resolve()
    if not source.is_file() or source.suffix.casefold() != ".ifc":
        raise IfcMaterialError(f"ifc_path must be an existing .ifc file: {source}")
    if source.stat().st_size > 256 * 1024 * 1024:
        raise IfcMaterialError("IFC file exceeds the 256 MB inspection limit")
    raw = source.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        # STEP exchange files may use an ISO-8859-1 page encoding.
        text = raw.decode("latin-1")
    if "ISO-10303-21" not in text[:8192]:
        raise IfcMaterialError("IFC file is missing the ISO-10303-21 STEP header")
    entities: dict[int, _Entity] = {}
    for entity in _iter_entities(text):
        if entity.entity_id in entities:
            raise IfcMaterialError(f"duplicate IFC entity id #{entity.entity_id}")
        entities[entity.entity_id] = entity
    if not entities:
        raise IfcMaterialError("no IFC STEP entities were found")
    return entities, _parse_schema(text)


def inspect_ifc_materials(ifc_path: str | Path) -> dict[str, Any]:
    """Read building elements, attached material names and explicit reflectance properties."""
    entities, schema = _read_entities(ifc_path)
    material_links: dict[int, list[int]] = {}
    property_links: dict[int, list[int]] = {}

    for entity in entities.values():
        if entity.ifc_type == "IFCRELASSOCIATESMATERIAL":
            indices = _association_indices(entity.args)
            if indices:
                related_index, material_index = indices
                material_ids = _references(entity.args[material_index])
                for object_id in _references(entity.args[related_index]):
                    material_links.setdefault(object_id, []).extend(material_ids)
        elif entity.ifc_type == "IFCRELDEFINESBYPROPERTIES":
            indices = _association_indices(entity.args)
            if indices:
                related_index, property_index = indices
                property_ids = _references(entity.args[property_index])
                for object_id in _references(entity.args[related_index]):
                    property_links.setdefault(object_id, []).extend(property_ids)

    objects: list[dict[str, Any]] = []
    for entity in entities.values():
        if entity.ifc_type not in _OBJECT_TYPES:
            continue
        global_id = _step_string(entity.args[0]) if entity.args else None
        name = _step_string(entity.args[2]) if len(entity.args) > 2 else None
        material_ids = list(dict.fromkeys(material_links.get(entity.entity_id, [])))
        material_names: list[str] = []
        for material_id in material_ids:
            material_names.extend(
                _material_name_ids(material_id, entities)
            )
        material_names = list(dict.fromkeys(material_names))
        reflectance_records: list[dict[str, Any]] = []
        for pset_id in property_links.get(entity.entity_id, []):
            reflectance_records.extend(_reflectance_properties(pset_id, entities))
        explicit_reflectance = reflectance_records[0] if reflectance_records else None
        materials = []
        for material_id in material_ids:
            mat_entity = entities.get(material_id)
            names = _material_name_ids(material_id, entities)
            for material_name in names:
                profile_id = _reflectance_profile(material_name, entity.ifc_type)
                profile = _PROFILES.get(profile_id) if profile_id else None
                materials.append(
                    {
                        "ifc_material_entity_id": material_id,
                        "ifc_material_type": mat_entity.ifc_type if mat_entity else None,
                        "name": material_name,
                        "reflectance": (
                            explicit_reflectance["value"] if explicit_reflectance else None
                        ),
                        "reflectance_source": (
                            "IFC property set" if explicit_reflectance else None
                        ),
                        "suggested_profile": profile_id,
                        "suggestion": profile,
                        "requires_approval": True if profile else False,
                        "applied": False,
                    }
                )
        objects.append(
            {
                "ifc_entity_id": entity.entity_id,
                "ifc_type": entity.ifc_type,
                "global_id": global_id,
                "name": name,
                "material_names": material_names,
                "materials": materials,
                "explicit_reflectance": explicit_reflectance,
                "property_set_ids": list(dict.fromkeys(property_links.get(entity.entity_id, []))),
            }
        )

    return {
        "source_ifc": str(Path(ifc_path).expanduser().resolve()),
        "schema": schema,
        "entity_count": len(entities),
        "building_element_count": len(objects),
        "material_association_count": sum(bool(item["materials"]) for item in objects),
        "elements": objects,
        "provenance": "read-only-ifc-step-inspection",
        "limitations": [
            (
                "IFC STEP relationships and common IfcMaterial, layer, constituent and profile "
                "assignments are inspected; unsupported vendor extensions may be omitted."
            ),
            (
                "Reflectance is extracted only from explicit IFC single-value properties "
                "with a reflectance-like name."
            ),
            (
                "Material-name classification is heuristic and does not identify actual "
                "measured optical properties."
            ),
            "No IFC data is changed and no material is applied to DIALux.",
        ],
    }


def propose_material_plan(
    ifc_path: str | Path,
    *,
    overrides: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Create an approval-only material/reflectance plan; never mutates IFC or DIALux."""
    report = inspect_ifc_materials(ifc_path)
    approved_overrides = overrides or {}
    for key, value in approved_overrides.items():
        if not isinstance(key, str) or not key.strip():
            raise IfcMaterialError("override keys must be non-empty material names or profile ids")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise IfcMaterialError(f"reflectance override for {key!r} must be between 0 and 1")

    plan_items: list[dict[str, Any]] = []
    for element in report["elements"]:
        for material in element["materials"]:
            current = material["reflectance"]
            profile_id = material["suggested_profile"]
            override = next(
                (
                    (key, value)
                    for key, value in approved_overrides.items()
                    if key.casefold() in (
                        material["name"].casefold(),
                        str(profile_id or "").casefold(),
                    )
                ),
                None,
            )
            if current is not None:
                action = "keep_ifc_value"
                proposed_value = current
                source = "ifc_property_set"
                reason = "An explicit reflectance property was found in the IFC property set."
            elif override is not None:
                action = "review_user_override"
                proposed_value = float(override[1])
                source = f"user_override:{override[0]}"
                reason = "A user-provided reflectance override is available for review."
            elif profile_id:
                action = "review_suggested_value"
                proposed_value = float(material["suggestion"]["default"])
                source = "heuristic_material_name_profile"
                reason = (
                    "A preliminary value was suggested from the material name; "
                    "confirm the actual finish."
                )
            else:
                action = "manual_review_required"
                proposed_value = None
                source = None
                reason = "The material name does not support a defensible reflectance suggestion."
            plan_items.append(
                {
                    "ifc_entity_id": element["ifc_entity_id"],
                    "ifc_type": element["ifc_type"],
                    "element_name": element["name"],
                    "material_name": material["name"],
                    "action": action,
                    "current_reflectance": current,
                    "proposed_reflectance": proposed_value,
                    "range": material["suggestion"]["range"] if material["suggestion"] else None,
                    "source": source,
                    "reason": reason,
                    "requires_approval": True,
                    "applied": False,
                }
            )

    return {
        "source_ifc": report["source_ifc"],
        "schema": report["schema"],
        "item_count": len(plan_items),
        "items": plan_items,
        "execution": {
            "status": "proposal_only",
            "ifc_modified": False,
            "dialux_modified": False,
            "native_calculation_started": False,
            "requires_user_approval": True,
        },
        "provenance": "approval-gated-material-plan",
        "limitations": report["limitations"],
    }
