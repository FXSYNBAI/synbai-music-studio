"""First-run, hardware-aware model setup for Synbai Music Studio."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Tuple

import gradio as gr

from synbai.hardware.probe import collect_hardware_info
from synbai.models.catalog import Catalog, ModelEntry, load_catalog
from synbai.models.manager import ModelManager
from synbai.models.settings import default_settings_path

_DOWNLOAD_LOCK = threading.Lock()
_SHARED_MODELS = ("dit-turbo", "vae", "text-encoder")


def _recommendation(hardware: Dict[str, Any]) -> Tuple[List[str], str]:
    """Choose a pinned model set using detected VRAM and installed RAM."""
    gpu = hardware.get("gpu") or {}
    memory = hardware.get("memory") or {}
    vram = float(gpu.get("vram_total_gib") or 0.0)
    ram = float(memory.get("ram_total_gib") or 0.0)
    if vram >= 20 and ram >= 24:
        lm, profile = "lm-4b", "Maximum quality / 20+ GB VRAM"
    elif vram >= 12 and ram >= 16:
        lm, profile = "lm-1.7b", "Balanced / 12+ GB VRAM"
    elif vram >= 6 and ram >= 12:
        lm, profile = "lm-0.6b", "Fast / 6–12 GB VRAM"
    else:
        lm, profile = None, "Core models / CPU or low-memory GPU"
    model_ids = list(_SHARED_MODELS)
    if lm:
        model_ids.append(lm)
    return model_ids, profile


def _manager(catalog: Catalog) -> ModelManager:
    """Create the model manager with user-local settings and license records."""
    settings_path = default_settings_path()
    return ModelManager(catalog, settings_path, settings_path.with_name("licenses_accepted.json"))


def _entry_present(manager: ModelManager, entry: ModelEntry) -> bool:
    """Use file size checks for a quick first-run completeness display."""
    root = manager.store.model_dir(entry)
    return all(
        (root / file.path).is_file() and (root / file.path).stat().st_size == file.size
        for file in entry.files
    )


def _present_bytes(manager: ModelManager, entry: ModelEntry) -> int:
    """Count correctly sized model files already available in the configured store."""
    root = manager.store.model_dir(entry)
    return sum(
        file.size
        for file in entry.files
        if (root / file.path).is_file() and (root / file.path).stat().st_size == file.size
    )


def _staged_download_exists(manager: ModelManager, entry: ModelEntry) -> bool:
    """Detect an interrupted staged model download that can resume automatically."""
    staging = manager.store.staging_dir(entry)
    return staging.is_dir() and any(path.is_file() for path in staging.rglob("*"))


def _download_models(
    manager: ModelManager,
    catalog: Catalog,
    model_ids: List[str],
    progress: gr.Progress,
) -> str:
    """Download and verify the recommended model set with persistent resume data."""
    if not _DOWNLOAD_LOCK.acquire(blocking=False):
        return "Model setup is already running. Its download progress is shown above."
    try:
        total_bytes = sum(catalog.get(model_id).total_bytes for model_id in model_ids)
        completed_bytes = sum(_present_bytes(manager, catalog.get(model_id)) for model_id in model_ids)
        for model_id in model_ids:
            entry = catalog.get(model_id)
            bytes_to_download = entry.total_bytes - _present_bytes(manager, entry)
            manager.ledger.accept(entry, catalog.version)

            def report(_current_model: str, file_path: str, done: int, total: int) -> None:
                fraction = min(1.0, (completed_bytes + done) / max(total_bytes, 1))
                file_gib = done / (1024 ** 3)
                total_gib = total / (1024 ** 3)
                progress(fraction, desc=f"{model_id}: {file_path} ({file_gib:.2f}/{total_gib:.2f} GiB)")

            manager.download([model_id], progress=report)
            completed_bytes += bytes_to_download
            progress(min(1.0, completed_bytes / max(total_bytes, 1)), desc=f"Verified {model_id}")
        return "Recommended models are downloaded and verified. Restart the studio to initialize them."
    except Exception as error:
        return f"Download paused or failed: {error}. Select Download again to resume the verified partial files."
    finally:
        _DOWNLOAD_LOCK.release()


def _run_after_consent(
    accepted: bool,
    catalog: Catalog,
    model_ids: List[str],
    progress: gr.Progress,
) -> str:
    """Require license consent before starting the recommended download."""
    if not accepted:
        return "Review the model license links and check the consent box before downloading."
    return _download_models(_manager(catalog), catalog, model_ids, progress)


def add_first_run_model_setup(app: gr.Blocks, project_root: Path) -> gr.Blocks:
    """Append a resumable model setup panel selected from this machine's hardware."""
    catalog = load_catalog()
    try:
        hardware = collect_hardware_info(disk_path=project_root)
    except Exception:
        hardware = {"gpu": {}, "memory": {}}
    model_ids, profile = _recommendation(hardware)
    entries = [catalog.get(model_id) for model_id in model_ids]
    manager = _manager(catalog)
    all_present = all(_entry_present(manager, entry) for entry in entries)
    total_gib = sum(entry.total_bytes for entry in entries) / (1024 ** 3)
    license_lines = "\n".join(
        f"- [{entry.id}: {entry.license} ({entry.license_status})]({entry.license_url})"
        for entry in entries
    )
    status_text = (
        "Recommended model files appear to be installed. You can run setup again to verify or repair them."
        if all_present
        else "The recommended model set is incomplete. Downloading uses pinned upstream revisions and resumes after interruption."
    )
    with app:
        with gr.Accordion("First-launch model setup", open=not all_present):
            gr.Markdown(
                f"**Hardware recommendation:** {profile}  \n"
                f"**Model set:** {', '.join(model_ids)} · approximately {total_gib:.1f} GiB  \n\n"
                f"Review the upstream model terms before proceeding:\n{license_lines}"
            )
            consent = gr.Checkbox(
                label="I have reviewed and accept the model licenses listed above.",
                value=False,
            )
            download = gr.Button("Download recommended models", variant="primary")
            status = gr.Markdown(status_text)
            download.click(
                fn=lambda accepted, progress=gr.Progress(track_tqdm=False): _run_after_consent(
                    accepted, catalog, model_ids, progress
                ),
                inputs=consent,
                outputs=status,
                show_progress="full",
            )

    resume_entries = [entry for entry in entries if _staged_download_exists(manager, entry)]
    resume_approved = resume_entries and all(manager.ledger.is_accepted(entry) for entry in entries)
    if resume_approved:
        app.load(
            fn=lambda progress=gr.Progress(track_tqdm=False): _download_models(
                _manager(catalog), catalog, model_ids, progress
            ),
            inputs=None,
            outputs=status,
            show_progress="full",
        )
    return app
