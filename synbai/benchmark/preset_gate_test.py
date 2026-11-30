"""Tests for synbai.benchmark.preset_gate — one test per criterion, fail-closed."""

import unittest
from typing import Dict

from synbai.benchmark.schema import BenchmarkRun
from synbai.benchmark.stats import RunStats, aggregate_runs
from synbai.benchmark.preset_gate import (
    MIN_AB_PREFERENCE,
    VRAM_LIMIT_GIB,
    GateResult,
    check_preset_gate,
)


def _stable_runs(case_id: str, wall: float, n: int = 3) -> list:
    """n identical wall-time runs → CV=0 → stable."""
    return [BenchmarkRun(case_id=case_id, warmup=False, success=True, wall_s=wall)
            for _ in range(n)]


def _make_stats(pairs) -> Dict[str, RunStats]:
    """Build stats from (case_id, wall_s) pairs with n=3 identical runs each."""
    runs = []
    for case_id, wall in pairs:
        runs.extend(_stable_runs(case_id, wall))
    return aggregate_runs(runs)


def _full_ab(candidate_label="B", n_prefer=4, n_total=5) -> dict:
    """AB_LISTENING dict with enough preference for the candidate."""
    evals = [{"preference": candidate_label}] * n_prefer
    evals += [{"preference": "A"}] * (n_total - n_prefer)
    return {"candidate_label": candidate_label, "evaluators": evals, "verdict": ""}


def _all_stable_stats():
    cur = _make_stats([("std-30s-nolm", 10.0), ("std-60s-nolm", 20.0), ("std-120s-nolm", 40.0)])
    cnd = _make_stats([("std-30s-nolm", 8.0), ("std-60s-nolm", 16.0), ("std-120s-nolm", 32.0)])
    return cur, cnd


class GateFullPassTests(unittest.TestCase):

    def test_all_criteria_pass(self):
        """Success path: all criteria met → gate passes."""
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertTrue(result.passed)
        self.assertEqual(result.reason, "all criteria met")
        self.assertTrue(all(result.checks.values()))


class StabilityCriterionTests(unittest.TestCase):

    def test_fails_when_current_missing_duration(self):
        """Gate fails when current config has no 120s case."""
        cur = _make_stats([("std-30s-nolm", 10.0), ("std-60s-nolm", 20.0)])
        _, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("stability", result.reason)

    def test_fails_when_candidate_unstable(self):
        """Gate fails when candidate has n=3 but high CV (> 5%)."""
        cur, _ = _all_stable_stats()
        cnd_runs = (
            _stable_runs("std-30s-nolm", 1.0)        # unstable: 1, 10, 100
            + [BenchmarkRun("std-30s-nolm", False, True, 10.0)]
            + [BenchmarkRun("std-30s-nolm", False, True, 100.0)]
            + _stable_runs("std-60s-nolm", 16.0)
            + _stable_runs("std-120s-nolm", 32.0)
        )
        cnd = aggregate_runs(cnd_runs)
        self.assertFalse(cnd["std-30s-nolm"].stable)
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("stability", result.reason)


class SpeedCriterionTests(unittest.TestCase):

    def test_fails_when_candidate_wins_only_one_duration(self):
        """Gate fails when candidate is faster on only 1 of 3 durations."""
        cur = _make_stats([("std-30s-nolm", 10.0), ("std-60s-nolm", 20.0), ("std-120s-nolm", 40.0)])
        # candidate faster only at 120s; ties at 30/60
        cnd = _make_stats([("std-30s-nolm", 10.0), ("std-60s-nolm", 20.0), ("std-120s-nolm", 30.0)])
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("speed", result.reason)

    def test_passes_when_candidate_wins_two_durations(self):
        """Gate passes the speed criterion when candidate wins 2 of 3 durations."""
        cur = _make_stats([("std-30s-nolm", 10.0), ("std-60s-nolm", 20.0), ("std-120s-nolm", 40.0)])
        cnd = _make_stats([("std-30s-nolm", 7.0), ("std-60s-nolm", 14.0), ("std-120s-nolm", 40.0)])
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertTrue(result.checks.get("speed", False))


class VramCriterionTests(unittest.TestCase):

    def test_fails_when_vram_missing(self):
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=None, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_when_vram_exceeds_limit(self):
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=VRAM_LIMIT_GIB + 0.1, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_passes_at_exact_limit(self):
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=VRAM_LIMIT_GIB, ab_data=_full_ab())
        self.assertTrue(result.checks.get("vram", False))


class ABCriterionTests(unittest.TestCase):

    def test_fails_when_ab_data_missing(self):
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=None)
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_fails_when_verdict_pending(self):
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "pending", "candidate_label": "B", "evaluators": [{"preference": "B"}]}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_fails_when_no_evaluators(self):
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "", "candidate_label": "B", "evaluators": []}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)

    def test_fails_when_candidate_label_missing(self):
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "", "evaluators": [{"preference": "B"}]}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_fails_when_preference_below_threshold(self):
        cur, cnd = _all_stable_stats()
        # 50% prefer B, need >= 60%
        ab = _full_ab(candidate_label="B", n_prefer=1, n_total=2)
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_passes_with_equivalent_verdict(self):
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "equivalent", "candidate_label": "B", "evaluators": [{"preference": "A"}]}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertTrue(result.checks.get("ab_listening", False))

    def test_passes_with_invalid_top_level_ab_type(self):
        """Non-dict AB data fails gracefully."""
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data="bad_string")
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_fails_when_evaluator_is_not_dict(self):
        """Regression: list entry that is not a dict → fails without exception."""
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "", "candidate_label": "B", "evaluators": ["B", "B", "A"]}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)
        self.assertIn("ab_listening", result.reason)

    def test_fails_when_evaluator_preference_missing(self):
        """Regression: evaluator dict with no 'preference' key → fails without exception."""
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "", "candidate_label": "B", "evaluators": [{"comment": "good"}]}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)

    def test_fails_when_evaluators_is_not_list(self):
        """Regression: evaluators field is a dict, not a list → fails without exception."""
        cur, cnd = _all_stable_stats()
        ab = {"verdict": "", "candidate_label": "B", "evaluators": {"user": "B"}}
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=ab)
        self.assertFalse(result.passed)


class VramEdgeCaseTests(unittest.TestCase):
    """Regression tests for _check_vram strict type/value validation."""

    def _vram_check(self, vram):
        cur, cnd = _all_stable_stats()
        return check_preset_gate(cur, cnd, candidate_vram_max_gib=vram, ab_data=_full_ab())

    def test_fails_on_bool_true(self):
        """bool is a subclass of int — must be explicitly rejected."""
        result = self._vram_check(True)
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_on_string_value(self):
        result = self._vram_check("5.0")
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_on_nan(self):
        import math
        result = self._vram_check(float("nan"))
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_on_infinity(self):
        result = self._vram_check(float("inf"))
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_on_zero(self):
        result = self._vram_check(0)
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_fails_on_negative(self):
        result = self._vram_check(-1.5)
        self.assertFalse(result.passed)
        self.assertIn("vram", result.reason)

    def test_passes_on_valid_float(self):
        result = self._vram_check(4.5)
        self.assertTrue(result.checks.get("vram", False))

    def test_passes_on_valid_int(self):
        result = self._vram_check(5)
        self.assertTrue(result.checks.get("vram", False))


class GateChecksMapTests(unittest.TestCase):

    def test_checks_map_includes_all_criteria(self):
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertIn("stability", result.checks)
        self.assertIn("speed", result.checks)
        self.assertIn("vram", result.checks)
        self.assertIn("ab_listening", result.checks)

    def test_checks_map_records_false_for_failing_criterion(self):
        """Checks map shows False for the failing criterion even though gate fails."""
        cur, cnd = _all_stable_stats()
        result = check_preset_gate(cur, cnd, candidate_vram_max_gib=None, ab_data=_full_ab())
        self.assertFalse(result.checks["vram"])

    def test_empty_stats_fails_stability(self):
        """Empty stats dict fails at the stability criterion — no valid cases."""
        result = check_preset_gate({}, {}, candidate_vram_max_gib=5.0, ab_data=_full_ab())
        self.assertFalse(result.passed)
        self.assertIn("stability", result.reason)


if __name__ == "__main__":
    unittest.main()
