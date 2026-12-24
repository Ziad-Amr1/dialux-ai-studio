"""External vertical-plane facade illuminance from measured IES LM-63 Type-C photometry.

This is a direct-light calculation only. It does not model interreflection, glazing,
surface reflectance, obstructions, spectral colour mixing, or native DIALux results.
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from .calculation import IesPhotometry, candela_at


class FacadeLightingError(ValueError):
    """Invalid facade geometry, luminaire setup, or photometry."""


SUPPORTED_LUMINAIRE_TYPES = frozenset(
    {"wall_washer", "grazing", "floodlight", "linear"}
)


@dataclass(frozen=True)
class FacadeGeometry:
    width_m: float
    height_m: float
    origin_x_m: float = 0.0
    origin_y_m: float = 0.0
    origin_z_m: float = 0.0
    azimuth_deg: float = 0.0
    grid_spacing_m: float = 0.5
    name: str = "Facade"

    def __post_init__(self) -> None:
        if self.width_m <= 0 or self.height_m <= 0 or self.grid_spacing_m <= 0:
            raise FacadeLightingError("facade dimensions and grid spacing must be > 0")


@dataclass(frozen=True)
class FacadeLuminaire:
    photometry: IesPhotometry
    luminaire_type: str
    x_m: float
    y_m: float
    z_m: float
    aim_x_m: float
    aim_y_m: float
    aim_z_m: float
    roll_deg: float = 0.0
    dimming: float = 1.0
    quantity: int = 1
    cct_k: int | None = None
    rgb_hex: str | None = None
    product_id: str | None = None

    def __post_init__(self) -> None:
        if self.luminaire_type not in SUPPORTED_LUMINAIRE_TYPES:
            raise FacadeLightingError(
                f"luminaire_type must be one of {sorted(SUPPORTED_LUMINAIRE_TYPES)}"
            )
        if not 0 < self.dimming <= 1 or self.quantity < 1:
            raise FacadeLightingError("dimming must be in (0, 1] and quantity >= 1")
        if self.cct_k is not None and not 1000 <= self.cct_k <= 20000:
            raise FacadeLightingError("cct_k must be between 1000 and 20000")
        if self.rgb_hex is not None and (
            len(self.rgb_hex) != 7 or not self.rgb_hex.startswith("#")
            or any(ch not in "0123456789abcdefABCDEF" for ch in self.rgb_hex[1:])
        ):
            raise FacadeLightingError("rgb_hex must use #RRGGBB format")


@dataclass(frozen=True)
class FacadeLightingResult:
    engine: str
    provenance: str
    facade_name: str
    average_vertical_lux: float
    minimum_vertical_lux: float
    maximum_vertical_lux: float
    uniformity_u0: float
    point_count: int
    grid_spacing_m: float
    hotspot_threshold_ratio: float
    hotspot_count: int
    grid: tuple[dict[str, float], ...]
    luminaire_summary: tuple[dict, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def _unit(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(sum(component * component for component in vector))
    if length < 1e-9:
        raise FacadeLightingError("luminaire aim point must differ from its position")
    return tuple(component / length for component in vector)


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _cross(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _facade_axes(azimuth_deg: float) -> tuple[
    tuple[float, float, float], tuple[float, float, float]
]:
    angle = math.radians(azimuth_deg)
    horizontal = (-math.sin(angle), math.cos(angle), 0.0)
    normal = (math.cos(angle), math.sin(angle), 0.0)
    return horizontal, normal


def _grid_axis(extent: float, spacing: float) -> list[float]:
    count = max(1, math.ceil(extent / spacing))
    return [min(extent, (index + 0.5) * spacing) for index in range(count)]


def _direct_vertical_lux(
    luminaire: FacadeLuminaire,
    point: tuple[float, float, float],
    facade_normal: tuple[float, float, float],
) -> float:
    ray = _unit(
        (point[0] - luminaire.x_m, point[1] - luminaire.y_m, point[2] - luminaire.z_m)
    )
    distance = math.sqrt(
        (point[0] - luminaire.x_m) ** 2
        + (point[1] - luminaire.y_m) ** 2
        + (point[2] - luminaire.z_m) ** 2
    )
    aim = _unit(
        (
            luminaire.aim_x_m - luminaire.x_m,
            luminaire.aim_y_m - luminaire.y_m,
            luminaire.aim_z_m - luminaire.z_m,
        )
    )

    # C0 is the projection of world-up onto the plane perpendicular to the
    # luminaire's aiming axis. This establishes a deterministic local C-plane frame.
    world_up = (0.0, 0.0, 1.0)
    vertical_ref_raw = tuple(world_up[i] - _dot(world_up, aim) * aim[i] for i in range(3))
    if math.sqrt(_dot(vertical_ref_raw, vertical_ref_raw)) < 1e-8:
        vertical_ref_raw = (1.0, 0.0, 0.0)
    vertical_ref = _unit(vertical_ref_raw)
    roll = math.radians(luminaire.roll_deg)
    cross_axis = _cross(aim, vertical_ref)
    vertical_ref = _unit(
        tuple(
            vertical_ref[i] * math.cos(roll) + cross_axis[i] * math.sin(roll)
            + aim[i] * _dot(aim, vertical_ref) * (1 - math.cos(roll))
            for i in range(3)
        )
    )
    horizontal_ref = _unit(_cross(vertical_ref, aim))

    gamma = math.degrees(math.acos(min(1.0, max(-1.0, _dot(ray, aim)))))
    c_angle = math.degrees(
        math.atan2(_dot(ray, vertical_ref), _dot(ray, horizontal_ref))
    ) % 360.0
    # Never let the underlying interpolator silently clamp an unrepresented angle.
    if not (
        luminaire.photometry.vertical_angles_deg[0] - 1e-6
        <= gamma
        <= luminaire.photometry.vertical_angles_deg[-1] + 1e-6
    ):
        raise FacadeLightingError(
            f"IES vertical-angle coverage does not include requested gamma={gamma:.2f} deg"
        )
    if not (
        luminaire.photometry.horizontal_angles_deg[0] - 1e-6
        <= c_angle
        <= luminaire.photometry.horizontal_angles_deg[-1] + 1e-6
    ):
        raise FacadeLightingError(
            f"IES C-angle coverage does not include requested C={c_angle:.2f} deg; "
            "symmetry expansion is not inferred"
        )
    intensity = candela_at(luminaire.photometry, gamma, c_angle)
    incidence = max(0.0, _dot(facade_normal, _unit(
        (luminaire.x_m - point[0], luminaire.y_m - point[1], luminaire.z_m - point[2])
    )))
    return intensity * incidence * luminaire.dimming * luminaire.quantity / (distance**2)


def calculate_facade_grid(
    facade: FacadeGeometry,
    luminaires: Iterable[FacadeLuminaire],
    *,
    maintenance_factor: float = 1.0,
    hotspot_threshold_ratio: float = 1.5,
) -> FacadeLightingResult:
    """Calculate direct vertical illuminance on a vertical facade grid.

    Photometric angles are interpreted in a Type-C local frame whose C0 reference
    is derived from the luminaire aim vector. The source IES file must therefore
    match the real fixture's orientation convention; validate against the vendor
    photometric report before using for final design.
    """
    lights = tuple(luminaires)
    if not lights:
        raise FacadeLightingError("at least one luminaire is required")
    if not 0 < maintenance_factor <= 1:
        raise FacadeLightingError("maintenance_factor must be in (0, 1]")
    if not math.isfinite(hotspot_threshold_ratio) or hotspot_threshold_ratio < 1.0:
        raise FacadeLightingError("hotspot_threshold_ratio must be finite and >= 1.0")
    if any(light.photometry.photometric_type != 1 for light in lights):
        raise FacadeLightingError("only Type-C IES photometry is supported")

    horizontal, normal = _facade_axes(facade.azimuth_deg)
    xs = _grid_axis(facade.width_m, facade.grid_spacing_m)
    zs = _grid_axis(facade.height_m, facade.grid_spacing_m)
    samples: list[dict[str, float]] = []
    values: list[float] = []
    for z in zs:
        for x in xs:
            point = (
                facade.origin_x_m + horizontal[0] * x,
                facade.origin_y_m + horizontal[1] * x,
                facade.origin_z_m + z,
            )
            lux = sum(_direct_vertical_lux(light, point, normal) for light in lights)
            lux *= maintenance_factor
            values.append(lux)
            samples.append({"x_m": round(x, 4), "z_m": round(z, 4), "vertical_lux": lux})

    average = sum(values) / len(values)
    minimum, maximum = min(values), max(values)
    threshold = average * hotspot_threshold_ratio
    hotspot_count = 0
    flagged_samples: list[dict[str, float | bool]] = []
    for sample in samples:
        hotspot = sample["vertical_lux"] >= threshold and threshold > 0
        hotspot_count += int(hotspot)
        flagged_samples.append({**sample, "hotspot": hotspot})
    return FacadeLightingResult(
        engine="external-facade-vertical-v1",
        provenance="external-photometric-calculation",
        facade_name=facade.name,
        average_vertical_lux=average,
        minimum_vertical_lux=minimum,
        maximum_vertical_lux=maximum,
        uniformity_u0=minimum / average if average > 0 else 0.0,
        point_count=len(values),
        grid_spacing_m=facade.grid_spacing_m,
        hotspot_threshold_ratio=hotspot_threshold_ratio,
        hotspot_count=hotspot_count,
        grid=tuple(flagged_samples),
        luminaire_summary=tuple(
            {
                "type": light.luminaire_type,
                "product_id": light.product_id,
                "photometry_file": light.photometry.source_file,
                "cct_k": light.cct_k,
                "rgb_hex": light.rgb_hex,
                "colour_mode": "metadata_only",
            }
            for light in lights
        ),
        warnings=(
            "Direct light only: interreflection, facade reflectance, glazing, "
            "obstructions and spill are omitted.",
            "Type-C IES only; LDT ingestion is not yet connected to this calculator.",
            "C-plane orientation is derived from the aim vector; confirm vendor C0 "
            "orientation before design sign-off.",
            "CCT/RGB are metadata only; no spectral, colour-mixing or rendered "
            "RGB simulation is performed.",
            "Uniformity is min/average for the sampled grid; hotspot flags are a "
            "configurable peak-to-average heuristic, not a glare, scalloping or "
            "code-compliance assessment.",
            "External result only; not a native DIALux calculation.",
        )
    )
