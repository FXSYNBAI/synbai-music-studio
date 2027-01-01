"""Build the full Synbai UI by composing the proven ACE-Step interface."""

from __future__ import annotations

import base64
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, Optional

import gradio as gr

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(__import__("os").environ.get("SYNBAI_DATA_ROOT", str(Path.home() / "AppData" / "Local" / "SynbaiMusic")))
LOGO_PATH = PROJECT_ROOT / "synbai" / "assets" / "synbai-logo-512x512.png"


def apply_logo(app: gr.Blocks) -> gr.Blocks:
    """Display the exact supplied PNG above the existing main UI header."""
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    logo_css = f"""
    .main-header::before {{
        background: url('data:image/png;base64,{encoded}') center/contain no-repeat;
        content: '';
        display: block;
        height: 112px;
        margin: 0 auto 0.5rem;
        width: 112px;
    }}
    """
    app.css = f"{getattr(app, 'css', '') or ''}\n{logo_css}"
    return app


@contextmanager
def synbai_branding(language: str = "en") -> Iterator[None]:
    """Temporarily brand ACE-Step translations while its UI is constructed."""
    from acestep.ui.gradio.i18n import get_i18n

    i18n = get_i18n(language)
    translations = i18n.translations.setdefault(language, {})
    app_text = translations.setdefault("app", {})
    previous: Dict[str, Optional[str]] = {
        key: app_text.get(key) for key in ("title", "subtitle")
    }
    app_text.update(
        {
            "title": "Synbai Music Studio",
            "subtitle": "Full local AI music creation, editing, stems, and training",
        }
    )
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                app_text.pop(key, None)
            else:
                app_text[key] = value


def default_init_params(language: str = "en") -> dict:
    """Return non-initializing UI defaults with hardware-aware constraints."""
    from acestep.gpu_config import get_gpu_config
    from synbai.hardware.probe import collect_hardware_info
    from synbai.hardware.rtx5050_profile import matches as is_rtx5050_profile

    output_dir = DATA_ROOT / "gradio_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    gpu_config = get_gpu_config()
    try:
        if is_rtx5050_profile(collect_hardware_info()):
            # Keep DiT inference on CUDA and move the other model stages to RAM.
            # Keep the lightweight tier-3 LM recommended by ACE-Step; first-run
            # setup downloads it if it is not already present.
            gpu_config.offload_to_cpu_default = True
            gpu_config.offload_dit_to_cpu_default = False
            gpu_config.quantization_default = False
            gpu_config.compile_model_default = False
            gpu_config.recommended_backend = "pt"
            gpu_config.init_lm_default = True
    except Exception:
        # Preserve ACE-Step's regular hardware defaults when CUDA probing fails.
        pass
    return {
        "gpu_config": gpu_config,
        "language": language,
        "output_dir": str(output_dir).replace("\\", "/"),
        "default_batch_size": 1,
        "service_mode": False,
        "gguf_api_url": None,
    }


def create_full_app(
    language: str = "en",
    init_params: Optional[dict] = None,
) -> gr.Blocks:
    """Create the branded full-capability UI using original handlers/events."""
    from acestep.dataset_handler import DatasetHandler
    from acestep.handler import AceStepHandler
    from acestep.llm_inference import LLMHandler
    from acestep.ui.gradio import create_gradio_interface
    from synbai.ui.about import add_about_section

    params = init_params or default_init_params(language)
    with synbai_branding(language):
        app = create_gradio_interface(
            AceStepHandler(),
            LLMHandler(),
            DatasetHandler(),
            init_params=params,
            language=language,
        )
    return add_about_section(apply_logo(app))
