"""Low-level binaural carrier layer for generated stereo audio."""

from __future__ import annotations

import math

import torch


DEFAULT_CARRIERS_HZ = (432.0, 528.0, 963.0)
DEFAULT_BEAT_HZ = 6.0
DEFAULT_LEVEL_DBFS = -42.0
SUPPORTED_CARRIERS_HZ = frozenset(DEFAULT_CARRIERS_HZ)


def parse_binaural_carriers(values: object) -> tuple[float, ...]:
    """Normalize selected carrier values from UI or API input."""
    if values is None:
        return ()
    if isinstance(values, (str, int, float)):
        values = str(values).replace("Hz", "").replace("hz", "").split(",")
    if not isinstance(values, (list, tuple, set)):
        raise ValueError("Binaural carriers must be a list of supported frequencies")

    selected: list[float] = []
    for value in values:
        try:
            frequency = float(str(value).replace("Hz", "").replace("hz", "").strip())
        except ValueError as error:
            raise ValueError(f"Invalid binaural carrier: {value!r}") from error
        if frequency not in SUPPORTED_CARRIERS_HZ:
            raise ValueError(f"Unsupported binaural carrier: {frequency:g} Hz")
        if frequency not in selected:
            selected.append(frequency)
    return tuple(selected)


def add_binaural_layer(
    audio: torch.Tensor,
    sample_rate: int,
    *,
    carriers_hz: tuple[float, ...] = DEFAULT_CARRIERS_HZ,
    beat_hz: float = DEFAULT_BEAT_HZ,
    level_dbfs: float = DEFAULT_LEVEL_DBFS,
) -> torch.Tensor:
    """Mix a quiet stereo binaural layer into channels-first audio.

    Each listed value is the center frequency of one tone pair. The left and
    right channels receive tones offset by half of ``beat_hz`` around that
    center. The layer is optional at the caller and uses a low fixed level.
    """
    if not isinstance(audio, torch.Tensor) or audio.ndim != 2:
        raise ValueError("Binaural processing expects a [channels, samples] tensor")
    if audio.shape[0] < 2:
        raise ValueError("Binaural processing requires stereo audio")
    carriers_hz = parse_binaural_carriers(carriers_hz)
    if sample_rate <= 0 or not carriers_hz or beat_hz <= 0:
        raise ValueError("Invalid binaural frequency settings")
    if any((carrier - beat_hz / 2) <= 0 for carrier in carriers_hz):
        raise ValueError("Binaural carrier frequencies must exceed half the beat rate")

    source = audio.to(dtype=torch.float32)
    sample_count = source.shape[1]
    device = source.device
    times = torch.arange(sample_count, dtype=source.dtype, device=device) / float(sample_rate)
    amplitude = math.pow(10.0, level_dbfs / 20.0) / math.sqrt(len(carriers_hz))
    left = torch.zeros(sample_count, dtype=source.dtype, device=device)
    right = torch.zeros_like(left)

    for carrier in carriers_hz:
        left_frequency = carrier - beat_hz / 2.0
        right_frequency = carrier + beat_hz / 2.0
        left = left + torch.sin(2.0 * math.pi * left_frequency * times)
        right = right + torch.sin(2.0 * math.pi * right_frequency * times)

    layer = torch.stack((left * amplitude, right * amplitude))
    output = source.clone()
    output[:2] = output[:2] + layer
    peak = output.abs().amax()
    if peak > 1.0:
        output = output / peak
    return output
