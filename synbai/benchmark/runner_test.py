"""Unit tests for the benchmark runner and session (fake engine, no GPU, no downloads)."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from synbai.benchmark.corpus import standard_cases
from synbai.benchmark.runner import build_request, numeric_phases, run_case
from synbai.benchmark.session import EngineSettings, MissingModelsError, init_handlers, run_benchmark

_GIB = 1024 ** 3


class FakeCuda:
    """Records peak-reset calls and reports fixed peaks."""

    def __init__(self):
        self.resets = 0

    def reset_peak_memory_stats(self):
        self.resets += 1

    def max_memory_allocated(self):
        return int(5.5 * _GIB)

    def max_memory_reserved(self):
        return int(6.0 * _GIB)


def ticking_clock(step: float = 12.0):
    """Clock that advances ``step`` seconds per call."""
    state = {"t": 0.0}

    def clock():
        state["t"] += step
        return state["t"]

    return clock


class RunCaseTests(unittest.TestCase):
    """Single-case execution and measurement."""

    def test_success_records_metrics(self):
        """Success path: timings, peaks and phases are captured; seed is fixed."""
        seen = {}

        def fake_generate(dit, llm, params, config, save_dir=None):
            seen.update(seed=params.seed, seeds=config.seeds, random=config.use_random_seed)
            return SimpleNamespace(success=True, audios=[], extra_outputs={"time_costs": {"dit_total": 4.2, "note": "x"}})

        case = standard_cases(False)[0]
        run = run_case(None, None, case, "out", generate_fn=fake_generate, cuda=FakeCuda(), clock=ticking_clock())
        self.assertTrue(run.success)
        self.assertEqual(run.wall_s, 12.0)
        self.assertEqual(run.peak_vram_allocated_gib, 5.5)
        self.assertEqual(run.phases_s, {"dit_total": 4.2})
        self.assertEqual(seen, {"seed": 42, "seeds": [42], "random": False})

    def test_engine_exception_is_recorded_not_raised(self):
        """Edge case: an OOM-like exception becomes a failed run with the error text."""

        def oom(*_a, **_k):
            raise RuntimeError("CUDA out of memory")

        run = run_case(None, None, standard_cases(False)[0], "out", generate_fn=oom, clock=ticking_clock())
        self.assertFalse(run.success)
        self.assertIn("out of memory", run.error)
        self.assertIsNone(run.rtf)

    def test_lm_flags_follow_case(self):
        """Non-target: no-LM cases disable thinking and every CoT flag."""
        params, _ = build_request(standard_cases(False)[0])
        self.assertFalse(params.thinking or params.use_cot_metas or params.use_cot_caption)
        self.assertEqual(numeric_phases({}), {})


class SessionTests(unittest.TestCase):
    """Initialization guard and run ordering."""

    def test_missing_models_raise_before_engine_import(self):
        """Regression: absent checkpoints fail fast; nothing is downloaded."""
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(MissingModelsError):
                init_handlers(Path(tmp), EngineSettings())

    def test_warmup_then_cases_in_order(self):
        """One warm-up run precedes each duration repeated ``repeats`` times."""
        order = []

        def runner(dit, llm, case, save_dir, warmup=False, **_kw):
            order.append((case.case_id, warmup))
            return SimpleNamespace(to_dict=lambda: {})

        report = run_benchmark(
            Path("."), EngineSettings(), {}, "out", [30.0, 60.0], repeats=2,
            init_fn=lambda *_a: (None, None), case_runner=runner,
        )
        self.assertEqual(order[0], ("std-10s-nolm", True))
        self.assertEqual([c for c, _ in order[1:]], ["std-30s-nolm"] * 2 + ["std-60s-nolm"] * 2)
        self.assertIsNotNone(report.init_s)


if __name__ == "__main__":
    unittest.main()
