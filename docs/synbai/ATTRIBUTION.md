# Synbai Music Studio - Attribution

Status: release draft, 2026-11-30. **Legal review required.**

## Mandatory product notice

> Synbai Music Studio includes software derived from ACE-Step 1.5, used under
> the MIT License.

- ACE-Step source: https://github.com/ACE-Step/ACE-Step-1.5
- ACE-Step license: https://github.com/ACE-Step/ACE-Step-1.5/blob/main/LICENSE
- Copyright notice: Copyright (c) 2026 ACEStep

The notice must remain visible in the application's About section, installer
license directory, website legal area and release archive. It must not be
hidden behind a network-only page.

## Brand separation

Synbai Music Studio is independent branding. ACE-Step, StepFun, Hugging Face,
Qwen, NVIDIA and other third-party names and marks belong to their respective
owners. Their presence identifies compatibility or provenance and does not
state sponsorship, certification or endorsement.

Synbai claims rights only in original Synbai code, artwork and services to the
extent those rights have been documented. It does not claim ownership of
ACE-Step code, third-party libraries, model weights, user inputs or user
outputs.

## Packaging checklist

- Preserve the root ACE-Step `LICENSE` unchanged.
- Ship `THIRD_PARTY_NOTICES.md`, `OPEN_SOURCE_LICENSES.md` and
  `MODEL_LICENSES.md` with the desktop package.
- Preserve source-file headers and upstream NOTICE files.
- Provide local/offline access to notices from About.
- Re-run the inventory against the final installer staging directory.

