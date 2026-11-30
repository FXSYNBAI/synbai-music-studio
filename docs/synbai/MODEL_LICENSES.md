# Synbai Music Studio - Model Licenses

Status: release draft, 2026-11-30. **Legal review required before commercial
release.** This inventory is not legal advice.

## Distribution policy

The bootstrap installer contains no model weights. Models are downloaded by
the user from their upstream Hugging Face repositories at pinned revisions,
after license presentation and acceptance. Synbai must not mirror or bundle a
model marked `UNRESOLVED`.

| Model/component | Upstream and pinned revision | Evidence | Release status |
|---|---|---|---|
| ACE-Step v1.5 Turbo DiT and VAE | `ACE-Step/Ace-Step1.5` @ `19671f406d603126926c1b7e2adc169acbcade22` | HF `mit` tag; no license file recorded by audit | **UNRESOLVED - direct download only** |
| Qwen3 Embedding 0.6B copy | same ACE-Step revision; base `Qwen/Qwen3-Embedding-0.6B` | base declared Apache-2.0 | **REVIEW - preserve Qwen/Apache notices** |
| ACE-Step 5Hz LM 0.6B | `ACE-Step/acestep-5Hz-lm-0.6B` @ `148d8ea0225bdab342ee1ae3a354275ccd60ca80` | HF `mit` tag only; Qwen3-0.6B base | **UNRESOLVED - direct download only** |
| ACE-Step 5Hz LM 1.7B | `ACE-Step/Ace-Step1.5` @ `19671f406d603126926c1b7e2adc169acbcade22` | HF `mit` tag only; Qwen3-1.7B base | **UNRESOLVED - not default, direct download only** |
| ACE-Step 5Hz LM 4B | `ACE-Step/acestep-5Hz-lm-4B` @ `0a3ec94b557aea7d508da38b31cfe7341f6ff737` | HF `mit` tag only; Qwen3-4B base | **UNRESOLVED - not compatible with 8 GB default** |
| ACE-Step v1.5 SFT DiT | `ACE-Step/acestep-v15-sft` @ `c410d249e71ea9385a7b586865e65b1473e1098d` | HF `mit` tag only | **UNRESOLVED - direct download only** |
| ACE-Step v1.5 Base DiT | `ACE-Step/acestep-v15-base` @ `e432212fec32b8965a14ffa57ae653438d6abd14` | HF `mit` tag only | **UNRESOLVED - direct download only** |

The machine-readable source of revisions, files and checksums is
`synbai/models/catalog.json`.

## User-created and imported models

LoRA/LoKr adapters and imported checkpoints are not automatically owned,
licensed or endorsed by Synbai. Users must have the rights required by the
base model, training material and intended use. The application must present
the base-model license before training/export when technically possible.

## Output rights

No blanket ownership or exclusivity statement is made for generated output.
Rights may depend on jurisdiction, model terms, input material and third-party
rights. Users remain responsible for reviewing intended commercial use.

## Required evidence before changing a status

Record the upstream license file at the pinned revision, model-card terms,
base-model obligations, commercial-use and redistribution permissions, and a
legal-review decision. A repository tag alone is not sufficient.

