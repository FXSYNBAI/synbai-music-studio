# Synbai Music Studio — Audit tehnic, juridic și de produs (Etapa 1)

> Data: 2026-11-30. Bază: commit `1b62344` (tag `v0.1.0`, HEAD detașat), arbore curat.
> Metodă: dovezi din repository, măsurători locale pe mașina țintă și documentație oficială (sursele sunt la final).
> Acest document **nu este consultanță juridică**. Concluziile de licențiere trebuie revizuite de un avocat.

## 0. Mașina țintă (măsurat, nu presupus)

| Element | Valoare | Cum s-a măsurat |
|---|---|---|
| GPU | NVIDIA GeForce RTX 5050 Laptop GPU, compute capability 12.0 | `nvidia-smi --query-gpu`, `torch.cuda.get_device_properties` |
| VRAM | 8151 MiB fizic; 7,93 GiB văzut de torch; ~6,9 GiB liber în idle | `nvidia-smi`, `torch.cuda.mem_get_info()` |
| Driver | 621.14 (CUDA UMD 13.5) | `nvidia-smi` |
| CUDA Toolkit | 13.5 instalat (`CUDA_PATH`) — **nu e folosit de PyTorch** | `nvcc --version` |
| RAM | 31,6 GB | `Win32_ComputerSystem` |
| Python | 3.11.9 embedded (`python_embeded/`) | `sys.version` |
| PyTorch | 2.7.1+cu128, `cuda.is_available()=True`, arch list include `sm_120` | `torch.__version__`, `get_arch_list()` |

Nu s-a rulat încă niciun kernel real și nicio generare. Faptul că `sm_120` apare în arch list e necesar, dar nu suficient.

**Modele locale** (copiate manual de utilizator în `checkpoints/`, ignorat de Git; total 5,90 GB):
- `acestep-v15-turbo/`: 4,46 GB (`model.safetensors` + `silence_latent.pt`)
- `Qwen3-Embedding-0.6B/`: 1,12 GB
- `vae/`: 0,31 GB
- un `.staging/` gol și un `.install.lock`, probabil rămase de la un instalator anterior

**Nu există niciun LM** (nici 0.6B, nici 1.7B). Baseline-ul din Etapa 2 se poate rula acum doar în modul fără LM. Proveniența și revizia exactă a fișierelor copiate nu sunt cunoscute; în Etapa 4 trebuie verificate prin SHA-256 față de un catalog fixat pe o revizie.

## 1. Arhitectura existentă

### 1.1 Pipeline de generare
- **Entry points** (`pyproject.toml` → `[project.scripts]`): `acestep` → `acestep/acestep_v15_pipeline.py:main` (Gradio), `acestep-api` → `acestep/api_server.py:main` (FastAPI), `acestep-download` → `acestep/model_downloader.py:main`. Mai există `cli.py` (1998 LOC) la rădăcină.
- **Facade de inferență**: `acestep/handler.py` (1419 LOC) inițializează DiT, VAE și text encoder, cu device auto (cuda → mps → xpu → cpu, `handler.py:581-613`), torch.compile (`:773`, `:846`) și cuantizare torchao (`:775-807`).
- **Logică descompusă**: `acestep/core/generation/handler/*` are ~45 de module mici (majoritatea < 200 LOC) pentru conditioning, diffusion, VAE encode/decode pe bucăți, progres și lyric alignment. E direcția bună cerută de AGENTS.md.
- **LM (planner, 5 Hz)**: `acestep/llm_inference.py` (**3978 LOC**) și `acestep/constrained_logits_processor.py` (2339 LOC), cu backend `vllm` prin `nano-vllm` vendorizat (`acestep/third_parts/nano-vllm`, MIT) sau `pt`/`mlx`.
- **Modele**: `acestep/models/{turbo,sft,base,mlx}`, cu fișierele `modeling_*` de ~2150 LOC fiecare, aproape duplicate între variante.
- **Scoring**: `acestep/core/scoring/*`.

### 1.2 Model downloader (`acestep/model_downloader.py`, 781 LOC)
- Folosește `snapshot_download` **fără `revision` pin, fără `allow_patterns`, fără verificare SHA** a weights (`:178-183`). SHA-256 e folosit doar pentru sincronizarea fișierelor `.py` de model (`:47-53`).
- Fallback automat HuggingFace ↔ ModelScope (`:210-276`). Alegerea sursei se face prin **conectare TCP la `www.google.com:443`** (`:150`). Pentru un produs comercial, asta e o problemă de privacy/UX: o conexiune la un terț nedeclarată.
- Registry hard-codat: `MAIN_MODEL_REPO = "ACE-Step/Ace-Step1.5"` și `SUBMODEL_REGISTRY` (`:283-307`). **`DEFAULT_LM_MODEL = "acestep-5Hz-lm-1.7B"`**, nepotrivit pentru 8 GB.
- Nu există UI de acceptare a licenței, resume controlat, staging atomic sau verificare a spațiului pe disc.

### 1.3 Configurare GPU și offload (`acestep/gpu_config.py`, 1209 LOC)
- Tier-uri după VRAM (`:134-283`). Pentru 7,93 GiB → **`tier3` (6–8 GB)**: LM doar 0.6B, `offload_to_cpu_default=True`, `offload_dit_to_cpu_default=True`, `quantization_default=True` (INT8), `compile_model_default=True`, batch maxim 2.
- **Granița `<= 8`** (`:509`): o placă de „8 GB” care raportează 7,93 GiB intră în tier3, iar una care raportează 8,0x intră în tier4. Profilul depinde de câțiva MB raportați de driver. E un risc de comportament instabil între laptopuri.
- Override de debug `MAX_CUDA_VRAM` (`:23`). Bun pentru teste deterministe.
- **Conflict local**: `.env` setează `ACESTEP_LM_MODEL_PATH=acestep-5Hz-lm-1.7B` cu `ACESTEP_LM_BACKEND=vllm`, contrar tier3.

### 1.4 UI
- **Gradio** (`acestep/ui/gradio/*`, 48 de fișiere `.py`; `events/__init__.py` are 1658 LOC). Host implicit `127.0.0.1` (`acestep_v15_pipeline.py:140`). E UI-ul principal actual.
- **Studio UI** (`ui/studio.html`, un singur fișier, marcat „Experimental” în `docs/en/studio.md`). Vorbește cu API-ul REST (`/release_task`, `/query_result`).
- În `.gitignore` au rămas foldere moarte: `acestep/gradio_ui/`, `acestep/mlx_dit/`.

### 1.5 API și CLI
- `acestep/api_server.py` (**3341 LOC**). API key opțional (`ACESTEP_API_KEY`, `:290-342`), CORS restrâns la `null`/`localhost` (`:2435`), formate audio flac/mp3/opus/aac/wav/wav32. MP3/Opus/AAC trec prin `torchaudio.save(backend='ffmpeg')` (`audio_utils.py:147-153`), deci depind de bibliotecile FFmpeg prezente pe sistem.
- `openrouter/` și `acestep/openrouter_adapter.py`: integrare cu un serviciu cloud terț. Trebuie izolată sau feature-flagged într-un produs „local”.

### 1.6 Teste existente (rulat local)
```
python_embeded\python.exe -m unittest discover -s acestep -t . -p "*_test.py"
Ran 291 tests in 1.308s — FAILED (failures=2, errors=1)
```
- 34 de fișiere `*_test.py` sub `acestep/`. Rulează rapid (~1,3 s), fără GPU real.
- Eșecuri pre-existente, independente de Synbai:
  - `help_content_test` (2): mock-ul `gr.HTML` nu e aplicat în Gradio 6.2.
  - `training_utils_test.TestSafeJoin.test_valid_relative_path`: așteaptă căi POSIX (`/base`) și pică pe Windows.
- Nu există CI de teste (`.github/workflows/` conține doar `codeql.yml`).

### 1.7 Fișiere excesiv de mari / cu responsabilități mixte (> 1000 LOC)
| Fișier | LOC | Problemă |
|---|---|---|
| `acestep/llm_inference.py` | 3978 | LM load + backend switch + sampling + formatare |
| `acestep/api_server.py` | 3341 | rute + worker + queue + config + main |
| `acestep/constrained_logits_processor.py` | 2339 | FSM de constrângeri |
| `acestep/models/*/modeling_*.py` | ~2150 ×3 | cod de model duplicat între variante |
| `cli.py` | 1998 | CLI monolitic |
| `acestep/training/trainer.py` | 1703 | training (în afara scope-ului produsului inițial) |
| `acestep/ui/gradio/events/__init__.py` | 1658 | handlers Gradio |
| `acestep/handler.py` | 1419 | facade + init + offload + compile + quant |
| `acestep/inference.py` | 1253 | orchestrare inferență |
| `acestep/gpu_config.py` | 1209 | tier-uri + detecție + estimări |

Recomandare: **nu le refactorizăm**. Construim straturile Synbai *în jurul* lor (facade stabile), conform AGENTS.md și #408.

## 2. Configurația CUDA

### 2.1 Starea actuală pe Windows
`pyproject.toml:10-12` și `requirements.txt:5-7` fixează `torch==2.7.1+cu128`, `torchvision==0.22.1+cu128`, `torchaudio==2.7.1+cu128` pe win32. Linux x86_64 folosește deja torch 2.10.0+cu128, iar Linux aarch64 folosește 2.10.0+cu130. Asta arată că restul codului funcționează cu torch mai nou, dar numai pe Linux.

### 2.2 Driver vs Toolkit vs runtime
- **Driverul** (621.14, UMD 13.5) decide ce runtime CUDA poate rula. 13.5 ≥ 13.2, deci un wheel cu13.2 e acceptat de driver.
- **CUDA Toolkit** (13.5, `nvcc`) e necesar doar pentru compilarea de extensii. Wheel-urile PyTorch își includ propriul runtime (cuBLAS, cuDNN etc.). Utilizatorul final **nu are nevoie de Toolkit**.
- **Runtime-ul din PyTorch** e acum 12.8 (`torch.version.cuda`).

### 2.3 Disponibilitatea CUDA 13.2 (documentație oficială, verificat 2026-11-30)
- Blogul PyTorch 2.15: wheel-ul implicit trece pe CUDA 13.2 (toolkit 13.2.2), iar CUDA 13.4 e livrat alături, inclusiv pentru Windows. PyTorch 2.15 cere Python ≥ 3.11.
- Pagina „previous versions” listează `cu128` și `cu132` pentru 2.14.0/2.14.1. Pentru 2.13.0, `cu128` nu apare (decodare manuală, de reverificat).
- Blogul nu confirmă explicit `cu128` pentru 2.15. Implicație: **fallback-ul cu128 poate rămâne pe 2.14.x**, dar nu e sigur că poate urma 2.15.

### 2.4 Biblioteci care blochează upgrade-ul pe Windows
| Componentă | Pin actual | Risc la trecerea pe torch 2.14/2.15 + cu132 |
|---|---|---|
| `flash-attn` | wheel comunitar `flash_attn-2.8.2+cu128torch2.7.1…cp311-win_amd64` (`requirements.txt:54`, `nano-vllm/pyproject.toml`) | **Blocant**: ABI legat strict de torch 2.7.1 + cu128. Nu există wheel oficial Windows. Trebuie găsit sau construit un wheel pentru torch nou + cu132, ori renunțat la el (fallback SDPA, mai lent). |
| `triton-windows` | `>=3.0.0,<3.4` (3.3.1 instalat) | **Blocant** pentru torch.compile/nano-vllm: fiecare versiune torch cere o versiune Triton potrivită. Plafonul `<3.4` trebuie ridicat. |
| `torchaudio` | 2.7.1 | **Risc mare**: în versiunile noi, `torchaudio.save/load` au migrat spre TorchCodec. Apelul `torchaudio.save(..., backend='ffmpeg')` din `audio_utils.py:148-153` poate să nu mai funcționeze. *De verificat în Etapa 3.* |
| `torchcodec` | 0.10.0 | Versiunea trebuie să se potrivească strict cu torch. Pe Windows depinde de DLL-urile FFmpeg. |
| `torchao` | `>=0.14.1,<0.16.0` | Plafonul trebuie ridicat pentru torch nou. API-ul de cuantizare se schimbă între versiuni (vezi shim-ul din `init_service.py:140-152`). |
| `nano-vllm` | vendorizat, 0.2.0 | Depinde de flash-attn și Triton. Moștenește ambele riscuri. |
| `transformers` | `<4.58.0` | Probabil compatibil. De verificat. |

### 2.5 Riscuri specifice Windows
- **torch.compile** cere Triton (pe Windows, fork-ul `triton-windows`). Primul apel compilează (cold start lung), iar cache-ul e fragil la schimbări de driver.
- **Cuantizarea torchao INT8** pentru DiT e activată implicit în tier3. Pe Windows depinde de kerneluri Triton/compile pentru performanță, iar fără ele poate fi *mai lentă* decât BF16.
- **vLLM/nano-vLLM** pe Windows e o cale neoficială (wheel-uri comunitare). Backend-ul `pt` trebuie păstrat ca fallback.
- **SDPA** (`F.scaled_dot_product_attention`) e calea sigură, fără dependențe externe.

## 3. Modelele

| Componentă | Repo HF | Licență (tag HF) | Bază / observații | VRAM (estimări `gpu_config.py`) |
|---|---|---|---|---|
| DiT turbo (implicit) | `ACE-Step/Ace-Step1.5` → `acestep-v15-turbo/` | MIT | — | 4,7 GB bf16; ~2,4 GB INT8 |
| VAE (AutoencoderOobleck) | `ACE-Step/Ace-Step1.5` → `vae/` | MIT | — | 0,33 GB fp16 |
| Text encoder | `ACE-Step/Ace-Step1.5` → `Qwen3-Embedding-0.6B/` | **Apache-2.0** (upstream `Qwen/Qwen3-Embedding-0.6B`) | copie a modelului Qwen | 1,2 GB bf16 |
| LM 1.7B | `ACE-Step/Ace-Step1.5` → `acestep-5Hz-lm-1.7B/` | MIT (tag ACE-Step) | fine-tune din Qwen3-1.7B (Apache-2.0) | 3,4 GB + KV |
| LM 0.6B | `ACE-Step/acestep-5Hz-lm-0.6B` | MIT | fine-tune din Qwen3-0.6B (Apache-2.0). Cardul spune „0.7B params” | 1,2 GB + KV |
| LM 4B | `ACE-Step/acestep-5Hz-lm-4B` | de verificat | Qwen3-4B | 8 GB — exclus pe 8 GB |
| DiT sft/base/turbo-shift1/3/continuous | `ACE-Step/acestep-v15-*` | de verificat individual | — | 4,7 GB |

- Mărimea repo-ului principal: **10,1 GB** (pagina tree HF). Conține turbo + VAE + text encoder + LM 1.7B. **Pentru profilul 8 GB nu trebuie descărcat LM 1.7B**, deci e nevoie de `allow_patterns`.
- **Golul de licență al weights**: repo-ul de weights *nu are fișier LICENSE*, doar tag-ul `mit` (Discussion #27). Un maintainer a promis că adaugă MIT și a confirmat că audio-ul generat „can be used commercially”. Totuși, la commit `19671f4` (Ace-Step1.5) și `148d8ea` (lm-0.6B), fișierul lipsea încă. O promisiune într-un forum nu e o licență. → **Blocant juridic până la fișier LICENSE sau confirmare scrisă.**
- **Header-e Apache-2.0** în `acestep/models/*/modeling_*.py` și `configuration_acestep_v15.py` („Copyright 2025 The ACESTEO Team … Apache License 2.0”) contrazic MIT-ul din rădăcină. În practică: aceste fișiere se tratează ca Apache-2.0 (păstrăm header-ul, includem textul Apache și NOTICE dacă există).
- **Profil realist pentru 8 GB**: turbo DiT + LM 0.6B. Calculul în bf16 fără offload: DiT 4,7 + text encoder 1,2 + VAE 0,33 + LM 1,2 + KV 0,3–0,6 + CUDA context 0,5 ≈ **8,2–8,5 GB**, adică peste cei 6,9 GiB liberi. Zero offload în bf16 e deci **imposibil aritmetic**. Cu DiT INT8 (~2,4 GB) totalul devine ≈ 5,9–6,2 GB, fezabil la limită dacă INT8 funcționează corect pe Windows/Blackwell. Toate cifrele sunt estimări din cod (calibrate pe alte GPU-uri) și trebuie măsurate în Etapa 2.
- **Compromis calitate/viteză**: turbo (puțini pași) e singurul candidat realist. Calitatea relativă LM 0.6B vs fără LM nu poate fi afirmată fără benchmark (Etapa 6). Popularitatea pe HF nu e o dovadă.

## 4. Licențiere (rezumat; detalii în `THIRD_PARTY_INVENTORY.md`)
- **MIT (ACE-Step)**: obligația e păstrarea notificării de copyright și a textului licenței „in all copies or substantial portions”. Rebrandingul e permis. **Eliminarea atribuirii nu e permisă.**
- **Apache-2.0** (fișierele model, transformers, diffusers, gradio, Qwen weights etc.): textul licenței, păstrarea notificărilor și NOTICE (dacă există), plus marcarea fișierelor modificate.
- **Componente cu obligații speciale**:
  - **FFmpeg**: dacă îl livrăm, build-ul LGPL e obligatoriu (nu GPL), cu link dinamic și ofertă de sursă.
  - **PortableGit** (GPL-2.0): *nu trebuie inclus* în installer.
  - `frozendict` (LGPL-3.0): dependență tranzitivă, cu obligații de relink/înlocuire.
  - **Runtime NVIDIA** inclus în wheel-urile torch (cuBLAS/cuDNN/…): redistribuibil conform CUDA EULA, de verificat lista exactă.
  - **certifi** / **tqdm** / **orjson** (MPL-2.0): fișierele rămân sub MPL, cu notificare.
- **Ce intră în installer și în About**: LICENSE MIT ACE-Step integral, `THIRD_PARTY_NOTICES`, licențele modelelor, fraza de atribuire din ghid.

## 5. Produsul
| Categorie | Elemente |
|---|---|
| **Reutilizabil direct** | `handler.py` + `core/generation/handler/*` (inferență), `gpu_config.py` (tier-uri și override de debug), `audio_utils.py` (export), lyric alignment/LRC, API REST ca graniță proces UI ↔ motor |
| **De izolat / înlocuit** | `model_downloader.py` (fără pin, SHA, licență; ping la google.com), selecția LM implicită 1.7B, Gradio ca UI final (bun pentru dev, nu ca shell de produs), `openrouter` (cloud) |
| **Feature-flag (dezactivat implicit)** | LoRA/LoKr training, cover/repaint/extract, stem/lego, Studio UI experimental, OpenRouter, backend vllm pe Windows până la validare, torch.compile, cuantizare până la benchmark |
| **De nu promis încă** | „studio quality”, comparații cu servicii comerciale, durate > 4 min pe 8 GB, zero CPU offload, timp de generare, suport CUDA 13.2 înainte de Etapa 3 |

## 6. Verdicte

| Subiect | Verdict | Motiv |
|---|---|---|
| **CUDA 13.2** | **GO WITH CONDITIONS** | Wheel-uri oficiale cu132 există, iar driverul local (13.5) le acceptă. Condiții: wheel flash-attn/Triton compatibile sau fallback SDPA; verificarea `torchaudio.save` → TorchCodec; profil separat cu rollback la cu128 (2.14.x sau 2.7.1). Nimic nu e testat încă pe mașină. |
| **Zero CPU offload pe RTX 5050 8 GB** | **NO-GO (bf16) / GO WITH CONDITIONS (INT8 DiT + LM 0.6B)** | bf16 ≈ 8,2–8,5 GB > 6,9 GiB liberi. Cu INT8 ≈ 6 GB, fezabil doar dacă benchmark-ul confirmă calitate fără degradare și absența OOM la 30/60/120 s. |
| **Installer bootstrap mic** | **GO WITH CONDITIONS** | Weights (10,1 GB în repo-ul principal) se descarcă separat. Runtime-ul Python + torch CUDA are însă probabil ~3–5 GB (de măsurat), deci „mic” înseamnă bootstrapper + descărcare runtime. Cere Model Manager nou (Etapa 4). |
| **Distribuție comercială** | **GO WITH CONDITIONS** | Codul e MIT/Apache, permisiv. Condiții: fișier LICENSE pentru weights sau confirmare scrisă de la ACE-Step; atribuire păstrată; fără PortableGit/FFmpeg GPL în pachet; review de avocat. |
| **Licențiere Shopify + Cloudflare** | **GO WITH CONDITIONS** | Arhitectural fezabil (Workers + D1 + token semnat asimetric). Condiții: niciun secret în client sau repo; app-ul nu depinde de server pentru proiectele existente; threat model înainte de cod (Etapa 8). Nu a fost testat nimic. |

## Surse
- PyTorch 2.15 release blog — https://pytorch.org/blog/pytorch-2-15-release-blog/
- PyTorch previous versions — https://pytorch.org/get-started/previous-versions/
- ACE-Step/Ace-Step1.5 (model card și tree) — https://huggingface.co/ACE-Step/Ace-Step1.5
- Discussion #27 (licență weights) — https://huggingface.co/ACE-Step/Ace-Step1.5/discussions/27
- ACE-Step/acestep-5Hz-lm-0.6B — https://huggingface.co/ACE-Step/acestep-5Hz-lm-0.6B
- Qwen/Qwen3-Embedding-0.6B, Qwen/Qwen3-0.6B, Qwen/Qwen3-1.7B — https://huggingface.co/Qwen
