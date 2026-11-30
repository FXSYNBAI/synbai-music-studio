"""Synbai engine facade: wraps ACE-Step handlers with Synbai settings.

Responsibilities:
- Block auto-download via the guard before every ``initialize_service`` call.
- Apply hardware profile settings (offload, device, compile, etc.).
- Expose ``initialize``, ``generate``, ``cancel``, ``is_ready``.
- Thread-safe cancel flag for in-progress generation.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from synbai.benchmark.session import EngineSettings
from synbai.engine.guard import MissingModelsError, guarded_init, verify_required


@dataclass
class GenerateRequest:
    """Simplified generation request for the Synbai UI.

    Maps 1:1 to ``AceStepHandler.generate_music`` kwargs; the facade
    fills in defaults from the active preset and hardware profile.
    """

    caption: str = ""
    lyrics: str = ""
    duration_s: float = 60.0
    vocal_language: str = "unknown"
    bpm: Optional[int] = None
    keyscale: str = ""
    inference_steps: int = 8
    guidance_scale: float = 7.0
    seed: int = -1
    batch_size: int = 1
    use_lm: bool = True
    audio_format: str = "wav"


class SynbaiEngine:
    """Thin facade over AceStepHandler + LLMHandler.

    Args:
        project_root: Repository root (parent of ``checkpoints/``).
        settings: Engine settings from the hardware profile.
        handler_factory: Callable that returns ``(dit, llm)``; default
            imports from ``acestep``. Accepts a mock for tests.
    """

    def __init__(
        self,
        project_root: Path,
        settings: EngineSettings,
        handler_factory: Optional[Callable[..., Tuple[Any, Any]]] = None,
    ) -> None:
        self._root = project_root
        self._settings = settings
        self._factory = handler_factory or self._default_factory
        self._dit: Any = None
        self._llm: Any = None
        self._cancel = threading.Event()
        self._lock = threading.Lock()

    @property
    def is_ready(self) -> bool:
        """True when the DiT model is loaded and generation is possible."""
        return self._dit is not None and getattr(self._dit, "model", None) is not None

    def initialize(self, progress: Optional[Callable] = None) -> str:
        """Load models using the guarded init (no auto-download).

        Returns a status message. Raises ``MissingModelsError`` if required
        checkpoints are absent.
        """
        checkpoints = self._root / "checkpoints"
        missing = verify_required(
            checkpoints, self._settings.dit_model, self._settings.lm_model,
        )
        if missing:
            raise MissingModelsError(missing)

        self._dit, self._llm = self._factory(self._root, self._settings)
        return "Engine ready."

    def generate(
        self, request: GenerateRequest, progress: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Run one generation through ACE-Step and return the result dict.

        Raises RuntimeError if the engine is not initialized.
        """
        if not self.is_ready:
            raise RuntimeError("Engine not initialized. Call initialize() first.")

        self._cancel.clear()

        lm_active = (
            request.use_lm
            and self._settings.lm_model is not None
            and self._llm is not None
            and getattr(self._llm, "llm_initialized", False)
        )

        result = self._dit.generate_music(
            captions=request.caption,
            lyrics=request.lyrics,
            bpm=request.bpm,
            key_scale=request.keyscale,
            vocal_language=request.vocal_language,
            inference_steps=request.inference_steps,
            guidance_scale=request.guidance_scale,
            use_random_seed=(request.seed < 0),
            seed=request.seed if request.seed >= 0 else -1,
            audio_duration=request.duration_s,
            batch_size=request.batch_size,
            task_type="text2music",
            progress=progress,
        )
        return result

    def cancel(self) -> None:
        """Signal cancellation for the current generation (best-effort)."""
        self._cancel.set()

    @staticmethod
    def _default_factory(root: Path, settings: EngineSettings) -> Tuple[Any, Any]:
        """Create real ACE-Step handlers with guarded init."""
        from acestep.handler import AceStepHandler
        from acestep.llm_inference import LLMHandler

        dit, llm = AceStepHandler(), LLMHandler()
        checkpoints = root / "checkpoints"

        with guarded_init():
            status, ok = dit.initialize_service(
                project_root=str(root),
                config_path=settings.dit_model,
                device=settings.device,
                use_flash_attention=settings.use_flash_attention,
                compile_model=settings.compile_model,
                offload_to_cpu=settings.offload_to_cpu,
                offload_dit_to_cpu=settings.offload_dit_to_cpu,
                quantization=settings.quantization,
            )
        if not ok:
            raise RuntimeError(f"DiT initialization failed: {status}")

        if settings.lm_model:
            status, ok = llm.initialize(
                checkpoint_dir=str(checkpoints),
                lm_model_path=settings.lm_model,
                backend=settings.lm_backend,
                device=settings.device,
                offload_to_cpu=settings.offload_to_cpu,
                dtype=None,
            )
            if not ok:
                raise RuntimeError(f"LM initialization failed: {status}")

        return dit, llm
