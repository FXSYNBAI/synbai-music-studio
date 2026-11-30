# Synbai Windows Release Test Matrix

No row may be marked PASS without command output, screenshots/logs and artifact
hashes from the tested build.

| Check | Current state | Required evidence |
|---|---|---|
| Bootstrap excludes weights/cache | PASS (static test only) | Builder rejection test and staged file inventory |
| Manifest signature/tamper rejection | PASS (unit test) | Deterministic Ed25519 tests |
| Payload SHA-256/size/atomic download | PASS (unit test) | Success and corruption tests |
| Stable/beta compatibility gate | PASS (unit test) | Version/channel tests |
| Apply + rollback | PASS (unit test) | Temporary-directory swap test |
| Inno EXE compilation | PASS (local internal build) | Inno 6.7.3; retain build log and artifact hash |
| Azure Artifact Signing + timestamp | PASS (local internal build) | Valid Public Trust Authenticode chain and Microsoft timestamp |
| Local silent install/uninstall | PASS | Test directory removed after uninstall |
| Clean Windows install as standard user | NOT TESTED | VM snapshot, install log, launch evidence |
| Upgrade and repair | NOT TESTED | Old/new hashes, preserved settings/projects |
| Uninstall preserves projects/models | NOT TESTED | Before/after directory inventory |
| Model download resume/offline mode | NOT TESTED | Interrupted/resumed download logs |
| MSIX build/install/update/uninstall | PLANNED | Separate target after EXE validation |
| Antivirus/SmartScreen checks | NOT TESTED | Timestamped multi-engine report; no guarantee language |

Public release status: **BLOCKED** only on external release inputs and clean-VM
evidence: final counsel-approved EULA/model licenses, production runtime URL and
SHA-256, clean Windows workflows, and publication approval. Local compilation,
signing, install and uninstall are no longer blockers.
