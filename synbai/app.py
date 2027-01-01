"""Synbai Music Studio - full Gradio application and CLI entry point.

The product UI composes the complete ACE-Step interface so advanced generation,
editing, results, dataset, LoRA, and training workflows remain available.

Usage:
    python -m synbai.app [--port 7860] [--share] [--host 127.0.0.1]
"""

from __future__ import annotations

import os
from pathlib import Path

import gradio as gr

from synbai.benchmark.session import EngineSettings
from synbai.engine.facade import SynbaiEngine
from synbai.hardware.rtx5050_profile import engine_settings as rtx5050_settings, matches as rtx5050_matches
from synbai.models.catalog import load_catalog
from synbai.models.manager import ModelManager
from synbai.models.settings import default_settings_path
from synbai.ui.model_setup import add_first_run_model_setup
from synbai.ui.full_app import create_full_app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = Path(os.environ.get("SYNBAI_DATA_ROOT", str(Path.home() / "AppData" / "Local" / "SynbaiMusic")))
LOGO_PATH = PROJECT_ROOT / "synbai" / "assets" / "synbai-logo-512x512.png"
_CSS = ".synbai-header { text-align: center; padding: 1rem 0 0.5rem; }"


def _build_engine(use_lm: bool) -> SynbaiEngine:
    """Build the engine using the RTX 5050 profile if matched, else defaults."""
    hw: dict = {}
    try:
        from synbai.hardware.probe import collect_hardware_info
        hw = collect_hardware_info()
    except Exception:
        pass

    if rtx5050_matches(hw):
        settings = rtx5050_settings(use_lm)
    else:
        settings = EngineSettings(
            dit_model="acestep-v15-turbo",
            lm_model="acestep-5Hz-lm-0.6B" if use_lm else None,
            offload_to_cpu=True,
        )
    return SynbaiEngine(DATA_ROOT, settings)


def _model_status_text() -> str:
    """Return a one-line model status string for the Models tab."""
    try:
        cat = load_catalog()
        mgr = ModelManager(cat, default_settings_path())
        report = mgr.verify(["dit-turbo", "vae", "text-encoder", "lm-0.6b"])
        ok_count = sum(1 for r in report.values() if r.ok)
        return f"{ok_count}/{len(report)} components OK"
    except Exception as e:
        return f"Model check failed: {e}"


def create_app() -> gr.Blocks:
    """Build the branded full-capability interface."""
    # Keep the application on the PyTorch path so the hardware profile below
    # can use CUDA with CPU offload. The GGUF HTTP route currently ships with
    # a CPU-only ace-server build on Windows.
    os.environ.pop("ACESTEP_GGUF_API_URL", None)
    app = create_full_app(language="en")
    return add_first_run_model_setup(app, DATA_ROOT)


def main() -> None:
    """Launch the Synbai Gradio UI."""
    import argparse
    parser = argparse.ArgumentParser(description="Synbai Music Studio")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--share", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    output_dir = DATA_ROOT / "gradio_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    app = create_app()
    app.queue(max_size=20, status_update_rate="auto", default_concurrency_limit=1)
    app.launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        inbrowser=False,
        show_error=True,
        favicon_path=str(LOGO_PATH),
        allowed_paths=[str(output_dir)],
    )


if __name__ == "__main__":
    main()
