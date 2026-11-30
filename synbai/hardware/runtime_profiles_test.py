"""Unit tests for runtime profile selection and rollback."""

import unittest

from synbai.hardware.runtime_profiles import (
    BLACKWELL,
    COMPAT,
    FEATURE_FLAG_ENV,
    REQUIRED_PROBES,
    failed_probes,
    flag_enabled,
    select_runtime,
)


def report(ok_names, failed_names=()):
    """Build a probe report with the given passing/failing probe names."""
    probes = [{"name": n, "ok": True} for n in ok_names] + [{"name": n, "ok": False} for n in failed_names]
    return {"all_ok": not failed_names, "probes": probes}


class SelectRuntimeTests(unittest.TestCase):
    """Feature flag and rollback behaviour."""

    def test_flag_on_and_all_probes_pass_selects_blackwell(self):
        """Success path: experimental profile only with flag + full probe pass."""
        profile, reason = select_runtime(True, report(REQUIRED_PROBES))
        self.assertIs(profile, BLACKWELL)
        self.assertIn("passed", reason)

    def test_single_failed_probe_rolls_back(self):
        """Regression: any failed required probe rolls back to cuda128_compat."""
        names = [n for n in REQUIRED_PROBES if n != "audio_save"]
        profile, reason = select_runtime(True, report(names, ["audio_save"]))
        self.assertIs(profile, COMPAT)
        self.assertIn("audio_save", reason)

    def test_missing_report_rolls_back(self):
        """Edge case: no probe results (e.g. runtime not installed) means compat."""
        profile, _ = select_runtime(True, None)
        self.assertIs(profile, COMPAT)
        self.assertEqual(failed_probes({}), list(REQUIRED_PROBES))

    def test_flag_off_keeps_stable_default(self):
        """Non-target: default behaviour is unchanged even if probes pass."""
        profile, _ = select_runtime(False, report(REQUIRED_PROBES))
        self.assertIs(profile, COMPAT)
        self.assertFalse(COMPAT.experimental)

    def test_flag_parsing(self):
        """Only explicit truthy values enable the flag."""
        self.assertTrue(flag_enabled({FEATURE_FLAG_ENV: "1"}))
        self.assertTrue(flag_enabled({FEATURE_FLAG_ENV: " On "}))
        self.assertFalse(flag_enabled({FEATURE_FLAG_ENV: "0"}))
        self.assertFalse(flag_enabled({}))


if __name__ == "__main__":
    unittest.main()
