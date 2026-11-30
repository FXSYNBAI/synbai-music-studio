"""Synbai Gradio UI — Generate tab components and event handler.

Separates the generation tab layout and logic from the top-level app shell.
Progress reporting uses gr.Progress injected by Gradio into the click handler.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

import gradio as gr

from synbai.engine.facade import GenerateRequest, SynbaiEngine
from synbai.engine.guard import MissingModelsError
from synbai.engine.lyrics import format_for_engine, validate_caption, validate_lyrics
from synbai.engine.presets import DEFAULT_PRESET, PRESETS, get_preset
import synbai.feature_flags as flags

_PRESET_CHOICES = [(p.name, k) for k, p in PRESETS.items()]
_LANGUAGE_CHOICES = [
    ("Auto-detect", "unknown"), ("English", "en"), ("Chinese", "zh"), ("Japanese", "ja"),
    ("Korean", "ko"), ("French", "fr"), ("Spanish", "es"), ("German", "de"),
    ("Romanian", "ro"), ("Russian", "ru"),
]


def on_generate(
    caption: str,
    lyrics_text: str,
    instrumental: bool,
    language: str,
    bpm_text: str,
    keyscale: str,
    preset_key: str,
    seed: int,
    engine_state: Optional[Dict],
    build_engine_fn: Any,
    progress: Optional[Callable] = None,
) -> tuple:
    """Gradio event: validate inputs and run generation.

    Args:
        progress: Gradio gr.Progress() object injected at call time, or None.

    Returns:
        (audio_path | None, status_message, updated_engine_state)
    """
    def _prog(frac: float, desc: str = "") -> None:
        if progress is not None:
            try:
                progress(frac, desc=desc)
            except Exception:
                pass
    cap_err = validate_caption(caption)
    if cap_err:
        return None, cap_err, engine_state

    formatted_lyrics = format_for_engine(lyrics_text, instrumental=instrumental)
    if not instrumental:
        lyr_report = validate_lyrics(lyrics_text)
        if not lyr_report.valid:
            return None, "\n".join(lyr_report.errors), engine_state
        warnings = "; ".join(lyr_report.warnings) if lyr_report.warnings else ""
    else:
        warnings = ""

    bpm: Optional[int] = None
    if bpm_text.strip():
        try:
            bpm = int(bpm_text)
        except ValueError:
            return None, "BPM must be a whole number.", engine_state

    preset = get_preset(preset_key)
    request = GenerateRequest(
        caption=caption,
        lyrics=formatted_lyrics,
        duration_s=preset.duration_s,
        vocal_language=language,
        bpm=bpm,
        keyscale=keyscale,
        inference_steps=preset.inference_steps,
        guidance_scale=preset.guidance_scale,
        seed=seed,
        batch_size=1,
        use_lm=preset.use_lm,
        audio_format="wav",
    )

    engine: Optional[SynbaiEngine] = (engine_state or {}).get("engine")
    if engine is None:
        _prog(0.05, "Initializing engine…")
        engine = build_engine_fn(preset.use_lm)
        try:
            engine.initialize()
        except MissingModelsError as e:
            return None, f"Models missing: {e}", {"engine": None}
        except RuntimeError as e:
            return None, f"Engine error: {e}", {"engine": None}

    _prog(0.15, "Generating audio…")
    try:
        result = engine.generate(request, progress=progress)
    except Exception as e:
        return None, f"Generation failed: {e}", {"engine": engine}

    if not result.get("success"):
        return None, result.get("error", "Unknown error"), {"engine": engine}

    audios = result.get("audios", [])
    if not audios:
        return None, "No audio produced.", {"engine": engine}

    audio_path = audios[0].get("path")
    status = "Done." + (f" Note: {warnings}" if warnings else "")
    _prog(1.0, "Done.")
    return audio_path, status, {"engine": engine}


def create_generate_tab(engine_state: gr.State, build_engine_fn: Any) -> None:
    """Render the Generate tab contents inside the caller's gr.Tab context."""
    with gr.Row():
        with gr.Column(scale=2):
            caption_input = gr.Textbox(
                label="Style / description",
                placeholder="e.g. uplifting acoustic pop, female vocals, 120 BPM",
                max_lines=3, lines=2,
            )
            with gr.Row():
                language_input = gr.Dropdown(
                    label="Vocal language", choices=_LANGUAGE_CHOICES, value="unknown",
                )
                bpm_input = gr.Textbox(
                    label="BPM (blank = auto)", placeholder="120", max_lines=1,
                )
                keyscale_input = gr.Textbox(
                    label="Key (blank = auto)", placeholder="C major", max_lines=1,
                )
            instrumental_input = gr.Checkbox(label="Instrumental (no lyrics)", value=False)
            lyrics_input = gr.Textbox(
                label="Lyrics",
                placeholder="[Verse]\nYour lyrics here...\n[Chorus]\n...",
                lines=8, max_lines=24,
            )
        with gr.Column(scale=1):
            preset_input = gr.Radio(
                label="Quality preset", choices=_PRESET_CHOICES, value=DEFAULT_PRESET,
            )
            seed_input = gr.Number(label="Seed (-1 = random)", value=-1, precision=0)
            if flags.SHOW_ADVANCED:
                with gr.Accordion("Advanced", open=False):
                    gr.Markdown("Advanced engine settings (expert only).")
            generate_btn = gr.Button("Generate", variant="primary")

    with gr.Row():
        audio_output = gr.Audio(label="Generated audio", type="filepath")
    status_output = gr.Textbox(label="Status", interactive=False, max_lines=3, lines=1)

    def _generate_handler(
        caption, lyrics_text, instrumental, language, bpm_text, keyscale,
        preset_key, seed, engine_state, progress=gr.Progress(),
    ):
        """Closure injected with build_engine_fn; Gradio detects gr.Progress default."""
        return on_generate(
            caption, lyrics_text, instrumental, language, bpm_text, keyscale,
            preset_key, seed, engine_state, build_engine_fn, progress=progress,
        )

    generate_btn.click(
        fn=_generate_handler,
        inputs=[
            caption_input, lyrics_input, instrumental_input,
            language_input, bpm_input, keyscale_input,
            preset_input, seed_input, engine_state,
        ],
        outputs=[audio_output, status_output, engine_state],
    )
    instrumental_input.change(
        fn=lambda v: gr.update(interactive=not v),
        inputs=[instrumental_input],
        outputs=[lyrics_input],
    )
