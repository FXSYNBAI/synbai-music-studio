"""Static safety tests for the Windows bootstrapper contract."""

from pathlib import Path
import json
import unittest

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "packaging" / "windows" / "SynbaiMusicStudio.iss"
BUILD = ROOT / "packaging" / "windows" / "build_bootstrap.ps1"
SIGNING = ROOT / "packaging" / "windows" / "artifact-signing-metadata.json"
ICON = ROOT / "packaging" / "windows" / "assets" / "synbai-music.ico"
PREPARE = ROOT / "packaging" / "windows" / "prepare_bootstrap.ps1"
LAUNCHER = ROOT / "packaging" / "windows" / "launcher" / "Program.cs"
ARCHIVE_INSTALLER = ROOT / "packaging" / "windows" / "launcher" / "ApplicationArchiveInstaller.cs"
FULL_BUILD = ROOT / "packaging" / "windows" / "prepare_full_build.ps1"
ARCHIVE_BUILD = ROOT / "packaging" / "windows" / "package_full_archive.ps1"


class InstallerContractTests(unittest.TestCase):
    """Prevent admin escalation, model bundling and destructive uninstall rules."""

    def test_installer_is_per_user_and_preserves_user_data(self) -> None:
        """Install without admin and avoid project/model deletion directives."""
        text = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("PrivilegesRequired=lowest", text)
        self.assertIn("{localappdata}\\Programs", text)
        self.assertNotIn("[UninstallDelete]", text)
        self.assertNotIn("checkpoints", text.lower())
        self.assertIn("SYNBAI_EULA.txt", text)
        self.assertNotIn("EULA_DRAFT", text)

    def test_build_rejects_model_payloads_and_gates_signing(self) -> None:
        """Keep large weights out and require external CI signing configuration."""
        text = BUILD.read_text(encoding="utf-8")
        self.assertIn('".safetensors"', text)
        self.assertIn("SYNBAI_SIGNTOOL_COMMAND", text)
        self.assertIn("drafts cannot be packaged", text)
        self.assertNotIn("password", text.lower())

    def test_internal_build_is_visibly_non_distributable(self) -> None:
        """Allow testing without weakening the commercial EULA gate."""
        build = BUILD.read_text(encoding="utf-8")
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("[switch]$Developer", build)
        self.assertIn("-INTERNAL-UNSIGNED", build)
        self.assertIn("Approved legal", build)
        self.assertIn("OutputSuffix", installer)

    def test_launcher_requires_https_and_sha256(self) -> None:
        """Stage a self-contained launcher with verified runtime downloads."""
        prepare = PREPARE.read_text(encoding="utf-8")
        launcher = LAUNCHER.read_text(encoding="utf-8")
        archive = ARCHIVE_INSTALLER.read_text(encoding="utf-8")
        self.assertIn("--self-contained true", prepare)
        self.assertIn("Uri.UriSchemeHttps", launcher)
        self.assertIn("SHA256.HashDataAsync", archive)

    def test_archive_installer_is_safe_and_full_build_scripts_exist(self) -> None:
        """Require verified archive extraction, layout checks, and weight-free staging."""
        archive = ARCHIVE_INSTALLER.read_text(encoding="utf-8")
        self.assertIn("SHA256.HashDataAsync", archive)
        self.assertIn("SafePath", archive)
        self.assertIn("MaxExpandedBytes", archive)
        self.assertIn("EnsureLayout", archive)
        self.assertIn("Model weights are not permitted", FULL_BUILD.read_text(encoding="utf-8"))
        self.assertIn("Get-FileHash", ARCHIVE_BUILD.read_text(encoding="utf-8"))

    def test_exact_windows_icon_is_wired_into_both_executables(self) -> None:
        """Embed the supplied ICO in the launcher and installer shell."""
        project = (ROOT / "packaging" / "windows" / "launcher" /
                   "SynbaiMusicStudio.Launcher.csproj").read_text(encoding="utf-8")
        installer = INSTALLER.read_text(encoding="utf-8")
        self.assertTrue(ICON.is_file())
        self.assertIn("synbai-music.ico", project)
        self.assertIn("SetupIconFile", installer)

    def test_signing_metadata_contains_no_subscription_or_secret(self) -> None:
        """Keep only public Artifact Signing routing data in source control."""
        data = json.loads(SIGNING.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {
            "Endpoint", "CodeSigningAccountName", "CertificateProfileName"
        })
        self.assertEqual(data["CertificateProfileName"], "SynbaiPublic")


if __name__ == "__main__":
    unittest.main()
