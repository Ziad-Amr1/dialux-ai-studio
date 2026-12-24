"""External point-by-point illuminance calculation from IES LM-63 photometry.

This is a deliberately limited calculation engine: direct illuminance on a horizontal
plane only, TILT=NONE IES files only. It does not model interreflection, obstructions,
daylight, glare, or claim DIALux/standard certification.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from collections.abc import Iterable
from pathlib import Path


class CalculationError(ValueError):
    """Invalid photometry or calculation input."""


@dataclass(frozen=True)
class IesPhotometry:
    source_file: str
    lamps: int
    lumens_per_lamp: float
    candela_multiplier: float
    photometric_type: int
    units_type: int
    width_m: float
    length_m: float
    height_m: float
    input_watts: float
    vertical_angles_deg: tuple[float, ...]
    horizontal_angles_deg: tuple[float, ...]
    candela: tuple[tuple[float, ...], ...]
    provenance: str = "local-user-photometry"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["vertical_angles_deg"] = list(self.vertical_angles_deg)
        data["horizontal_angles_deg"] = list(self.horizontal_angles_deg)
        data["candela"] = [list(row) for row in self.candela]
        return data


@dataclass(frozen=True)
class LuminaireInstance:
    photometry: IesPhotometry
    x_m: float
    y_m: float
    mounting_height_m: float
    rotation_deg: float = 0.0
    tilt_deg: float = 0.0
    dimming: float = 1.0
    quantity: int = 1
    power_override_w: float | None = None

    def __post_init__(self) -> None:
        if self.mounting_height_m <= 0:
            raise CalculationError("mounting_height_m must be > 0")
        if not 0 < self.dimming <= 1:
            raise CalculationError("dimming must be in (0, 1]")
        if self.quantity < 1:
            raise CalculationError("quantity must be >= 1")


@dataclass(frozen=True)
class CalculationResult:
    engine: str
    provenance: str
    average_lux: float
    minimum_lux: float
    maximum_lux: float
    uniformity_u0: float
    connected_load_w: float
    lpd_w_m2: float
    point_count: int
    grid_spacing_m: float
    plane_height_m: float
    maintenance_factor: float
    warnings: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def parse_ies_photometry(text: str, source_file: str = "") -> IesPhotometry:
    """Parse an IES LM-63 TILT=NONE candela table with strict length validation."""
    lines = text.splitlines()
    tilt_index = next(
        (i for i, line in enumerate(lines) if line.strip().upper().startswith("TILT=")),
        None,
    )
    if tilt_index is None:
        raise CalculationError("IES file has no TILT declaration")
    if lines[tilt_index].strip().upper() != "TILT=NONE":
        raise CalculationError("only TILT=NONE is supported by the external calculator")

    numeric_text = " ".join(lines[tilt_index + 1 :])
    tokens = re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?", numeric_text)
    if len(tokens) < 13:
        raise CalculationError("IES numeric payload is truncated")
    values = [float(token) for token in tokens]
    try:
        lamps = int(values[0])
        lumens = values[1]
        multiplier = values[2]
        n_vertical = int(values[3])
        n_horizontal = int(values[4])
        photometric_type = int(values[5])
        units_type = int(values[6])
        width, length, height = values[7:10]
        ballast_factor = values[10]
        _future_use = values[11]
        watts = values[12]
    except (ValueError, IndexError) as exc:
        raise CalculationError("invalid IES header") from exc

    if lamps < 1 or n_vertical < 2 or n_horizontal < 1:
        raise CalculationError("invalid lamp or angle counts")
    if multiplier <= 0 or ballast_factor <= 0:
        raise CalculationError("candela multiplier and ballast factor must be > 0")
    expected = 13 + n_vertical + n_horizontal + n_vertical * n_horizontal
    if len(values) < expected:
        raise CalculationError(
            f"IES candela table truncated: expected {expected} numeric values, got {len(values)}"
        )

    cursor = 13
    vertical = tuple(values[cursor : cursor + n_vertical])
    cursor += n_vertical
    horizontal = tuple(values[cursor : cursor + n_horizontal])
    cursor += n_horizontal
    raw = values[cursor : cursor + n_vertical * n_horizontal]
    rows = tuple(
        tuple(\n            raw[row * n_vertical + col] * multiplier * ballast_factor\n            for col in range(n_vertical)\n        )
        for row in range(n_horizontal)
    )
    if any(b <= a for a, b in zip(vertical, vertical[1:], strict=False)):
        raise CalculationError("vertical angles must be strictly increasing")
    if any(b <= a for a, b in zip(horizontal, horizontal[1:], strict=False)):
        raise CalculationError("horizontal angles must be strictly increasing")
    if any(value < 0 or not math.isfinite(value) for row in rows for value in row):
        raise CalculationError("candela values must be finite and non-negative")

    return IesPhotometry(
        source_file=source_file,
        lamps=lamps,
        lumens_per_lamp=lumens,
        candela_multiplier=multiplier * ballast_factor,
        photometric_type=photometric_type,
        units_type=units_type,
        width_m=width,
        length_m=length,
        height_m=height,
        input_watts=watts,
        vertical_angles_deg=vertical,
        horizontal_angles_deg=horizontal,
        candela=rows,
    )


def load_ies_photometry(path: str | Path) -> IesPhotometry:
    file_path = Path(path).expanduser().resolve()
    if file_path.suffix.lower() != ".ies" or not file_path.is_file():
        raise CalculationError(f"not an existing .ies file: {file_path}")
    return parse_ies_photometry(file_path.read_text(encoding="utf-8-sig"), str(file_path))


def _bracket(values: tuple[float, ...], target: float) -> tuple[int, int, float]:
    if target <= values[0]:
        return 0, 0, 0.0
    if target >= values[-1]:
        last = len(values) - 1
        return last, last, 0.0
    for index in range(len(values) - 1):
        if values[index] <= target <= values[index + 1]:
            span = values[index + 1] - values[index]
            return index, index + 1, (target - values[index]) / span
    raise CalculationError("angle interpolation failed")


def candela_at(photometry: IesPhotometry, gamma_deg: float, c_deg: float) -> float:
    """Bilinearly interpolate the nearest represented C/gamma sector.

    Horizontal symmetry expansion is intentionally conservative: values outside the
    supplied C-angle domain are clamped, not guessed through unverified symmetry rules.
    """
    v0, v1, vf = _bracket(photometry.vertical_angles_deg, gamma_deg)
    h0, h1, hf = _bracket(photometry.horizontal_angles_deg, c_deg)
    rows = photometry.candela
    low = rows[h0][v0] * (1 - vf) + rows[h0][v1] * vf
    high = rows[h1][v0] * (1 - vf) + rows[h1][v1] * vf
    return low * (1 - hf) + high * hf


def _direct_horizontal_lux(instance: LuminaireInstance, x: float, y: float) -> float:
    dx = x - instance.x_m
    dy = y - instance.y_m
    dz = -instance.mounting_height_m
    distance = math.sqrt(dx * dx + dy * dy + dz * dz)
    if distance <= 0:
        return 0.0

    # Convert world azimuth into the luminaire's local C-plane.
    azimuth = (math.degrees(math.atan2(dy, dx)) - instance.rotation_deg) % 360.0
    gamma = math.degrees(math.acos(min(1.0, max(-1.0, -dz / distance))))
    gamma = min(gamma + instance.tilt_deg, 180.0)
    c_angle = min(azimuth, 360.0 - azimuth)

    intensity = candela_at(instance.photometry, gamma, c_angle) * instance.dimming
    cosine_incidence = instance.mounting_height_m / distance
    return intensity * cosine_incidence / (distance * distance) * instance.quantity


def calculate_horizontal_grid(
    luminaires: Iterable[LuminaireInstance],
    *,
    width_m: float,
    length_m: float,
    grid_spacing_m: float = 1.0,
    plane_height_m: float = 0.0,
    maintenance_factor: float = 1.0,
) -> CalculationResult:
    """Calculate direct horizontal illuminance over a rectangular grid."""
    lights = tuple(luminaires)
    if not lights:
        raise CalculationError("at least one luminaire is required")
    if width_m <= 0 or length_m <= 0 or grid_spacing_m <= 0:
        raise CalculationError("area dimensions and grid spacing must be > 0")
    if plane_height_m < 0 or maintenance_factor <= 0 or maintenance_factor > 1:
        raise CalculationError("invalid plane height or maintenance factor")
    if any(light.mounting_height_m <= plane_height_m for light in lights):
        raise CalculationError("all luminaires must be above the calculation plane")

    xs = _grid_axis(width_m, grid_spacing_m)
    ys = _grid_axis(length_m, grid_spacing_m)
    values: list[float] = []
    for y in ys:
        for x in xs:
            illuminance = sum(_direct_horizontal_lux(light, x, y) for light in lights)
            values.append(illuminance * maintenance_factor)

    average = sum(values) / len(values)
    minimum = min(values)
    maximum = max(values)
    area = width_m * length_m
    load = sum(
        (\n            light.power_override_w\n            if light.power_override_w is not None\n            else light.photometry.input_watts\n        )
        * light.quantity
        * light.dimming
        for light in lights
    )
    warnings = [
        (\n            "External direct-light calculation only; interreflection, obstructions "
            "and daylight are omitted."\n        ),
        "Not a native DIALux calculation and not a standards-compliance certificate.",
        "IES horizontal symmetry expansion is not inferred; supplied C-angle domain is clamped.",
    ]
    return CalculationResult(
        engine="external-ies-point-by-point-v1",
        provenance="external-photometric-calculation",
        average_lux=average,
        minimum_lux=minimum,
        maximum_lux=maximum,
        uniformity_u0=minimum / average if average > 0 else 0.0,
        connected_load_w=load,
        lpd_w_m2=load / area,
        point_count=len(values),
        grid_spacing_m=grid_spacing_m,
        plane_height_m=plane_height_m,
        maintenance_factor=maintenance_factor,
        warnings=tuple(warnings),
    )


def _grid_axis(extent: float, spacing: float) -> list[float]:
    count = max(1, math.ceil(extent / spacing))
    return [min(extent, (index + 0.5) * spacing) for index in range(count)]
