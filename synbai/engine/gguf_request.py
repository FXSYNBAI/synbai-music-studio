"""Map compatible Gradio generation requests to the local GGUF API."""

import math
from typing import Any

from acestep.inference import GenerationConfig, GenerationParams


class UnsupportedGGUFRequest(ValueError):
    """Raised when a request uses controls the C++ backend cannot preserve."""


def build_gguf_request(
    params: GenerationParams,
    config: GenerationConfig,
    *,
    auto_score: bool = False,
    auto_lrc: bool = False,
    allow_gguf: bool = True,
) -> dict[str, Any]:
    """Validate compatibility and map Python generation settings to AceRequest."""
    if not allow_gguf:
        raise UnsupportedGGUFRequest("automatic batch generation uses the Python backend")
    if params.task_type != "text2music":
        raise UnsupportedGGUFRequest(f"task '{params.task_type}' is not supported by this route")
    if params.src_audio or params.reference_audio:
        raise UnsupportedGGUFRequest("source and reference audio use the Python backend")
    if config.batch_size != 1:
        raise UnsupportedGGUFRequest("GGUF routing currently supports batch size 1")
    if auto_score or auto_lrc:
        raise UnsupportedGGUFRequest("automatic scoring and lyric timestamps require Python outputs")
    if params.use_adg:
        raise UnsupportedGGUFRequest("Adaptive Dual Guidance is not supported by the GGUF API")
    if not math.isclose(params.cfg_interval_start, 0.0) or not math.isclose(params.cfg_interval_end, 1.0):
        raise UnsupportedGGUFRequest("custom CFG intervals are not supported by the GGUF API")
    if not math.isclose(params.guidance_scale, 1.0):
        raise UnsupportedGGUFRequest("the selected Turbo GGUF model requires guidance scale 1.0")
    if params.infer_method not in {"ode", "sde"}:
        raise UnsupportedGGUFRequest(f"inference method '{params.infer_method}' is not supported")

    audio_codes = str(params.audio_codes or "").strip()
    if not params.thinking and not audio_codes:
        raise UnsupportedGGUFRequest("the LM must be enabled or audio codes must be provided")
    if not params.thinking and (
        params.use_cot_metas or params.use_cot_caption or params.use_cot_language
    ):
        raise UnsupportedGGUFRequest("Python-only metadata reasoning is enabled")
    if params.thinking and not params.use_cot_metas and _has_missing_metadata(params):
        raise UnsupportedGGUFRequest("automatic metadata is disabled but required fields are missing")

    seed = _resolve_seed(params, config)
    timesteps = ",".join(str(float(value)) for value in (params.timesteps or []))
    language = params.vocal_language or "unknown"
    if params.thinking and params.use_cot_language and language == "unknown":
        language = ""

    return {
        "caption": params.caption or "",
        "lyrics": params.lyrics or "",
        "bpm": int(params.bpm) if params.bpm and params.bpm > 0 else 0,
        "duration": float(params.duration) if params.duration and params.duration > 0 else 0,
        "keyscale": params.keyscale or "",
        "timesignature": params.timesignature or "",
        "vocal_language": language,
        "seed": seed,
        "lm_seed": seed,
        "lm_temperature": params.lm_temperature,
        "lm_cfg_scale": params.lm_cfg_scale,
        "lm_top_p": params.lm_top_p,
        "lm_top_k": params.lm_top_k,
        "lm_negative_prompt": params.lm_negative_prompt or "",
        "use_cot_caption": params.use_cot_caption,
        "audio_codes": audio_codes if not params.thinking else "",
        "inference_steps": params.inference_steps,
        "guidance_scale": params.guidance_scale,
        "shift": params.shift,
        "latent_shift": params.latent_shift,
        "latent_rescale": params.latent_rescale,
        "custom_timesteps": timesteps,
        "task_type": "text2music",
        "solver": "sde" if params.infer_method == "sde" else "euler",
        "lm_mode": "generate",
        "output_format": "wav16",
        # ace-server indexes GGUF registry models by their complete filenames.
        "synth_model": "acestep-v15-turbo-Q8_0.gguf",
        "lm_model": "acestep-5Hz-lm-4B-Q8_0.gguf",
    }


def _has_missing_metadata(params: GenerationParams) -> bool:
    """Return whether an enabled LM metadata phase would need to infer values."""
    return (
        not params.bpm
        or not params.keyscale
        or not params.timesignature
        or params.duration is None
        or params.duration <= 0
        or (params.use_cot_language and params.vocal_language == "unknown")
    )


def _resolve_seed(params: GenerationParams, config: GenerationConfig) -> int:
    """Resolve the single supported request seed or reject ambiguous seeds."""
    if config.use_random_seed:
        return -1
    seeds = config.seeds
    if seeds is None:
        seed = params.seed
    elif isinstance(seeds, int):
        seed = seeds
    elif seeds and len(seeds) == 1:
        seed = seeds[0]
    else:
        raise UnsupportedGGUFRequest("GGUF routing requires exactly one explicit seed")
    if seed == -1:
        return -1
    if seed < 0 or seed > 0xFFFFFFFF:
        raise UnsupportedGGUFRequest("the GGUF backend accepts explicit seeds from 0 to 2^32-1")
    return seed
