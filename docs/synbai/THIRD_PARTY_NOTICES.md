# Synbai Music Studio - Third-Party Notices

Status: release draft, 2026-11-30. **Legal review required before release.**
This document is informational and is not legal advice.

## ACE-Step 1.5

Synbai Music Studio includes software derived from ACE-Step 1.5, used under
the MIT License.

- Source: https://github.com/ACE-Step/ACE-Step-1.5
- Copyright: Copyright (c) 2026 ACEStep
- License: MIT; the complete notice is preserved in the repository `LICENSE`
  and reproduced in `OPEN_SOURCE_LICENSES.md`.
- ACE-Step names and marks remain the property of their respective owners. No
  endorsement of Synbai Music Studio is claimed.

## Bundled source and runtime components

| Component group | License family | Release obligation / decision |
|---|---|---|
| nano-vllm, FastAPI, Pydantic, Loguru, Einops | MIT | Preserve applicable copyright and license notices. |
| Transformers, Diffusers, Accelerate, PEFT, Gradio, Lightning, TensorBoard | Apache-2.0 | Bundle Apache-2.0 text and any upstream NOTICE files. |
| NumPy, SciPy, Numba, Uvicorn, Starlette | BSD variants | Preserve applicable notices and disclaimers. |
| PyTorch, TorchVision, TorchAudio | BSD-style | Preserve PyTorch notices; audit bundled CUDA libraries separately. |
| certifi | MPL-2.0 | Keep covered files and notices under MPL-2.0. |
| SoundFile / libsndfile | BSD / LGPL-2.1-or-later | If libsndfile is shipped, preserve LGPL notices and replacement rights. |
| triton-windows / flash-attn wheel | MIT / BSD-3-Clause declared | Verify every binary and bundled toolchain notice before packaging. |
| frozendict (transitive) | LGPL-3.0 declared | Identify necessity and packaging mode before release. |

This table is a release gate, not a complete SBOM. Exact versions must be
generated from the final locked runtime, not from a developer environment.

## Code with separate headers

Files under `acestep/models/` contain Apache-2.0-style copyright headers even
though the repository root is MIT. Preserve those headers and include the
Apache-2.0 text. **The final license interaction requires legal review.**

## Codecs and native binaries

- NVIDIA drivers and the CUDA Toolkit are not distributed by Synbai.
- FFmpeg is not approved for bundling until its exact build configuration and
  license are recorded. Prefer an LGPL-compatible dynamic build or limit the
  initial release to WAV/FLAC.
- PortableGit and Git LFS are excluded from the customer installer.

## Fonts, icons, logos and visual assets

- The Synbai logo is user-supplied; written ownership/usage confirmation is a
  release prerequisite.
- ACE-Step and third-party logos are not Synbai branding and must not imply
  sponsorship.
- No custom redistributable font pack is currently approved. Re-audit after
  the final desktop shell and installer assets are frozen.

## Models

Model weights are governed separately from application code. See
`MODEL_LICENSES.md`. No model listed as `UNRESOLVED` may be bundled in the
installer or mirrored by Synbai.

