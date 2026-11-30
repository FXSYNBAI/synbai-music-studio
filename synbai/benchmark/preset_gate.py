"""Gate logic for changing the default generation preset.

The gate is **fail-closed**: every criterion must pass.  Missing or invalid
evidence is treated as a failure, never as a pass.

Criteria (all required):
1. Both configs have stable stats for the three required durations (30/60/120 s).
2. The candidate config is faster by > 10 % on at least 2 of 3 durations.
3. Candidate peak VRAM ≤ VRAM_LIMIT_GIB on the benchmark hardware.
4. ``AB_LISTENING.json`` is present, non-pending, and shows ≥ 60 % preference
   for the candidate OR an explicit "equivalent" verdict.

The function never raises; all failures are captured in ``GateResult.checks``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from synbai.benchmark.stats import RunStats

#: Durations that must all be covered by both configs.
REQUIRED_DURATION_KEYS = ("30s", "60s", "120s")
#: Minimum speedup outside which the candidate wins a duration.
MIN_SPEEDUP_FRACTION = 0.10  # > 10 %
#: Minimum winning durations for a speed pass.
MIN_WINNING_DURATIONS = 2
#: Maximum allowed candidate peak VRAM (GiB).
VRAM_LIMIT_GIB = 7.0
#: Minimum fraction of evaluators preferring the candidate.
MIN_AB_PREFERENCE = 0.60


@dataclass
class GateResult:
    """Outcome of ``check_preset_gate``.

    Args:
        passed: True only when every criterion passed.
        reason: Human-readable summary of the first failure, or "all criteria met".
        checks: Mapping of criterion name → bool (individual pass/fail).
    """

    passed: bool
    reason: str
    checks: Dict[str, bool] = field(default_factory=dict)


def _duration_key(case_id: str) -> Optional[str]:
    """Extract the duration token (e.g. '30s') from a case_id like 'std-30s-nolm'."""
    for tok in case_id.split("-"):
        if tok.endswith("s") and tok[:-1].isdigit():
            return tok
    return None


def _check_stability(
    stats_current: Dict[str, RunStats],
    stats_candidate: Dict[str, RunStats],
) -> tuple:
    """Return (passed, reason) for the stability criterion."""
    for label, stats in [("current", stats_current), ("candidate", stats_candidate)]:
        covered = {_duration_key(k) for k in stats}
        for dur in REQUIRED_DURATION_KEYS:
            if dur not in covered:
                return False, f"{label} config missing duration {dur}"
            case = next(s for s in stats.values() if _duration_key(s.case_id) == dur)
            if not case.stable:
                return False, (
                    f"{label} '{case.case_id}' not stable "
                    f"(n={case.n}, CV={case.wall_cv:.3f})"
                )
    return True, "ok"


def _check_speed(
    stats_current: Dict[str, RunStats],
    stats_candidate: Dict[str, RunStats],
) -> tuple:
    """Return (passed, reason) for the speed criterion."""
    wins = 0
    for dur in REQUIRED_DURATION_KEYS:
        cur = next((s for s in stats_current.values() if _duration_key(s.case_id) == dur), None)
        cnd = next((s for s in stats_candidate.values() if _duration_key(s.case_id) == dur), None)
        if cur is None or cnd is None:
            continue
        if cnd.wall_mean > 0 and (cur.wall_mean / cnd.wall_mean) > 1.0 + MIN_SPEEDUP_FRACTION:
            wins += 1
    if wins >= MIN_WINNING_DURATIONS:
        return True, f"candidate faster on {wins}/{len(REQUIRED_DURATION_KEYS)} durations"
    return False, f"candidate faster on only {wins}/{len(REQUIRED_DURATION_KEYS)} durations (need {MIN_WINNING_DURATIONS})"


def _check_vram(candidate_vram_max_gib: Optional[float]) -> tuple:
    """Return (passed, reason) for the VRAM criterion.

    Accepts only a finite, positive, non-bool number.  Any other value
    (None, bool, str, NaN, inf, zero, negative) is treated as missing evidence.
    """
    import math
    if candidate_vram_max_gib is None:
        return False, "candidate VRAM not measured"
    if isinstance(candidate_vram_max_gib, bool):
        return False, "candidate VRAM must be a numeric value, not bool"
    if not isinstance(candidate_vram_max_gib, (int, float)):
        return False, f"candidate VRAM must be a number, got {type(candidate_vram_max_gib).__name__}"
    if not math.isfinite(candidate_vram_max_gib):
        return False, f"candidate VRAM must be finite, got {candidate_vram_max_gib}"
    if candidate_vram_max_gib <= 0:
        return False, f"candidate VRAM must be > 0, got {candidate_vram_max_gib}"
    if candidate_vram_max_gib <= VRAM_LIMIT_GIB:
        return True, f"VRAM {candidate_vram_max_gib:.2f} GiB ≤ {VRAM_LIMIT_GIB} GiB"
    return False, f"VRAM {candidate_vram_max_gib:.2f} GiB > {VRAM_LIMIT_GIB} GiB limit"


def _check_ab(ab_data: Optional[Any]) -> tuple:
    """Return (passed, reason) for the A/B listening criterion.

    Validates: non-None dict, non-pending verdict, non-empty list of evaluator
    dicts each containing a non-empty 'preference' string, and ≥60 % preference
    for the candidate OR an explicit "equivalent" verdict.
    Any structural anomaly → False, no exception raised.
    """
    if ab_data is None:
        return False, "AB_LISTENING.json not provided"
    if not isinstance(ab_data, dict):
        return False, "AB_LISTENING.json is not a valid object"
    if ab_data.get("verdict") == "pending":
        return False, "AB verdict is still pending"
    candidate_label = ab_data.get("candidate_label")
    if not candidate_label or not isinstance(candidate_label, str):
        return False, "AB_LISTENING.json missing 'candidate_label'"
    evaluators = ab_data.get("evaluators")
    if not isinstance(evaluators, list) or len(evaluators) == 0:
        return False, "no evaluators recorded in AB data"
    # Every evaluator must be a dict with a non-empty preference string.
    for ev in evaluators:
        if not isinstance(ev, dict):
            return False, "evaluators list contains non-dict entry"
        pref = ev.get("preference")
        if not pref or not isinstance(pref, str):
            return False, "evaluator entry missing valid 'preference' field"
    if ab_data.get("verdict") == "equivalent":
        return True, "AB verdict: equivalent"
    n_prefer = sum(1 for e in evaluators if e.get("preference") == candidate_label)
    pct = n_prefer / len(evaluators)
    if pct >= MIN_AB_PREFERENCE:
        return True, f"{pct:.0%} of evaluators prefer the candidate"
    return False, f"only {pct:.0%} prefer candidate (need ≥ {MIN_AB_PREFERENCE:.0%})"


def check_preset_gate(
    stats_current: Dict[str, RunStats],
    stats_candidate: Dict[str, RunStats],
    candidate_vram_max_gib: Optional[float] = None,
    ab_data: Optional[Any] = None,
) -> GateResult:
    """Check all criteria for changing the default preset.  Fail closed.

    Args:
        stats_current: ``aggregate_runs`` output for the current default config.
        stats_candidate: ``aggregate_runs`` output for the proposed config.
        candidate_vram_max_gib: Maximum peak VRAM measured for the candidate.
        ab_data: Parsed ``AB_LISTENING.json`` dict, or ``None`` if not yet done.

    Returns:
        ``GateResult`` with ``passed=True`` only when every criterion passes.
    """
    criteria = [
        ("stability", _check_stability(stats_current, stats_candidate)),
        ("speed", _check_speed(stats_current, stats_candidate)),
        ("vram", _check_vram(candidate_vram_max_gib)),
        ("ab_listening", _check_ab(ab_data)),
    ]
    checks = {name: passed for name, (passed, _) in criteria}
    for name, (passed, reason) in criteria:
        if not passed:
            return GateResult(passed=False, reason=f"{name}: {reason}", checks=checks)
    return GateResult(passed=True, reason="all criteria met", checks=checks)
