# Synbai Music Studio — Profile CUDA și profilul RTX 5050 (Etapa 3)

> Data: 2026-11-30. Codul `acestep/**`, `requirements.txt`, `pyproject.toml` și `python_embeded` **nu au fost modificate**.
> Toate cifrele provin din rulări reale pe RTX 5050 Laptop (7,93 GiB, CC 12.0, driver 621.14). Fiecare configurație are **o singură rulare măsurată** după warm-up, cu excepția determinismului, unde există rulări repetate. Etapa 6 va face ≥ 3 rulări.

## 1. Profile de runtime

| Profil | Interpreter | torch | Stare |
|---|---|---|---|
| `cuda128_compat` | `python_embeded\python.exe` | 2.7.1+cu128 (`requirements.txt`) | **Implicit, stabil** |
| `cuda132_blackwell` | `.venv\cu132\Scripts\python.exe` (venv separat, ignorat de Git) | 2.15.0+cu132, torchaudio 2.11.1+cu132, torchcodec 0.17.0+cu132, torchao 0.18.0 (`synbai/runtime/requirements-cuda132-blackwell.txt`) | **Experimental**, activat doar de `SYNBAI_ENABLE_CUDA132=1` |

**Selecție și rollback** (`synbai/hardware/runtime_profiles.py`): `cuda132_blackwell` e ales numai dacă flag-ul e activ **și** toate probele obligatorii au trecut în acel runtime. Altfel se revine automat la `cuda128_compat`, cu motivul scris în clar.

**Disponibilitate oficială** (indexul download.pytorch.org, verificat 2026-11-30, Windows, cp311):
- `cu128`: torch 2.7.0 – **2.11.0**
- `cu132`: **2.12.0 – 2.15.0**
- `cu134`: doar 2.15.0
- `cu135`: **nu există** (HTTP 403)

Driverul 621.14 (UMD 13.5) acceptă orice runtime 13.x mai vechi. Wheel-ul aduce propriul runtime, deci **nu e nevoie de CUDA Toolkit** pe mașina utilizatorului.

**Componente excluse din profilul cu132**, cu motiv:
- `flash-attn`: nu există wheel pentru torch 2.15/cu132 pe Windows. Profilul folosește SDPA.
- `triton-windows`: `torch.compile` e oprit în profil.
- `nano-vllm`: backend-ul `vllm` nu e validat. Profilul folosește backend-ul `pt`.

## 2. Probe (`python -m synbai.hardware.cuda_probe`)

| Probă | cu128 | cu132 |
|---|---|---|
| device (sm_120 în arch list) | ✅ | ✅ |
| kernel real (elementwise GPU = CPU) | ✅ | ✅ |
| matmul BF16 (rel_err vs FP32) | ✅ 0,00288 | ✅ 0,00288 |
| matmul FP16 | ✅ 0,00036 | ✅ 0,00036 |
| TF32 | ✅ 0,00029 | ✅ 0,00029 |
| SDPA BF16 | ✅ 0,00370 | ✅ 0,00363 |
| salvare audio WAV + FLAC (prin `acestep.audio_utils.AudioSaver`) | ✅ | ✅ |

Rapoartele: `baseline/2026-11-30_probes_cuda128.json` și `…_cuda132.json`.

Suita unittest ACE-Step dă rezultate identice pe ambele runtime-uri: **291 de teste, aceleași 3 eșecuri pre-existente**. Testele Synbai: **51/51** pe ambele.

## 3. cu132 vs cu128 (turbo, 8 pași, BF16 eager, offload complet)

| Mod | Runtime | Init (s) | 30 s | 60 s | 120 s | Peak VRAM alloc (GiB) |
|---|---|---|---|---|---|---|
| Fără LM | cu128 | 7,57 | 5,68 (repetat: 5,48 / 5,47) | 6,94 | 10,68 | 4,85 |
| Fără LM | cu132 | 7,64 | 6,30 (repetat: 5,70) | 8,01 | 11,64 | 4,84 |
| LM 0.6B (pt) | cu128 | 25,17 | 22,33 | 29,46 | 44,72 | 5,15 |
| LM 0.6B (pt) | cu132 | 25,10 | 22,70 | 30,47 | 46,67 | 5,14 |

**Determinism** (seed 42, WAV, `synbai/benchmark/audio_compare.py`):
- cu128 vs cu128 (două procese separate): **bit-exact** la 10 s și la 30 s
- cu132 vs cu132: **bit-exact** la 10 s și la 30 s
- cu128 vs cu132: **nu e identic**. Corelația e 0,936 la 10 s și 0,953 la 30 s, iar SNR e 8,9 / 10,1 dB. E aceeași piesă ca structură, dar alte rezultate numerice în difuzie. Care sună mai bine **nu se poate stabili** fără evaluare umană (Etapa 6).

## 4. Profilul hardware `blackwell_8gb` (pe runtime-ul cu128)

| Configurație | Init (s) | 30 s | 60 s | 120 s | Peak VRAM alloc / reserved (GiB) | Audio vs referință BF16 |
|---|---|---|---|---|---|---|
| **Fără LM** | | | | | | |
| Offload complet (implicit tier3) | 7,57 | 5,68 | 6,94 | 10,68 | 4,85 / 5,02 | referință |
| **Offload minim** (DiT pe GPU) | 9,75 | **3,58** | **5,38** | **9,42** | 5,78 / 5,80 | **bit-exact** |
| Fără offload, BF16 | — | blocat | — | — | ~7 GB (nvidia-smi) | VAE mutat pe CPU, oprit după 24 min |
| INT8 + torch.compile, fără offload | 18,05 | 2,80 | 4,54 | 8,52 | 4,43 / 4,69 | diferit: corelație 0,937, SNR 8,4 dB |
| **Cu LM 0.6B (pt)** | | | | | | |
| Offload complet | 25,17 | 22,33 | 29,46 | **44,72** | 5,15 / 5,22 | — |
| Offload minim | 25,62 | **15,98** | **23,45** | 52,38 | 6,12 / 6,17 | — |
| INT8 + compile, fără offload | 41,95 | 20,85 | 29,66 | 52,24 | 5,66 / 5,98 | — |

Observații:
- **INT8 fără compile nu pornește**: `AssertionError: Quantization requires compile_model to be True` (motorul ACE-Step). Cu compile pornește. Cu INT8 + LM 0.6B și **zero offload**, VRAM-ul liber înainte de decodare a fost 1,43 GB, deci **zero offload e posibil pe 8 GB doar cu INT8**.
- Cazul LM 120 s cu offload minim (52,4 s) e mai lent decât cu offload complet (44,7 s), deși la 30/60 s e mai rapid. Diferența vine din faza LM: 42,7 s față de 30,7 s. Cu o singură rulare nu se poate separa varianța de un efect real, așa că trebuie re-măsurat (Etapa 6).

## 5. Recomandare (bazată pe cifrele de mai sus)

1. **Runtime implicit: `cuda128_compat`, nemodificat.** cu132 trece toate probele, dar **nu aduce câștig de viteză** (0–9 % mai lent) și schimbă output-ul numeric. Rămâne experimental, în spatele `SYNBAI_ENABLE_CUDA132`. Nu se activează implicit până nu arată un beneficiu măsurat sau până nu devine necesar (de exemplu, dacă cu128 nu mai e livrat pentru torch-ul folosit).
2. **Profilul `blackwell_8gb`** (`synbai/hardware/rtx5050_profile.py`): BF16 eager, **offload minim** (DiT pe GPU; VAE, text encoder și LM offload), LM 0.6B pe backend `pt`, fără compile, fără INT8. Output-ul e bit-exact cu configurația actuală și e mai rapid în 5 din 6 cazuri. Profilul nu e conectat încă la UI sau la motor (se face în Etapa 5), deci comportamentul implicit nu se schimbă.
3. **INT8 + torch.compile**: cel mai rapid fără LM și singura cale spre zero offload. Rămâne însă **în spatele unui flag**, pentru că:
   - schimbă audio-ul (SNR 8,4 dB față de BF16), iar calitatea nu e evaluată;
   - init-ul crește cu 8–17 s;
   - depinde de triton-windows.
   Decizia se ia în Etapa 6, după A/B orb.
4. **Nu folosiți LM 1.7B sau 4B** pe 8 GB (tier3 nu le permite, iar profilul nu le alege niciodată).

## 6. Limitări
- Rulări unice per configurație. Sistemul nu e izolat (alte aplicații foloseau GPU-ul pentru afișare).
- Netestate: backend `vllm`, cu134, durate > 120 s, batch > 1, MP3/Opus (calea FFmpeg).
- Venv-ul `.venv\cu132` ocupă câțiva GB, e local și nu intră în Git.
