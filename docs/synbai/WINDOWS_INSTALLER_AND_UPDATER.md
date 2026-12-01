# Synbai Music Studio - Windows Installer and Updater (Etapa 9)

Status: an internal developer artifact has been built, Azure-signed, installed
and uninstalled locally. It is not a public release candidate and has not been
tested on a clean Windows VM or published.

## Packaging decision

The first target is a per-user Inno Setup EXE bootstrapper. It matches the
current unpackaged Python/Win32 application, allows custom model storage and
repair, supports Softonic/direct download, and can launch the hardware-aware
runtime/model download after consent. It must not contain models, caches,
PortableGit, drivers or CUDA Toolkit.

The second target will be MSIX after the EXE workflow is validated. Both targets
will reuse the same staged application payload, signed update manifest, SHA-256
checksums, SBOM and legal bundle. MSIX is attractive for Microsoft Store update
and clean uninstall, but it is not claimed complete in this stage.

| Format | Decision | Reason |
|---|---|---|
| Inno Setup EXE | Primary v1 bootstrapper | Flexible per-user Win32 install and custom post-install model/runtime flow. |
| MSIX | Planned second target | Store signing/update and clean package lifecycle; requires packaging/runtime compatibility validation. |
| MSI/WiX | Deferred | Strong enterprise repair/deployment but more complexity without a current enterprise requirement. |

## Installer behavior

- Installs under `%LOCALAPPDATA%\Programs\Synbai Music Studio`; no elevation.
- Bootstrap payload contains launcher/updater/legal material only.
- When the application source and Python runtime are present beside the
  launcher, it owns the local server and hosts the complete Gradio UI in an
  embedded WebView2 window; normal use does not open a separate browser.
- When the pinned GGUF runtime and Turbo Q8_0 / LM 4B Q8_0 model files are
  installed under `%LOCALAPPDATA%\SynbaiMusic`, the launcher starts the C++
  server headlessly on loopback and passes its API URL to the full Gradio UI.
  Compatible single-song text-to-music requests use GGUF; unsupported tasks or
  parameters continue through the existing Python backend. The C++ WebUI is
  not exposed as a second interface.
- The desktop window opens maximized, remains resizable, and retains the UI's
  normal page scrolling and zoom controls. Windows must have the Evergreen
  WebView2 Runtime installed.
- The current bootstrap payload does not include the application source or
  Python runtime; packaging those components remains a separate release task.
- Commercial compilation requires `legal/SYNBAI_EULA.txt`; the existing EULA
  draft is deliberately rejected until counsel approves a final document.
- `-Developer` builds use a conspicuous `INTERNAL-UNSIGNED` filename and a
  non-distribution notice, so packaging tests do not weaken the legal gate.
- Runtime and models download later, after hardware detection, space check,
  license acceptance and user consent.
- Rerunning the same stable AppId supports repair/overwrite.
- Uninstall removes application files but has no rule deleting projects, model
  storage, downloaded output or user settings.
- Does not install drivers, disable antivirus or silently add exclusions.

## Updater security

The client accepts only an HTTPS payload whose strict manifest is Ed25519
signed and whose declared size and SHA-256 match. Stable and beta channels are
separate. Minimum supported application version prevents unsafe direct jumps;
catalog version remains explicit. Downloads use a `.part` file and atomic
rename. Directory swap retains one previous version for health-check rollback.

Private manifest-signing keys and Azure credentials are never stored in the
repository. The manifest signature protects update metadata independently of
TLS and Authenticode.

## Artifact Signing

The owner-provided Azure configuration has an active Public Trust certificate
profile. Repository metadata contains only endpoint, account name and profile
name. Authentication uses `DefaultAzureCredential`; assign the minimum Artifact
Signing Certificate Profile Signer role to CI through workload identity/OIDC.
Do not add client secrets.

CI prerequisites:

1. Supported Windows SDK SignTool (Microsoft requires 10.0.2261.755 or later).
2. .NET 8 runtime and Artifact Signing Client Tools/dlib.
3. `SYNBAI_SIGNTOOL_PATH` and `SYNBAI_ARTIFACT_SIGNING_DLIB` paths.
4. Azure workload identity authorized only to sign with `SynbaiPublic`.
5. Microsoft Artifact Signing timestamp server and post-signature verification.

Official setup:
https://learn.microsoft.com/azure/artifact-signing/how-to-signing-integrations

## Release output

Each release must contain signed EXE/MSIX artifacts as applicable,
`SHA256SUMS`, signed update manifest + detached signature, locked dependency
inventory/SBOM, release notes, legal notices and version/catalog compatibility
metadata. Antivirus reports are evidence snapshots, not safety guarantees.

## Required clean-Windows gate

The following remain `NOT TESTED`: first install, non-admin install, launch,
runtime/model download and resume, upgrade, repair, rollback, uninstall,
project preservation, long-path handling, antivirus/SmartScreen behavior and
signature/timestamp validation. They require a disposable clean Windows VM.

## Local evidence (2026-11-30)

- Inno Setup 6.7.3 compiled the self-contained launcher payload.
- Azure Artifact Signing succeeded with the `SynbaiPublic` Public Trust profile.
- Windows reported a valid Authenticode signature and Microsoft timestamp.
- Silent per-user install and uninstall succeeded; the test install directory
  was absent afterward.
- 215/215 Synbai tests passed on both cu128 and cu132 runtimes.

Artifact Signing issues short-lived certificates and renews them automatically;
the profile UI's near-term certificate expiry is therefore not by itself a
release blocker. Timestamping remains mandatory.

