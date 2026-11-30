# Synbai Music Studio — Inventar third-party (Etapa 1)

> Inventarul a fost generat pe 2026-11-30 din metadatele pachetelor instalate în `python_embeded` (`importlib.metadata`), din fișierele LICENSE din repository și din model card-urile Hugging Face.
> Câmpul „Licență” e cel *declarat* de pachet. Înainte de release trebuie confirmat cu fișierul LICENSE efectiv (Etapa 7).
> **Nu este consultanță juridică.** Marcajul ⚖️ indică puncte care cer revizuirea unui avocat.

## A. Cod sursă inclus în repository

| Componentă | Locație | Licență | Obligații |
|---|---|---|---|
| ACE-Step 1.5 | rădăcină, `acestep/**` | MIT, „Copyright (c) 2026 ACEStep” (`LICENSE`) | Păstrarea notificării și a textului MIT în toate copiile |
| Fișiere model ACE-Step | `acestep/models/{turbo,sft,base}/modeling_*.py`, `configuration_acestep_v15.py` (6 fișiere) | **Apache-2.0** (header „Copyright 2025 The ACESTEO Team”) ⚖️ | Textul Apache-2.0, păstrarea header-elor, marcarea modificărilor. Conflict cu MIT-ul global, de clarificat cu autorii |
| nano-vllm | `acestep/third_parts/nano-vllm` | MIT, „Copyright (c) 2025 Xingkai Yu” | Păstrarea notificării |
| Studio UI | `ui/studio.html` | MIT (ACE-Step) | — |

## B. Weights / modele

| Model | Sursă | Licență declarată | Bază upstream | Redistribuire comercială |
|---|---|---|---|---|
| acestep-v15-turbo (DiT) | `ACE-Step/Ace-Step1.5` | tag HF `mit`, **fără fișier LICENSE** ⚖️ | — | Neclar până la LICENSE sau confirmare scrisă. Recomandare: **nu redistribuim**; utilizatorul descarcă direct de pe HF |
| vae | `ACE-Step/Ace-Step1.5` | tag `mit`, fără LICENSE ⚖️ | AutoencoderOobleck (arhitectura diffusers) | idem |
| Qwen3-Embedding-0.6B | `ACE-Step/Ace-Step1.5` (copie) / `Qwen/Qwen3-Embedding-0.6B` | **Apache-2.0** | Qwen | Permisă cu textul Apache-2.0 și notificări |
| acestep-5Hz-lm-0.6B | `ACE-Step/acestep-5Hz-lm-0.6B` | tag `mit`, fără LICENSE ⚖️ | Qwen3-0.6B (Apache-2.0) | Derivat dintr-o bază Apache. Notificările Qwen trebuie păstrate |
| acestep-5Hz-lm-1.7B | `ACE-Step/Ace-Step1.5` | tag `mit` ⚖️ | Qwen3-1.7B (Apache-2.0) | idem. Nu e necesar pentru profilul 8 GB |
| acestep-5Hz-lm-4B, DiT sft/base/shift* | `ACE-Step/acestep-*` | **neverificat** | — | De verificat înainte de includerea în catalog |
| ACE-Captioner / Transcriber | nefolosite de pipeline-ul de bază | fine-tune din Qwen2.5-Omni-7B (Apache-2.0, conform maintainer-ului) | — | În afara scope-ului |

**Output-ul generat**: model card-ul și un maintainer (Discussion #27) afirmă că muzica generată poate fi folosită comercial. Asta e o declarație, nu o clauză de licență ⚖️. EULA Synbai nu trebuie să promită mai mult de atât.

## C. Runtime și dependențe Python (instalate, cele relevante pentru distribuție)

| Pachet | Versiune | Licență declarată | Notă |
|---|---|---|---|
| Python (embedded) | 3.11.9 | PSF-2.0 | `python_embeded/LICENSE.txt` trebuie inclus |
| torch / torchvision / torchaudio | 2.7.1+cu128 / 0.22.1 / 2.7.1 | BSD-3-Clause | Wheel-ul **include biblioteci NVIDIA** (cuBLAS, cuDNN, cuFFT…) sub licența NVIDIA ⚖️. Listele de redistribuibile din CUDA EULA trebuie verificate |
| torchcodec | 0.10.0 | BSD-3-Clause | Încarcă FFmpeg dinamic. Vezi secțiunea D |
| torchao | 0.15.0 | metadate UNKNOWN (upstream BSD-3-Clause) | De confirmat |
| flash-attn | 2.8.2 (wheel comunitar sdbds) | BSD-3-Clause | Build terț, cu proveniența de documentat |
| triton-windows | 3.3.1.post21 | MIT | Include toolchain (TinyCC etc.) ⚖️. Licențele incluse trebuie verificate |
| transformers / diffusers / accelerate / peft / safetensors / tokenizers / huggingface_hub | 4.57.6 / 0.36.0 / 1.12.0 / 0.18.1 / 0.7.0 / 0.22.2 / 0.36.1 | Apache-2.0 | NOTICE dacă există |
| gradio / gradio_client | 6.2.0 / 2.0.2 | Apache-2.0 | Include assets frontend. Verificat doar dacă Gradio rămâne în produs |
| fastapi / starlette / uvicorn / pydantic | 0.128.0 / 0.50.0 / 0.40.0 / 2.12.5 | MIT / BSD-3 / BSD-3 / MIT | — |
| numpy / scipy / numba / llvmlite | 2.3.5 / 1.17.0 / 0.63.1 / 0.46.0 | BSD | llvmlite: metadate UNKNOWN (upstream BSD-2 + LLVM Apache-2.0 w/ exceptions) |
| soundfile | 0.13.1 | BSD-3-Clause | Include **libsndfile** (LGPL-2.1) ⚖️ |
| matplotlib | 3.10.8 | PSF-like (matplotlib license) | — |
| modelscope | 1.34.0 | Apache-2.0 | Candidat la eliminare din client (sursă de download chineză, nefolosită de Synbai) |
| lightning / tensorboard / lycoris-lora | 2.6.1 / 2.20.0 / 3.4.0 | Apache-2.0 | Doar pentru training, feature-flagged |
| vector-quantize-pytorch / einops / loguru | 1.27.20 / 0.8.2 / 0.7.3 | MIT | — |
| certifi / tqdm / orjson | 2026.1.4 / 4.67.2 / 3.11.7 | MPL-2.0 (+MIT/Apache) | Notificare. Fișierele MPL rămân MPL |
| frozendict | 2.4.7 | **LGPL-3.0** ⚖️ | Dependență tranzitivă. Trebuie identificat cine o aduce; de evitat dacă e posibil |
| pillow | 12.1.0 | MIT-CMU | — |

Lista completă (132 de distribuții) se regenerează automat în Etapa 7 (SBOM). Nu se întreține manual.

## D. Binare și unelte prezente în folderul de lucru

| Componentă | Licență | Decizie pentru installer |
|---|---|---|
| `PortableGit/` | GPL-2.0 (Git) + diverse | **Nu se include.** Clientul nu are nevoie de Git (ghidul interzice Git LFS în client) |
| FFmpeg (necesar pentru MP3/Opus/AAC prin `torchaudio.save(backend='ffmpeg')` / torchcodec) | LGPL-2.1+ sau GPL, după build ⚖️ | Dacă e inclus: **doar build LGPL**, DLL-uri dinamice, cu textul licenței și oferta de sursă. Alternativ: export MP3 prin encoder permisiv sau doar WAV/FLAC în v1 |
| Driver / CUDA Toolkit NVIDIA | NVIDIA EULA | **Nu se includ.** Utilizatorul își instalează driverul |

## E. Resurse vizuale
| Resursă | Sursă | Licență |
|---|---|---|
| Logo Synbai (PNG/ICO, mai multe mărimi) | furnizat de proprietar (biblioteca proiectului `SMC/assets/logo/`) | Proprietatea Synbai, de confirmat în scris |
| `assets/*.png` (logo ACE-Step, StepFun, organizații) | repository ACE-Step | Mărci ale terților. **Nu se folosesc** în branding-ul Synbai, ci doar în About/atribuire, dacă e cazul |
| Fonturi | nicio dependență de font identificată în repository | De reverificat după alegerea UI |

## F. Ce trebuie inclus în installer și în About (minim)
1. `LICENSE` MIT ACE-Step, integral și nemodificat.
2. `THIRD_PARTY_NOTICES` generat din SBOM (secțiunile A, C, D).
3. `MODEL_LICENSES` (secțiunea B), cu link la fiecare repo HF și revizia fixată.
4. În About, fraza: „Synbai Music Studio includes software derived from ACE-Step 1.5, used under the MIT License.”, cu link la sursă și licență.
5. Textul Apache-2.0 (Qwen, transformers, fișierele model ACE-Step).

## G. Rebranding vs eliminarea atribuirii
- **Permis**: nume propriu (Synbai Music Studio), logo propriu, UI propriu, EULA pentru codul proprietar Synbai și pentru serviciu.
- **Nepermis**: ștergerea notificărilor MIT/Apache, prezentarea codului ACE-Step drept proprietate Synbai, folosirea mărcilor ACE-Step/StepFun ca endorsement.
