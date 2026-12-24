"""Search and rank manufacturer metadata from a user-provided local photometry catalog.

No network discovery is performed. Metadata is only as complete as the supplied IES/LDT
files; unknown manufacturer fields remain unknown rather than being inferred.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .catalog import Catalog, Luminaire


def search_local_catalog(
    catalog: Catalog,
    *,
    query: str = "",
    manufacturer: str | None = None,
    format: str | None = None,
    min_flux_lm: float | None = None,
    max_power_w: float | None = None,
    sort_by: str = "name",
) -> dict[str, Any]:
    """Filter and rank parsed local catalog records using known metadata only."""
    needle = query.casefold().strip()
    maker = manufacturer.casefold().strip() if manufacturer else None
    file_format = format.casefold().lstrip(".") if format else None
    results: list[Luminaire] = []
    for item in catalog.luminaires:
        searchable = " ".join(
            value or ""\n            for value in (item.name, item.manufacturer, item.article_no, item.source_file)
        ).casefold()
        if needle and needle not in searchable:
            continue
        if maker and maker not in (item.manufacturer or "").casefold():
            continue
        if file_format and item.format.casefold() != file_format:
            continue
        if min_flux_lm is not None and (
            item.luminous_flux_lm is None or item.luminous_flux_lm < min_flux_lm
        ):
            continue
        if max_power_w is not None and (
            item.power_w is None or item.power_w > max_power_w
        ):
            continue
        results.append(item)

    if sort_by == "efficacy":
        results.sort(
            key=lambda item: (
                -((item.luminous_flux_lm or 0) / item.power_w)
                if item.power_w and item.luminous_flux_lm is not None
                else float("inf")
            )
        )
    elif sort_by == "flux":
        results.sort(key=lambda item: item.luminous_flux_lm or -1, reverse=True)
    elif sort_by == "power":
        results.sort(key=lambda item: item.power_w if item.power_w is not None else float("inf"))
    elif sort_by == "name":
        results.sort(key=lambda item: item.name.casefold())
    else:
        raise ValueError("sort_by must be name, efficacy, flux, or power")

    records = []
    for item in results:
        record = asdict(item)
        record["efficacy_lm_w"] = (
            item.luminous_flux_lm / item.power_w
            if item.luminous_flux_lm is not None and item.power_w and item.power_w > 0
            else None
        )
        records.append(record)
    return {
        "query": query,
        "count": len(records),
        "results": records,
        "provenance": catalog.provenance,
        "limitations": [
            (\n                "Search is limited to files already supplied by the user; "
                "no manufacturer websites are queried."
            ),
            (\n                "Missing metadata is not inferred. Efficacy is shown only when "
                "flux and power are both present."
            ),
            (\n                "LDT is currently indexed as catalog metadata; the facade calculation "
                "engine currently consumes IES only."
            ),
        ],
    }
