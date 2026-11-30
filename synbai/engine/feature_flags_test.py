"""Unit tests for feature flags."""

import os
import unittest
from unittest import mock


class FeatureFlagsTests(unittest.TestCase):
    """Feature flags respect environment variables and default to off."""

    def test_defaults_are_false(self):
        """All flags default to False when no env vars are set."""
        with mock.patch.dict(os.environ, {}, clear=True):
            import importlib
            import synbai.feature_flags as ff
            importlib.reload(ff)
            self.assertFalse(ff.SHOW_ADVANCED)
            self.assertFalse(ff.ENABLE_TRAINING)
            self.assertFalse(ff.ENABLE_CUSTOM_PROFILE)
            self.assertFalse(ff.ENABLE_BATCH)
            self.assertFalse(ff.ENABLE_BASE_MODELS)
            self.assertFalse(ff.ENABLE_LICENSING)

    def test_env_var_enables_flag(self):
        """Setting SYNBAI_SHOW_ADVANCED=1 enables it."""
        with mock.patch.dict(os.environ, {"SYNBAI_SHOW_ADVANCED": "1"}):
            import importlib
            import synbai.feature_flags as ff
            importlib.reload(ff)
            self.assertTrue(ff.SHOW_ADVANCED)

    def test_env_var_true_string(self):
        """'true' and 'yes' are truthy."""
        for val in ("true", "True", "yes", "YES"):
            with mock.patch.dict(os.environ, {"SYNBAI_ENABLE_BATCH": val}):
                import importlib
                import synbai.feature_flags as ff
                importlib.reload(ff)
                self.assertTrue(ff.ENABLE_BATCH, f"Failed for {val}")

    def test_env_var_no_is_falsy(self):
        """'no' and '0' are falsy."""
        for val in ("no", "0", "false"):
            with mock.patch.dict(os.environ, {"SYNBAI_ENABLE_BATCH": val}):
                import importlib
                import synbai.feature_flags as ff
                importlib.reload(ff)
                self.assertFalse(ff.ENABLE_BATCH, f"Failed for {val}")


if __name__ == "__main__":
    unittest.main()
