"""Local DreamShaper cover-art generation service."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

@dataclass(frozen=True)
class CoverRequest:
    """Validated cover generation parameters."""
    prompt: str
    negative_prompt: str = "low quality, blurry, deformed, watermark, text"
    seed: int = 42
    width: int = 768
    height: int = 768
    steps: int = 30
    guidance: float = 7.0

def validate_request(request: CoverRequest) -> None:
    """Reject unsafe or unsupported generation parameters."""
    if not request.prompt.strip():
        raise ValueError("Cover prompt cannot be empty")
    if request.width not in {512, 640, 768, 1024} or request.height not in {512, 640, 768, 1024}:
        raise ValueError("Unsupported cover resolution")
    if not 1 <= request.steps <= 80 or not 1 <= request.guidance <= 20:
        raise ValueError("Invalid generation settings")

def generate_cover(
    model_path: str | Path,
    request: CoverRequest,
    output_path: str | Path,
    device: str = "cuda",
    progress: Callable[[int, str], None] | None = None,
) -> Path:
    """Generate and save a DreamShaper cover using Diffusers."""
    validate_request(request)
    model = Path(model_path).expanduser()
    if not model.is_file():
        raise FileNotFoundError(f"DreamShaper model not found: {model}")
    import torch
    from diffusers import StableDiffusionPipeline
    dtype = torch.float16 if device == "cuda" else torch.float32
    if progress: progress(5, "Loading DreamShaper")
    pipe = StableDiffusionPipeline.from_single_file(str(model), torch_dtype=dtype, safety_checker=None).to(device)
    generator = torch.Generator(device=device).manual_seed(request.seed)
    if progress: progress(20, "Generating cover")
    image = pipe(prompt=request.prompt, negative_prompt=request.negative_prompt,
                 width=request.width, height=request.height, num_inference_steps=request.steps,
                 guidance_scale=request.guidance, generator=generator).images[0]
    target = Path(output_path).expanduser(); target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="PNG", pnginfo=_metadata(request))
    if progress: progress(100, "Cover saved")
    return target

def _metadata(request: CoverRequest) -> Any:
    """Create PNG metadata without importing PIL at module load time."""
    from PIL import PngImagePlugin
    info = PngImagePlugin.PngInfo()
    info.add_text("synbai_prompt", request.prompt)
    info.add_text("synbai_seed", str(request.seed))
    info.add_text("synbai_model", "DreamShaper8_pruned.safetensors")
    return info
