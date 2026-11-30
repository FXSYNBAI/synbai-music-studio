# Synbai Music Studio — Arhitectura țintă (propunere, Etapa 1)

> Statut: **propunere**. Nimic din acest document nu e implementat. Toate componentele noi respectă AGENTS.md: module ≤ 150 LOC țintă (≤ 200 hard cap), docstring-uri, type hints și teste unittest fără GPU sau rețea reală.

## Principii
1. **Motorul ACE-Step rămâne intact.** Synbai adaugă straturi deasupra lui prin facade stabile (`AceStepHandler`, `LLMHandler`, `gpu_config`, `audio_utils`). Nu face refactor intern.
2. **Separare pe procese.** Shell-ul desktop (UI) rulează separat de procesul de inferență (Python + CUDA). Un crash sau OOM în inferență nu închide aplicația.
3. **Fără secrete în client.** Clientul conține doar cheia publică de verificare a licenței.
4. **Offline-first.** Proiectele locale se deschid fără server. Doar *generarea nouă* cere entitlement activ (cu grace offline).
5. **Atribuire vizibilă.** ACE-Step apare în About, Licenses și Third-Party Notices.
6. **Platformele existente nu se ating.** Profilul RTX 5050 e un profil hardware separat. CPU/CUDA 12.8/Linux/macOS/ROCm/XPU rămân neschimbate.

## Diagramă de ansamblu
```
┌─────────────────────────── Windows client ───────────────────────────┐
│  Desktop shell / UI (Synbai)                                         │
│    ├─ Lyrics workflow (editor, validare, LRC)                        │
│    ├─ Project / export manager                                       │
│    ├─ Model catalog UI  ──►  Model catalog/downloader (Python)       │
│    ├─ License client  ───────────────────────────────┐               │
│    └─ Updater ─────────────────────────────────┐     │               │
│            │ localhost REST (127.0.0.1, token) │     │               │
│  Inference worker (Python, proces separat)     │     │               │
│    ├─ synbai/engine_facade  → acestep.handler / llm_inference        │
│    └─ Hardware profiler     → acestep.gpu_config (+ profil rtx5050)  │
└────────────────────────────────────────────────┼─────┼───────────────┘
                                                 │     │ HTTPS
                               Cloudflare R2 ◄───┘     ▼
                               (installer, update   Cloudflare Worker (licensing API)
                                manifest semnat)        ├─ D1: entitlements, devices
                                                        └─ Shopify webhooks (HMAC)
                               Cloudflare Pages: website, checkout links, docs
                               Hugging Face: weights (download direct, pin + SHA)
```

## Componente

| # | Componentă | Responsabilitate | Locație propusă | Reutilizează | Etapă |
|---|---|---|---|---|---|
| 1 | **Desktop shell / UI** | Ferestre, navigare, branding Synbai, Advanced ascuns, feature flags | `synbai/ui/` (tehnologia se decide în Etapa 5; candidați: web UI local în WebView2 sau Qt) | API REST existent, `ui/studio.html` ca prototip | 5 |
| 2 | **Inference core** | Pornire worker, cozi, progres pe faze, anulare, seed | `synbai/engine/` (facade subțire) | `acestep/handler.py`, `acestep/inference.py`, `api_server` routes | 2–3, 5 |
| 3 | **Hardware profiler** | Detecție GPU/VRAM/driver, alegere profil (`cuda128_compat` / `cuda132_blackwell`), raport JSON fără PII | `synbai/hardware/` | `gpu_config.get_gpu_memory_gb`, `get_gpu_tier`, `MAX_CUDA_VRAM` | 2–3 |
| 4 | **Model catalog / downloader** | Catalog versionat (repo, revision pin, fișiere, SHA-256, licență, VRAM), download cu resume, staging atomic, verify, repair | `synbai/models/` | Doar ca referință `model_downloader.SUBMODEL_REGISTRY`. Codul nou nu face ping la google.com | 4 |
| 5 | **Lyrics workflow** | Secțiuni, validare, densitate silabe, Generate vs Use my lyrics, undo/redo, TXT/LRC | `synbai/lyrics/` | `core/generation/handler/lyric_*`, `ui/gradio/events/results/lrc_utils` | 5 |
| 6 | **Project / export manager** | Proiect portabil (JSON + audio), metadata, crash recovery, export WAV/FLAC/MP3 | `synbai/projects/` | `acestep/audio_utils.AudioSaver` | 5 |
| 7 | **Updater** | Manifest semnat (Ed25519), SHA-256, canale stable/beta, rollback, compatibilitate app–catalog | `synbai/updater/` + script installer | — | 9 |
| 8 | **License client** | Login/cod, token semnat asimetric, cache offline, grace, protecție clock rollback, ID dispozitiv pseudonimizat resetabil | `synbai/licensing/` | — | 8 |
| 9 | **Cloudflare licensing service** | API activare/refresh/dezactivare, rate limiting, audit fără date sensibile, cheie privată doar în Worker secrets | repo separat `synbai-cloud/worker` | — | 8 |
| 10 | **Shopify webhook integration** | Verificare HMAC, idempotency, replay protection, state machine abonament | în Worker (#9) | — | 8 |
| 11 | **Website / distribution** | Pages (landing, cerințe, prețuri, licențe), R2 (installer versionat, checksum), WinGet/Softonic | repo separat `synbai-cloud/site` | — | 10 |

## Granițe și contracte
- **UI ↔ worker**: HTTP pe `127.0.0.1`, port efemer, token aleator per sesiune transmis prin argumentul de pornire. Mecanismul `ACESTEP_API_KEY` din `api_server.py:290-342` poate fi refolosit.
- **Worker ↔ ACE-Step**: doar prin facade. Profilul RTX 5050 setează parametrii existenți (`offload_to_cpu`, `quantization`, `compile_model`, `lm_model_path`, `backend`) și nu modifică `GPU_TIER_CONFIGS`.
- **Catalog ↔ disc**: `models_root` configurabil. Layout compatibil cu `checkpoints/<component>`, ca motorul existent să găsească fișierele fără modificări.
- **License client ↔ Worker**: JSON + token semnat. Clientul verifică semnătura offline. Serverul nu primește niciodată tokenul Hugging Face.

## Feature flags (implicit OFF)
`training_lora`, `cover_repaint`, `stem_lego`, `openrouter_cloud`, `studio_html_legacy`, `lm_vllm_windows`, `torch_compile`, `quantization_int8` (ON doar dacă benchmark-ul îl validează pentru profilul 8 GB), `cuda132_profile`.

Sursa flag-urilor: un fișier de config local (`settings.json`). Variabile de mediu doar pentru dev.

## Ce nu se schimbă
`acestep/**` (cu excepția unor eventuale hook-uri minimale, justificate în PR), scripturile `start_*.sh/.bat`, cerințele ROCm/XPU/macOS, `LICENSE`.
