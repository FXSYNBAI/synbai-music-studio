"""Generation presets for Synbai Music Studio.

Each preset is a named set of generation parameters suitable for the turbo
model. Presets simplify the UI for new users while keeping the full
parameter space accessible behind the Advanced flag.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, Optional


@dataclass(frozen=True)
class Preset:
    """Immutable generation preset."""

    name: str
    description: str
    inference_steps: int = 8
    guidance_scale: float = 7.0
    duration_s: float = 60.0
    batch_size: int = 1
    use_lm: bool = True
    seed: int = -1

    def to_dict(self) -> Dict[str, object]:
        """Serialize for JSON settings."""
        return asdict(self)


PRESETS: Dict[str, Preset] = {
    "quick": Preset(
        name="Quick",
        description="Fast preview: 30 s, no LM, 1 sample.",
        inference_steps=8,
        duration_s=30.0,
        use_lm=False,
        batch_size=1,
    ),
    "standard": Preset(
        name="Standard",
        description="Balanced quality: 60 s, LM-enhanced lyrics.",
        inference_steps=8,
        duration_s=60.0,
        use_lm=True,
        batch_size=1,
    ),
    "extended": Preset(
        name="Extended",
        description="Full song: 120 s, LM-enhanced.",
        inference_steps=8,
        duration_s=120.0,
        use_lm=True,
        batch_size=1,
    ),
}

DEFAULT_PRESET = "standard"


def get_preset(name: str) -> Preset:
    """Return a preset by name, raising KeyError if unknown."""
    return PRESETS[name]


def apply_preset(preset: Preset, vram_gib: Optional[float] = None) -> Preset:
    """Return a preset adjusted for available VRAM.

    On 8 GB GPUs, the LM flag is preserved (0.6B fits), but batch is capped at 1.
    """
    if vram_gib is not None and vram_gib < 10.0:
        if preset.batch_size > 1:
            return Preset(
                name=preset.name,
                description=preset.description,
                inference_steps=preset.inference_steps,
                guidance_scale=preset.guidance_scale,
                duration_s=preset.duration_s,
                batch_size=1,
                use_lm=preset.use_lm,
                seed=preset.seed,
            )
    return preset
