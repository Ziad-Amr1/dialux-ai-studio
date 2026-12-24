"""Non-destructive luminaire variant settings.

These settings never rewrite manufacturer IES/LDT files. CCT/RGB values are user-selected
variant metadata; they do not synthesize a new spectral or photometric distribution.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


class ConfigurationError(ValueError):
    """Invalid luminaire variant settings."""


@dataclass(frozen=True)
class LuminaireConfiguration:
    photometry_id: str
    quantity: int = 1
    dimming_fraction: float = 1.0
    mounting_height_m: float = 3.0
    tilt_deg: float = 0.0
    rotation_deg: float = 0.0
    cct_k: int | None = None
    cri: int | None = None
    light_color_mode: str = "white"
    rgb_hex: str | None = None
    luminous_flux_override_lm: float | None = None
    power_override_w: float | None = None

    def __post_init__(self) -> None:
        if not self.photometry_id.strip():
            raise ConfigurationError("photometry_id is required")
        if self.quantity < 1:
            raise ConfigurationError("quantity must be >= 1")
        if not 0 < self.dimming_fraction <= 1:
            raise ConfigurationError("dimming_fraction must be in (0, 1]")
        if self.mounting_height_m <= 0:
            raise ConfigurationError("mounting_height_m must be > 0")
        if self.cct_k is not None and not 1000 <= self.cct_k <= 20000:
            raise ConfigurationError("cct_k must be between 1000 and 20000 K")
        if self.cri is not None and not 0 <= self.cri <= 100:
            raise ConfigurationError("cri must be between 0 and 100")
        if self.light_color_mode not in {"white", "rgb"}:
            raise ConfigurationError("light_color_mode must be 'white' or 'rgb'")
        if self.light_color_mode == "rgb":
            if self.rgb_hex is None or len(self.rgb_hex) != 7 or not self.rgb_hex.startswith("#"):
                raise ConfigurationError("RGB mode requires rgb_hex in #RRGGBB format")
            try:
                int(self.rgb_hex[1:], 16)
            except ValueError as exc:
                raise ConfigurationError("rgb_hex must be a valid #RRGGBB color") from exc
        elif self.rgb_hex is not None:
            raise ConfigurationError("rgb_hex is only valid when light_color_mode='rgb'")
        if self.luminous_flux_override_lm is not None and self.luminous_flux_override_lm <= 0:
            raise ConfigurationError("luminous_flux_override_lm must be > 0")
        if self.power_override_w is not None and self.power_override_w <= 0:
            raise ConfigurationError("power_override_w must be > 0")

    def to_dict(self) -> dict:
        data = asdict(self)
        data["photometry_mutated"] = False
        data["cct_is_spectral_simulation"] = False
        data["rgb_is_photometrically_simulated"] = False
        return data
