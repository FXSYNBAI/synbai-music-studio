# Synbai Music Studio - Windows Installer and Updater (Etapa 9)

Status: the large internal full installer remains preserved in `dist\installer`.
The intended release is a small signed bootstrap installer that downloads a
separately published full archive. A 35.9 MB unconfigured, unsigned internal
bootstrap candidate is in `dist\bootstrap-installer`; the direct public archive
URL is not configured, so it is not distributable. No deployment or
publication has been performed.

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

## Bootstrap installer behavior

- Installs under `%LOCALAPPDATA%\Programs\Synbai Music Studio`; no elevation.
- The bootstrap payload contains the dual-tab launcher, archive URL/hash
  configuration, and legal notice only. The build enforces an installer size
  below 100 MB and uses a separate `dist\bootstrap-installer` output so it
  cannot overwrite the preserved large internal installer.
- After the user accepts the EULA and completes the small Inno install, the
  launcher opens and starts downloading the application archive automatically.
  The download can be cancelled and resumed. Public HTTPS URLs without
  embedded credentials are accepted. Redirects must remain HTTPS; the full
  archive is checked against its configured SHA-256, then validated and
  extracted to a staging directory.
  Archive paths, links, duplicate entries, file counts, expanded size, disk
  space, and the required app/Python/C++ files are checked before installation.
  The bootstrap config is not replaced by content from the downloaded archive.
- Build-time parameters are `-ArchiveUrl` and `-ArchiveSha256`. Non-developer
  and signed builds require both; developer builds may be created unconfigured
  for size and UI testing, but will report missing archive configuration when
  launched.
- When the application source and Python runtime are present beside the
  launcher, it owns the local server and hosts the complete Gradio UI in an
  embedded WebView2 window; normal use does not open a separate browser.
- The desktop window presents two independent tabs: the complete Gradio/Python
  application and the `ace-server` C++ WebUI. When the pinned GGUF runtime and
  required model files are installed under `%LOCALAPPDATA%\SynbaiMusic`, the
  launcher starts `ace-server` on loopback and loads its WebUI in the second
  tab. Without that runtime or its models, the Python tab remains usable and
  the C++ tab explains what is missing.
- The desktop window opens maximized, remains resizable, and retains the UI's
  normal page scrolling and zoom controls. Windows must have the Evergreen
  WebView2 Runtime installed.
- The separately hosted full archive contains app source, Python runtime and
  C++ server; GGUF model weights remain outside both the bootstrap and app
  archive and are expected under the user's model directory.
- The public full application archive is versioned separately from the small
  bootstrapper and is hosted on Cloudflare R2. Release archives are built from
  `dist\full-payload`; the packaging script rejects bundled model weights and
  emits a SHA-256 sidecar.
- For an internal full build, provide a prepared Python runtime directory
  containing `python.exe` (and, if needed, a separate `site-packages`
  directory) plus an `ace-server` Release directory containing
  `ace-server.exe` and its adjacent DLLs to
  `packaging\windows\prepare_full_build.ps1`. It stages the source and both
  runtimes under `dist\full-payload`; this directory is the source for the
  published archive, not the bootstrap installer. The script excludes
  environment secrets, caches and model weights.
- Cloudflare Pages static assets are limited to 25 MiB per file, so the
  multi-GB application archive is published as sub-2-GiB GitHub release parts
  and assembled by the launcher. This does not create another R2 object or
  bucket; the existing website download URL is left intact. See
  https://developers.cloudflare.com/pages/platform/limits/.
- `https://daciavie.ro/` currently redirects to a Shopify `/password` page;
  this repository contains no DaciaVie website source, Cloudflare Pages
  configuration, or direct public R2 object URL. The separate local DaciaVie
  static-site bundle is outside this backup and has not been edited or
  deployed. Website integration remains gated on a reviewed preview and
  confirmation of the exact Shopify/Pages destination.
- Public compilation requires `legal/SYNBAI_EULA.txt`. The owner-issued
  version 1.0 terms specify the free-forever model, provider contact details,
  Romanian governing law and mandatory EU/consumer protections. The Inno
  installer and full archive include this file. It is not represented as a
  counsel-reviewed document.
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

