"""Benchmark data model: cases, per-run measurements and the full report.

Real-time factor (RTF) = generation wall time / produced audio duration.
Lower is better; RTF < 1 means faster than real time.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = 1
MIN_DURATION_S = 10.0
MAX_DURATION_S = 600.0


def real_time_factor(wall_s: float, audio_s: Optional[float]) -> Optional[float]:
    """Return wall/audio rounded to 3 decimals, or None when audio duration is unknown or zero."""
    if not audio_s or audio_s <= 0:
        return None
    return round(wall_s / audio_s, 3)


@dataclass(frozen=True)
class BenchmarkCase:
    """One fixed generation request.

    Raises:
        ValueError: if duration is outside the ACE-Step range or steps are not positive.
    """

    case_id: str
    duration_s: float
    seed: int
    caption: str
    lyrics: str
    vocal_language: str = "en"
    bpm: Optional[int] = None
    keyscale: str = ""
    inference_steps: int = 8
    use_lm: bool = False

    def __post_init__(self) -> None:
        """Validate the case parameters."""
        if not MIN_DURATION_S <= self.duration_s <= MAX_DURATION_S:
            raise ValueError(f"duration_s must be in [{MIN_DURATION_S}, {MAX_DURATION_S}], got {self.duration_s}")
        if self.inference_steps <= 0:
            raise ValueError("inference_steps must be positive")


@dataclass
class BenchmarkRun:
    """Measurements for a single execution of a case."""

    case_id: str
    warmup: bool
    success: bool
    wall_s: float
    audio_duration_s: Optional[float] = None
    peak_vram_allocated_gib: Optional[float] = None
    peak_vram_reserved_gib: Optional[float] = None
    peak_process_ram_gib: Optional[float] = None
    phases_s: Dict[str, float] = field(default_factory=dict)
    error: Optional[str] = None

    @property
    def rtf(self) -> Optional[float]:
        """Real-time factor of this run (None if it failed or has no audio)."""
        return real_time_factor(self.wall_s, self.audio_duration_s) if self.success else None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize including the derived ``rtf`` field."""
        data = asdict(self)
        data["rtf"] = self.rtf
        return data


@dataclass
class BenchmarkReport:
    """Complete benchmark output: environment, engine settings and all runs."""

    created_utc: str
    hardware: Dict[str, Any]
    settings: Dict[str, Any]
    init_s: Optional[float] = None
    runs: List[BenchmarkRun] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the report to plain JSON-compatible types."""
        return {
            "schema_version": self.schema_version,
            "created_utc": self.created_utc,
            "hardware": self.hardware,
            "settings": self.settings,
            "init_s": self.init_s,
            "runs": [run.to_dict() for run in self.runs],
        }
