from __future__ import annotations

from pathlib import Path

import pytest

from dialux_mcp import dispatch, list_tools
from ifc_materials import (
    IfcMaterialError,
    inspect_ifc_materials,
    propose_material_plan,
)

IFC_HEADER = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');
FILE_NAME('test.ifc','2026-12-24T12:00:00',('Test'),('OpenAI'),'','','');
FILE_SCHEMA(('IFC4'));
ENDSEC;
DATA;
"""

IFC_FOOTER = """
ENDSEC;
END-ISO-10303-21;
"""


def write_ifc(tmp_path: Path, body: str, name: str = "model.ifc") -> Path:
    path = tmp_path / name
    path.write_text(IFC_HEADER + body + IFC_FOOTER, encoding="utf-8")
    return path


def test_inspect_direct_material_and_explicit_reflectance(tmp_path: Path) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'North wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Matte white paint',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
#4=IFCPROPERTYSINGLEVALUE('Reflectance',$,IFCREAL(0.72),$);
#5=IFCPROPERTYSET('pset',$,'Pset_Lighting',$,(#4));
#6=IFCRELDEFINESBYPROPERTIES('rel-property',$,'',$,(#1),#5);
""",
    )

    report = inspect_ifc_materials(path)

    assert report["schema"] == "IFC4"
    assert report["building_element_count"] == 1
    wall = report["elements"][0]
    assert wall["global_id"] == "wall-guid"
    assert wall["name"] == "North wall"
    assert wall["material_names"] == ["Matte white paint"]
    assert wall["explicit_reflectance"]["value"] == 0.72
    assert wall["materials"][0]["reflectance_source"] == "IFC property set"
    assert wall["materials"][0]["applied"] is False


def test_inspect_material_layer_set_recursively_resolves_layers(tmp_path: Path) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCSLAB('slab-guid',$,'Floor slab',$,$,$,$,$,.FLOOR.);
#2=IFCMATERIAL('Unpainted concrete',$,$);
#3=IFCMATERIALLAYER(#2,0.20,$,$);
#4=IFCMATERIALLAYERSET((#3),'Concrete build-up',$);
#5=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#4);
""",
    )

    report = inspect_ifc_materials(path)
    slab = report["elements"][0]

    assert slab["material_names"] == ["Unpainted concrete"]
    material = slab["materials"][0]
    assert material["suggested_profile"] == "unpainted_concrete"
    assert material["suggestion"]["default"] == 0.40


def test_material_plan_is_proposal_only_and_uses_user_override(tmp_path: Path) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'West wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Unknown composite',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
""",
    )

    plan = propose_material_plan(path, overrides={"Unknown composite": 0.63})

    assert plan["item_count"] == 1
    item = plan["items"][0]
    assert item["action"] == "review_user_override"
    assert item["proposed_reflectance"] == 0.63
    assert item["requires_approval"] is True
    assert item["applied"] is False
    assert plan["execution"] == {
        "status": "proposal_only",
        "ifc_modified": False,
        "dialux_modified": False,
        "native_calculation_started": False,
        "requires_user_approval": True,
    }


def test_unknown_and_specular_materials_are_not_assigned_guessed_reflectance(
    tmp_path: Path,
) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'Feature wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Polished aluminium',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
""",
    )

    plan = propose_material_plan(path)

    assert plan["items"][0]["action"] == "manual_review_required"
    assert plan["items"][0]["proposed_reflectance"] is None


def test_reflectance_percent_property_is_normalized_to_fraction(tmp_path: Path) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'Wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Paint',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
#4=IFCPROPERTYSINGLEVALUE('Reflection Factor',$,IFCREAL(72),$);
#5=IFCPROPERTYSET('pset',$,'Pset_Lighting',$,(#4));
#6=IFCRELDEFINESBYPROPERTIES('rel-property',$,'',$,(#1),#5);
""",
    )

    report = inspect_ifc_materials(path)

    assert report["elements"][0]["explicit_reflectance"]["value"] == 0.72
    assert report["elements"][0]["explicit_reflectance"]["source_value"] == 72.0


def test_invalid_ifc_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "broken.ifc"
    path.write_text("not an IFC file", encoding="utf-8")

    with pytest.raises(IfcMaterialError, match="STEP header"):
        inspect_ifc_materials(path)


def test_invalid_user_override_is_rejected(tmp_path: Path) -> None:
    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'Wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Unknown',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
""",
    )

    with pytest.raises(IfcMaterialError, match="between 0 and 1"):
        propose_material_plan(path, overrides={"Unknown": 72})


def test_ifc_material_mcp_tools_are_registered_and_read_only(tmp_path: Path) -> None:
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["bim_inspect_ifc_materials"]["status"] == "implemented"
    assert tools["bim_propose_material_plan"]["status"] == "implemented"

    path = write_ifc(
        tmp_path,
        """
#1=IFCWALL('wall-guid',$,'Wall',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('White plaster',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel-material',$,'',$,(#1),#2);
""",
    )
    inspect_result = dispatch("bim_inspect_ifc_materials", {"ifc_path": str(path)})
    assert inspect_result["ok"] is True
    assert inspect_result["provenance"] == "read-only-ifc-step-inspection"

    plan_result = dispatch("bim_propose_material_plan", {"ifc_path": str(path)})
    assert plan_result["ok"] is True
    assert plan_result["provenance"] == "approval-gated-material-plan"
    assert plan_result["data"]["execution"]["dialux_modified"] is False


def test_ifc_material_mcp_tool_rejects_missing_path() -> None:
    result = dispatch("bim_inspect_ifc_materials", {})
    assert result["ok"] is False
    assert result["error"]["code"] == "INVALID_ARGUMENTS"


def test_ifc2x3_material_relationship_indices_are_supported(tmp_path: Path) -> None:
    path = tmp_path / "model-ifc2x3.ifc"
    path.write_text(
        """ISO-10303-21;
HEADER;
FILE_SCHEMA(('IFC2X3'));
ENDSEC;
DATA;
#1=IFCWALL('wall-guid',$,'Timber wall',$,$,$,$,$,$);
#2=IFCMATERIAL('Timber',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel',$,(#1),#2);
ENDSEC;
END-ISO-10303-21;
""",
        encoding="utf-8",
    )

    report = inspect_ifc_materials(path)

    assert report["schema"] == "IFC2X3"
    assert report["elements"][0]["material_names"] == ["Timber"]
    assert report["elements"][0]["materials"][0]["suggested_profile"] == "wood_finish"


def test_step_comments_and_quoted_entity_markers_are_not_parsed_as_entities(
    tmp_path: Path,
) -> None:
    path = write_ifc(
        tmp_path,
        """
/* #90=IFCWALL('ignored',$,'Comment wall',$,$,$,$,$,.NOTDEFINED.); */
#1=IFCWALL('wall-guid',$,'Wall with #91=IFCBEAM($,$,$); marker',$,$,$,$,$,.NOTDEFINED.);
#2=IFCMATERIAL('Oak #92=IFCWALL($,$,$); finish',$,$);
#3=IFCRELASSOCIATESMATERIAL('rel',$,'',$,(#1),#2);
""",
    )

    report = inspect_ifc_materials(path)

    assert report["entity_count"] == 3
    assert report["building_element_count"] == 1
    wall = report["elements"][0]
    assert wall["name"] == "Wall with #91=IFCBEAM($,$,$); marker"
    assert wall["material_names"] == ["Oak #92=IFCWALL($,$,$); finish"]


def test_iso_8859_1_ifc_material_names_are_read(tmp_path: Path) -> None:
    path = tmp_path / "latin1.ifc"
    source = (
        "ISO-10303-21;\\nHEADER;\\nFILE_SCHEMA(('IFC4'));\\nENDSEC;\\nDATA;\\n"
        "#1=IFCWALL('wall-guid',$,'Cafe wall',$,$,$,$,$,.NOTDEFINED.);\\n"
        "#2=IFCMATERIAL('Wood Café',$,$);\\n"
        "#3=IFCRELASSOCIATESMATERIAL('rel',$,'',( #1 ),#2);\\n"
        "ENDSEC;\\nEND-ISO-10303-21;\\n"
    )
    path.write_bytes(source.encode("latin-1"))

    report = inspect_ifc_materials(path)

    assert report["elements"][0]["material_names"] == ["Wood Café"]
    assert report["elements"][0]["materials"][0]["suggested_profile"] == "wood_finish"
