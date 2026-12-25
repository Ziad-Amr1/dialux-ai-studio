"""External vertical-plane facade illuminance from measured IES LM-63 Type-C photometry.

This is a direct-light calculation only. It does not model interreflection, glazing,
surface reflectance, obstructions, spectral colour mixing, or native DIALux results.
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, replace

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
        dimensions = (
            self.width_m, self.height_m, self.origin_x_m, self.origin_y_m,
            self.origin_z_m, self.azimuth_deg, self.grid_spacing_m,
        )
        if not all(math.isfinite(value) for value in dimensions):
            raise FacadeLightingError("facade dimensions and coordinates must be finite")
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
        coordinates = (
            self.x_m, self.y_m, self.z_m, self.aim_x_m, self.aim_y_m,
            self.aim_z_m, self.roll_deg, self.dimming,
        )
        if not all(math.isfinite(value) for value in coordinates):
            raise FacadeLightingError("luminaire coordinates, roll and dimming must be finite")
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
    hotspot_points: tuple[dict[str, float], ...]
    grid: tuple[dict[str, object], ...]
    rgb_preview_grid: tuple[dict[str, object], ...]
    type_analysis: tuple[dict[str, object], ...]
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



def _srgb_to_linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(value: float) -> int:
    value = min(1.0, max(0.0, value))
    encoded = 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
    return round(encoded * 255)


def _rgb_preview(
    contributions: list[float],
    lights: tuple[FacadeLuminaire, ...],
    total_lux: float,
    reference_lux: float = 500.0,
) -> str | None:
    """Relative lux-weighted sRGB preview; not a spectral or colourimetric calculation."""
    if not all(light.rgb_hex for light in lights):
        return None
    total = sum(contributions)
    if total <= 0:
        return "#000000"
    mixed = [0.0, 0.0, 0.0]
    for contribution, light in zip(contributions, lights, strict=True):
        channels = tuple(int(light.rgb_hex[index:index + 2], 16) for index in (1, 3, 5))
        for index, channel in enumerate(channels):
            mixed[index] += contribution * _srgb_to_linear(channel) / total
    brightness = min(1.0, max(0.0, total_lux / reference_lux))
    return "#" + "".join(f"{_linear_to_srgb(channel * brightness):02X}" for channel in mixed)


def detect_hotspots(
    samples: list[dict[str, object]],
    *,
    x_count: int,
    z_count: int,
    average_lux: float,
    global_threshold_ratio: float = 1.8,
    local_prominence_ratio: float = 1.25,
) -> tuple[dict[str, float], ...]:
    """Flag local maxima that exceed both global and neighborhood thresholds."""
    if x_count < 1 or z_count < 1 or len(samples) != x_count * z_count:
        raise FacadeLightingError("grid dimensions do not match sample count")
    if global_threshold_ratio < 1 or local_prominence_ratio <= 1:
        raise FacadeLightingError("hotspot ratios must be >= 1 and > 1 respectively")
    matrix = [
        [float(samples[z * x_count + x]["vertical_lux"]) for x in range(x_count)]
        for z in range(z_count)
    ]
    threshold = average_lux * global_threshold_ratio
    hotspots: list[dict[str, float]] = []
    for z in range(z_count):
        for x in range(x_count):
            value = matrix[z][x]
            neighbours = [
                matrix[nz][nx]
                for nz in range(max(0, z - 1), min(z_count, z + 2))
                for nx in range(max(0, x - 1), min(x_count, x + 2))
                if (nx, nz) != (x, z)
            ]
            if value < threshold:
                continue
            if neighbours and (
                value <= max(neighbours)
                or value < (sum(neighbours) / len(neighbours)) * local_prominence_ratio
            ):
                continue
            hotspots.append(
                {
                    "x_m": float(samples[z * x_count + x]["x_m"]),
                    "z_m": float(samples[z * x_count + x]["z_m"]),
                    "vertical_lux": value,
                    "global_peak_to_average": value / average_lux if average_lux > 0 else 0.0,
                    "local_prominence": (
                        value / (sum(neighbours) / len(neighbours))
                        if neighbours and sum(neighbours) > 0
                        else 0.0
                    ),
                }
            )
    return tuple(hotspots)



def _photometry_summary(light: FacadeLuminaire) -> dict[str, object]:
    photometry = light.photometry
    mean_by_vertical = [
        sum(row[index] for row in photometry.candela) / len(photometry.candela)
        for index in range(len(photometry.vertical_angles_deg))
    ]
    peak = max(mean_by_vertical)
    peak_index = mean_by_vertical.index(peak)
    half_peak_angles = [
        angle
        for angle, intensity in zip(
            photometry.vertical_angles_deg, mean_by_vertical, strict=True
        )
        if intensity >= peak * 0.5
    ]
    c0_index = next(
        (
            index
            for index, angle in enumerate(photometry.horizontal_angles_deg)
            if abs(angle) < 1e-6
        ),
        None,
    )
    c180_index = next(
        (
            index
            for index, angle in enumerate(photometry.horizontal_angles_deg)
            if abs(angle - 180.0) < 1e-6
        ),
        None,
    )
    asymmetry_ratio = None
    if c0_index is not None and c180_index is not None:
        c0_values = photometry.candela[c0_index]
        c180_values = photometry.candela[c180_index]
        c0_mean = sum(c0_values) / len(c0_values)
        c180_mean = sum(c180_values) / len(c180_values)
        if min(c0_mean, c180_mean) > 0:
            asymmetry_ratio = max(c0_mean, c180_mean) / min(c0_mean, c180_mean)
    return {
        "photometric_type": photometry.photometric_type,
        "peak_mean_candela": peak,
        "peak_vertical_angle_deg": photometry.vertical_angles_deg[peak_index],
        "vertical_half_peak_span_deg": (
            max(half_peak_angles) - min(half_peak_angles) if half_peak_angles else 0.0
        ),
        "horizontal_c_plane_count": len(photometry.horizontal_angles_deg),
        "horizontal_angular_coverage_deg": (
            photometry.horizontal_angles_deg[-1] - photometry.horizontal_angles_deg[0]
        ),
        "c0_to_c180_asymmetry_ratio": asymmetry_ratio,
    }



def _mounting_summary(
    facade: FacadeGeometry,
    light: FacadeLuminaire,
    normal: tuple[float, float, float],
    horizontal: tuple[float, float, float],
) -> dict[str, object]:
    offset = (
        light.x_m - facade.origin_x_m,
        light.y_m - facade.origin_y_m,
        light.z_m - facade.origin_z_m,
    )
    signed_setback = _dot(offset, normal)
    aim = _unit(
        (
            light.aim_x_m - light.x_m,
            light.aim_y_m - light.y_m,
            light.aim_z_m - light.z_m,
        )
    )
    toward_facade = tuple(-component for component in normal)
    alignment = min(1.0, max(-1.0, _dot(aim, toward_facade)))
    notes = {
        "wall_washer": (
            "Check measured vertical throw and C-plane asymmetry against "
            "the vendor wall-wash report."
        ),
        "grazing": (
            "Review the reported setback and aiming against the intended grazing detail; "
            "surface texture and reflected luminance are not modelled."
        ),
        "floodlight": (
            "Use the measured beam spread and aiming; spill outside the facade "
            "grid is not modelled."
        ),
        "linear": (
            "Use individual fixture coordinates; verify the reported spacing "
            "against the actual linear run."
        ),
    }
    return {
        "setback_from_facade_m": abs(signed_setback),
        "signed_setback_from_facade_m": signed_setback,
        "setback_to_facade_height_ratio": (
            abs(signed_setback) / facade.height_m if facade.height_m > 0 else None
        ),
        "mounting_height_above_facade_base_m": light.z_m - facade.origin_z_m,
        "aim_target_local_x_m": (
            (light.aim_x_m - facade.origin_x_m) * horizontal[0]
            + (light.aim_y_m - facade.origin_y_m) * horizontal[1]
        ),
        "aim_target_z_m": light.aim_z_m - facade.origin_z_m,
        "aim_deviation_from_facade_normal_deg": math.degrees(math.acos(alignment)),
        "type_specific_review": notes[light.luminaire_type],
    }


def _type_distribution_analysis(
    facade: FacadeGeometry,
    lights: tuple[FacadeLuminaire, ...],
    horizontal: tuple[float, float, float],
    type_values: dict[str, list[float]],
) -> tuple[dict[str, object], ...]:
    grouped: dict[str, list[FacadeLuminaire]] = {}
    for light in lights:
        grouped.setdefault(light.luminaire_type, []).append(light)
    reports: list[dict[str, object]] = []
    for kind, fixtures in sorted(grouped.items()):
        local_positions = sorted(
            (light.x_m - facade.origin_x_m) * horizontal[0]
            + (light.y_m - facade.origin_y_m) * horizontal[1]
            for light in fixtures
        )
        spacings = [b - a for a, b in zip(local_positions, local_positions[1:], strict=False)]
        mean_spacing = sum(spacings) / len(spacings) if spacings else None
        spacing_cv = None
        if spacings and mean_spacing and mean_spacing > 0:
            variance = sum((value - mean_spacing) ** 2 for value in spacings) / len(spacings)
            spacing_cv = math.sqrt(variance) / mean_spacing
        values = type_values.get(kind, [])
        average = sum(values) / len(values) if values else 0.0
        minimum = min(values) if values else 0.0
        maximum = max(values) if values else 0.0
        reports.append(
            {
                "luminaire_type": kind,
                "fixture_count": len(fixtures),
                "average_contribution_lux": average,
                "minimum_contribution_lux": minimum,
                "maximum_contribution_lux": maximum,
                "uniformity_u0": minimum / average if average > 0 else 0.0,
                "distribution_source": "each_fixture_vendor_ies_photometry",
                "mounting_positions_along_facade_m": [round(value, 4) for value in local_positions],
                "mean_spacing_m": mean_spacing,
                "spacing_coefficient_of_variation": spacing_cv,
                "photometry_files": [light.photometry.source_file for light in fixtures],
                "interpretation": (
                    "Linear fixtures are evaluated at their supplied individual coordinates; "
                    "quantity does not create an automatic row."
                    if kind == "linear"
                    else "The label describes design intent only; the actual beam distribution "
                    "comes from the supplied IES file."
                ),
            }
        )
    return tuple(reports)


def calculate_facade_grid(
    facade: FacadeGeometry,
    luminaires: Iterable[FacadeLuminaire],
    *,
    maintenance_factor: float = 1.0,
    hotspot_threshold_ratio: float = 1.8,
    hotspot_local_prominence_ratio: float = 1.25,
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
    if (
        not math.isfinite(hotspot_local_prominence_ratio)
        or hotspot_local_prominence_ratio <= 1.0
    ):
        raise FacadeLightingError("hotspot_local_prominence_ratio must be finite and > 1.0")
    if any(light.photometry.photometric_type != 1 for light in lights):
        raise FacadeLightingError("only Type-C IES photometry is supported")

    horizontal, normal = _facade_axes(facade.azimuth_deg)
    xs = _grid_axis(facade.width_m, facade.grid_spacing_m)
    zs = _grid_axis(facade.height_m, facade.grid_spacing_m)
    samples: list[dict[str, object]] = []
    rgb_samples: list[dict[str, object]] = []
    values: list[float] = []
    type_values: dict[str, list[float]] = {}
    for z in zs:
        for x in xs:
            point = (
                facade.origin_x_m + horizontal[0] * x,
                facade.origin_y_m + horizontal[1] * x,
                facade.origin_z_m + z,
            )
            contributions = [
                _direct_vertical_lux(light, point, normal) * maintenance_factor
                for light in lights
            ]
            lux = sum(contributions)
            values.append(lux)
            point_type_values: dict[str, float] = {}
            for light, contribution in zip(lights, contributions, strict=True):
                point_type_values[light.luminaire_type] = (
                    point_type_values.get(light.luminaire_type, 0.0) + contribution
                )
            for kind, contribution in point_type_values.items():
                type_values.setdefault(kind, []).append(contribution)
            sample = {"x_m": round(x, 4), "z_m": round(z, 4), "vertical_lux": lux}
            samples.append(sample)
            rgb_samples.append(
                {
                    "x_m": round(x, 4),
                    "z_m": round(z, 4),
                    "rgb_hex": _rgb_preview(contributions, lights, lux),
                    "relative_brightness": min(1.0, lux / 500.0),
                    "mode": "relative_additive_srgb_preview",
                }
            )

    average = sum(values) / len(values)
    minimum, maximum = min(values), max(values)
    hotspots = detect_hotspots(
        samples,
        x_count=len(xs),
        z_count=len(zs),
        average_lux=average,
        global_threshold_ratio=hotspot_threshold_ratio,
        local_prominence_ratio=hotspot_local_prominence_ratio,
    )
    flagged_samples = []
    hotspot_coordinates = {(item["x_m"], item["z_m"]) for item in hotspots}
    for sample in samples:
        flagged_samples.append(
            {
                **sample,
                "hotspot": (sample["x_m"], sample["z_m"]) in hotspot_coordinates,
            }
        )
    type_analysis = _type_distribution_analysis(facade, lights, horizontal, type_values)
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
        hotspot_count=len(hotspots),
        hotspot_points=hotspots,
        grid=tuple(flagged_samples),
        rgb_preview_grid=tuple(rgb_samples),
        type_analysis=type_analysis,
        luminaire_summary=tuple(
            {
                "type": light.luminaire_type,
                "product_id": light.product_id,
                "photometry_file": light.photometry.source_file,
                "photometry_summary": _photometry_summary(light),
                "mounting_summary": _mounting_summary(facade, light, normal, horizontal),
                "cct_k": light.cct_k,
                "rgb_hex": light.rgb_hex,
                "colour_mode": (
                    "relative_additive_srgb_preview"
                    if all(item.rgb_hex for item in lights)
                    else "metadata_only"
                ),
            }
            for light in lights
        ),
        warnings=(
            "Direct light only: interreflection, facade reflectance, glazing, "
            "obstructions and spill are omitted.",
            "Type-C IES only; LDT ingestion is not yet connected to this calculator.",
            "C-plane orientation is derived from the aim vector; confirm vendor C0 "
            "orientation before design sign-off.",
            "RGB grid is a relative lux-weighted sRGB preview, not spectral, "
            "radiometric or colourimetric rendering; use measured channel SPDs for "
            "DIALux multi-channel evaluation.",
            "Hotspots are local maxima above global and local prominence thresholds; "
            "they are screening flags, not a glare or code-compliance assessment.",
            "Wall washer, grazing, floodlight and linear labels do not synthesize optics; "
            "each distribution comes from the supplied vendor IES file.",
            "Linear layout spacing is analysed from explicit fixture coordinates; "
            "quantity does not generate extra fixture positions.",
            "External result only; not a native DIALux calculation.",
        )
    )


def propose_facade_layout(
    facade: FacadeGeometry,
    photometry: IesPhotometry,
    *,
    luminaire_type: str,
    count: int,
    setback_m: float,
    mounting_height_m: float,
    aim_height_m: float,
    margin_m: float = 0.25,
    roll_deg: float = 0.0,
    dimming: float = 1.0,
    cct_k: int | None = None,
    rgb_hex: str | None = None,
    product_id: str | None = None,
    maintenance_factor: float = 1.0,
    hotspot_threshold_ratio: float = 1.8,
    hotspot_local_prominence_ratio: float = 1.25,
) -> dict[str, object]:
    """Propose and externally evaluate an evenly spaced single-row facade layout.

    The positive facade normal is treated as the exterior side. Fixtures are placed
    at the requested positive setback and each is aimed at the facade plane at the
    same lateral coordinate and explicit target height. This is a transparent
    geometric starting proposal, not an automatic DIALux scene edit or a claim that
    this spacing/aim is optimal.
    """
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 100:
        raise FacadeLightingError("count must be an integer between 1 and 100")
    numeric = (setback_m, mounting_height_m, aim_height_m, margin_m, roll_deg, dimming)
    if not all(math.isfinite(value) for value in numeric):
        raise FacadeLightingError("layout dimensions and settings must be finite")
    if setback_m <= 0:
        raise FacadeLightingError("setback_m must be > 0 on the exterior side of the facade")
    if mounting_height_m < 0:
        raise FacadeLightingError("mounting_height_m must be >= 0")
    if not 0 <= aim_height_m <= facade.height_m:
        raise FacadeLightingError("aim_height_m must be within the facade height")
    if margin_m < 0 or 2 * margin_m >= facade.width_m:
        raise FacadeLightingError("margin_m must be >= 0 and less than half the facade width")
    if not 0 < dimming <= 1:
        raise FacadeLightingError("dimming must be in (0, 1]")

    if count == 1:
        local_positions = [facade.width_m / 2]
    else:
        usable_width = facade.width_m - 2 * margin_m
        spacing = usable_width / (count - 1)
        local_positions = [margin_m + index * spacing for index in range(count)]

    horizontal, normal = _facade_axes(facade.azimuth_deg)
    fixtures: list[FacadeLuminaire] = []
    placements: list[dict[str, object]] = []
    for index, local_x in enumerate(local_positions, start=1):
        position = (
            facade.origin_x_m + horizontal[0] * local_x + normal[0] * setback_m,
            facade.origin_y_m + horizontal[1] * local_x + normal[1] * setback_m,
            facade.origin_z_m + mounting_height_m,
        )
        target = (
            facade.origin_x_m + horizontal[0] * local_x,
            facade.origin_y_m + horizontal[1] * local_x,
            facade.origin_z_m + aim_height_m,
        )
        fixture = FacadeLuminaire(
            photometry=photometry,
            luminaire_type=luminaire_type,
            x_m=position[0],
            y_m=position[1],
            z_m=position[2],
            aim_x_m=target[0],
            aim_y_m=target[1],
            aim_z_m=target[2],
            roll_deg=roll_deg,
            dimming=dimming,
            cct_k=cct_k,
            rgb_hex=rgb_hex,
            product_id=product_id,
        )
        fixtures.append(fixture)
        placements.append(
            {
                "id": f"F-{index:03d}",
                "luminaire_type": luminaire_type,
                "photometry_file": photometry.source_file,
                "local_position_along_facade_m": round(local_x, 4),
                "position_m": {
                    "x": round(position[0], 4),
                    "y": round(position[1], 4),
                    "z": round(position[2], 4),
                },
                "aim_point_m": {
                    "x": round(target[0], 4),
                    "y": round(target[1], 4),
                    "z": round(target[2], 4),
                },
                "roll_deg": roll_deg,
                "dimming": dimming,
            }
        )

    result = calculate_facade_grid(
        facade,
        fixtures,
        maintenance_factor=maintenance_factor,
        hotspot_threshold_ratio=hotspot_threshold_ratio,
        hotspot_local_prominence_ratio=hotspot_local_prominence_ratio,
    )
    actual_spacing = (
        local_positions[1] - local_positions[0] if len(local_positions) > 1 else None
    )
    return {
        "schema": "dialux-ai.facade-layout-proposal/1",
        "provenance": "external-facade-layout-proposal",
        "native_dialux": False,
        "requires_approval": True,
        "facade": asdict(facade),
        "layout": {
            "strategy": "single_linear_row",
            "luminaire_type": luminaire_type,
            "count": count,
            "setback_m": setback_m,
            "mounting_height_m": mounting_height_m,
            "aim_height_m": aim_height_m,
            "margin_m": margin_m,
            "spacing_m": actual_spacing,
            "aiming_rule": (
                "Each fixture aims to the facade plane at its own lateral coordinate "
                "and the requested common target height."
            ),
        },
        "placements": placements,
        "external_calculation": result.to_dict(),
        "warnings": [
            "Proposal only: no luminaire was inserted into the DIALux 3D scene.",
            "Spacing and target height are explicit user inputs, not a claimed optimum.",
            "Direct vertical illuminance only; interreflection, facade reflectance, glazing, "
            "obstructions and spill are omitted.",
            "Validate the selected IES orientation and layout against manufacturer data "
            "and a native DIALux calculation before design sign-off.",
        ],
    }


def optimize_facade_aiming(
    facade: FacadeGeometry,
    luminaires: Iterable[FacadeLuminaire],
    *,
    target_average_lux: float | None = None,
    minimum_uniformity_u0: float | None = None,
    max_hotspots: int | None = None,
    aim_step_m: float = 0.5,
    max_iterations: int = 4,
    average_tolerance_fraction: float = 0.1,
    maintenance_factor: float = 1.0,
    hotspot_threshold_ratio: float = 1.8,
    hotspot_local_prominence_ratio: float = 1.25,
) -> dict[str, object]:
    """Coordinate-search facade aim points against external photometric targets.

    Only aim points are adjusted. Fixture positions, counts, photometry and types are
    fixed. The algorithm is deterministic and bounded; it is a local search, not a
    global optimum or a native DIALux workflow.
    """
    lights = tuple(luminaires)
    if not lights:
        raise FacadeLightingError("at least one luminaire is required")
    if len(lights) > 12:
        raise FacadeLightingError("at most 12 luminaires may be optimized in one request")
    if target_average_lux is None and minimum_uniformity_u0 is None and max_hotspots is None:
        raise FacadeLightingError("provide at least one lighting target")
    if target_average_lux is not None and (
        not math.isfinite(target_average_lux) or target_average_lux <= 0
    ):
        raise FacadeLightingError("target_average_lux must be finite and > 0")
    if minimum_uniformity_u0 is not None and (
        not math.isfinite(minimum_uniformity_u0) or not 0 <= minimum_uniformity_u0 <= 1
    ):
        raise FacadeLightingError("minimum_uniformity_u0 must be between 0 and 1")
    if max_hotspots is not None and (
        isinstance(max_hotspots, bool) or not isinstance(max_hotspots, int) or max_hotspots < 0
    ):
        raise FacadeLightingError("max_hotspots must be a non-negative integer")
    if not math.isfinite(aim_step_m) or aim_step_m <= 0:
        raise FacadeLightingError("aim_step_m must be finite and > 0")
    if (
        isinstance(max_iterations, bool)
        or not isinstance(max_iterations, int)
        or not 1 <= max_iterations <= 10
    ):
        raise FacadeLightingError(
            "max_iterations must be an integer between 1 and 10"
        )
    if not math.isfinite(average_tolerance_fraction) or not 0 <= average_tolerance_fraction <= 1:
        raise FacadeLightingError("average_tolerance_fraction must be between 0 and 1")

    grid_points = math.ceil(facade.width_m / facade.grid_spacing_m) * math.ceil(
        facade.height_m / facade.grid_spacing_m
    )
    if grid_points > 5000:
        raise FacadeLightingError("optimization grid exceeds 5000 points; increase grid_spacing_m")

    horizontal, normal = _facade_axes(facade.azimuth_deg)
    aim_coordinates: list[tuple[float, float]] = []
    for light in lights:
        offset = (
            light.aim_x_m - facade.origin_x_m,
            light.aim_y_m - facade.origin_y_m,
            light.aim_z_m - facade.origin_z_m,
        )
        signed_plane_offset = _dot(offset, normal)
        if abs(signed_plane_offset) > 0.05:
            raise FacadeLightingError(
                "all initial aim points must lie on the facade plane within 0.05 m"
            )
        local_x = _dot(offset, horizontal)
        local_z = light.aim_z_m - facade.origin_z_m
        if not 0 <= local_x <= facade.width_m or not 0 <= local_z <= facade.height_m:
            raise FacadeLightingError("all initial aim points must lie within the facade bounds")
        aim_coordinates.append((local_x, local_z))

    def evaluate(items: tuple[FacadeLuminaire, ...]):
        return calculate_facade_grid(
            facade,
            items,
            maintenance_factor=maintenance_factor,
            hotspot_threshold_ratio=hotspot_threshold_ratio,
            hotspot_local_prominence_ratio=hotspot_local_prominence_ratio,
        )

    def score(result: FacadeLightingResult) -> float:
        terms: list[float] = []
        if target_average_lux is not None:
            terms.append(abs(result.average_vertical_lux - target_average_lux) / target_average_lux)
        if minimum_uniformity_u0 is not None:
            terms.append(max(0.0, minimum_uniformity_u0 - result.uniformity_u0))
        if max_hotspots is not None:
            terms.append(
                max(0, result.hotspot_count - max_hotspots) / max(1, result.point_count)
            )
        return sum(terms)

    def target_status(result: FacadeLightingResult) -> dict[str, bool]:
        checks: dict[str, bool] = {}
        if target_average_lux is not None:
            checks["average_lux"] = (
                abs(result.average_vertical_lux - target_average_lux)
                / target_average_lux
                <= average_tolerance_fraction
            )
        if minimum_uniformity_u0 is not None:
            checks["minimum_uniformity_u0"] = (
                result.uniformity_u0 >= minimum_uniformity_u0
            )
        if max_hotspots is not None:
            checks["maximum_hotspots"] = result.hotspot_count <= max_hotspots
        return checks

    def summary(result: FacadeLightingResult) -> dict[str, object]:
        return {
            "average_vertical_lux": result.average_vertical_lux,
            "minimum_vertical_lux": result.minimum_vertical_lux,
            "maximum_vertical_lux": result.maximum_vertical_lux,
            "uniformity_u0": result.uniformity_u0,
            "hotspot_count": result.hotspot_count,
            "point_count": result.point_count,
        }

    current = lights
    current_result = evaluate(current)
    initial_result = current_result
    current_score = score(current_result)
    initial_score = current_score
    evaluations = 1
    history: list[dict[str, object]] = [
        {"iteration": 0, "score": current_score, "metrics": summary(current_result)}
    ]

    for iteration in range(1, max_iterations + 1):
        step = aim_step_m / (2 ** (iteration - 1))
        iteration_improved = False
        for light_index, (current_u, current_z) in enumerate(
            [(item[0], item[1]) for item in aim_coordinates]
        ):
            best_candidate = current
            best_result = current_result
            best_score = current_score
            for delta_u, delta_z in (
                (step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step)
            ):
                candidate_u = min(facade.width_m, max(0.0, current_u + delta_u))
                candidate_z = min(facade.height_m, max(0.0, current_z + delta_z))
                if (candidate_u, candidate_z) == (current_u, current_z):
                    continue
                target = (
                    facade.origin_x_m + horizontal[0] * candidate_u,
                    facade.origin_y_m + horizontal[1] * candidate_u,
                    facade.origin_z_m + candidate_z,
                )
                candidate_light = replace(
                    current[light_index],
                    aim_x_m=target[0],
                    aim_y_m=target[1],
                    aim_z_m=target[2],
                )
                candidate_lights = list(current)
                candidate_lights[light_index] = candidate_light
                try:
                    candidate_result = evaluate(tuple(candidate_lights))
                except FacadeLightingError:
                    continue
                evaluations += 1
                candidate_score = score(candidate_result)
                if candidate_score + 1e-12 < best_score:
                    best_candidate = tuple(candidate_lights)
                    best_result = candidate_result
                    best_score = candidate_score
            if best_score + 1e-12 < current_score:
                current = best_candidate
                current_result = best_result
                current_score = best_score
                aim_offset = (
                    current[light_index].aim_x_m - facade.origin_x_m,
                    current[light_index].aim_y_m - facade.origin_y_m,
                    current[light_index].aim_z_m - facade.origin_z_m,
                )
                aim_coordinates[light_index] = (
                    _dot(aim_offset, horizontal),
                    current[light_index].aim_z_m - facade.origin_z_m,
                )
                iteration_improved = True
        history.append(
            {"iteration": iteration, "score": current_score, "metrics": summary(current_result)}
        )
        if not iteration_improved:
            break

    checks = target_status(current_result)
    output_luminaires = [
        {
            "id": f"F-{index:03d}",
            "luminaire_type": light.luminaire_type,
            "photometry_file": light.photometry.source_file,
            "position_m": {"x": light.x_m, "y": light.y_m, "z": light.z_m},
            "aim_point_m": {
                "x": light.aim_x_m, "y": light.aim_y_m, "z": light.aim_z_m
            },
            "roll_deg": light.roll_deg,
            "dimming": light.dimming,
            "quantity": light.quantity,
        }
        for index, light in enumerate(current, start=1)
    ]
    return {
        "schema": "dialux-ai.facade-optimization/1",
        "provenance": "external-facade-optimization",
        "native_dialux": False,
        "requires_approval": True,
        "optimization_scope": "aim_points_only",
        "targets": {
            "target_average_lux": target_average_lux,
            "average_tolerance_fraction": average_tolerance_fraction,
            "minimum_uniformity_u0": minimum_uniformity_u0,
            "max_hotspots": max_hotspots,
        },
        "initial": {"score": initial_score, "metrics": summary(initial_result)},
        "final": {
            "score": current_score,
            "metrics": summary(current_result),
            "target_checks": checks,
            "all_targets_met": bool(checks) and all(checks.values()),
        },
        "evaluations": evaluations,
        "iterations": len(history) - 1,
        "history": history,
        "optimized_luminaires": output_luminaires,
        "warnings": [
            "External optimization only; no DIALux scene or project data was changed.",
            (
                "Only luminaire aim points were adjusted; positions, count, photometry "
                "and types were fixed."
            ),
            "This is a bounded coordinate search and does not guarantee a global optimum.",
            (
                "Direct facade illuminance only; interreflection, facade reflectance, "
                "glazing, obstructions, spill, glare and standards compliance are not evaluated."
            ),
            (
                "Run a native DIALux calculation and review the exported native report "
                "before sign-off."
            ),
        ],
    }
