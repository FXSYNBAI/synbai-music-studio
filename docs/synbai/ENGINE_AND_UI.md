# Synbai Music Studio — Engine & UI (Etapa 5)

> Data: 2026-11-30. Fișierele noi se află în `synbai/engine/`, `synbai/ui/`, `synbai/app.py`, `synbai/feature_flags.py`. `acestep/**` **nu a fost modificat**.

## 1. Integrarea motorului — blocarea auto-download

**Problema.** `AceStepHandler.initialize_service` descarcă automat 10 GB din HF dacă lipsește `checkpoints/acestep-5Hz-lm-1.7B`, indiferent de modelul cerut.

**Soluția.** `synbai/engine/guard.py` exportă `guarded_init()` — un context manager care înlocuiește temporar cele trei funcții de download din `acestep.handler` cu stub-uri care returnează `(False, "blocked")`. Restaurarea e garantată de `finally`.

Verificarea prealabilă o face `verify_required(checkpoints, dit_model, lm_model)`: parcurge fișierele din catalog și returnează lista componentelor lipsă sau corupte înainte ca motorul să înceapă inițializarea.

## 2. Engine facade — `synbai/engine/facade.py`

Wrapper subțire peste `AceStepHandler` + `LLMHandler`:

| Metodă | Ce face |
|---|---|
| `initialize(progress)` | Verifică prin catalog, apelează `_default_factory` cu `guarded_init()`, setează `is_ready`. |
| `generate(request, progress)` | Transmite `GenerateRequest` la `dit.generate_music()`. |
| `cancel()` | Setează `threading.Event` (verificat între pași la nivel de motor). |
| `is_ready` | True dacă `dit.model is not None`. |

`handler_factory` poate fi înlocuit în teste cu un mock, fără nicio dependență de GPU sau fișiere.

**LOC justification.** `facade.py` are 163 LOC (target 150, cap 200). Include: clasa + 3 metode publice + factory privat + dataclass `GenerateRequest`. O scindare mai mică ar dispersa un concept unic; nu introduce complexitate suplimentară.

## 3. Setările hardware aplicate automat

La pornire, `app.py::_build_engine()` verifică dacă hardware-ul corespunde profilului RTX 5050 (`synbai/hardware/rtx5050_profile.matches`):
- **Da** → `engine_settings(use_lm)`: offload_to_cpu=True, offload_dit_to_cpu=False, BF16 eager, LM 0.6B pt.
- **Alt hardware** → setări implicite conservatoare (offload_to_cpu=True), LM 0.6B dacă use_lm.

Profilul din Etapa 3 e aplicat automat. Niciun cod ACE-Step nu a fost modificat.

## 4. Validare versuri — `synbai/engine/lyrics.py`

| Funcție | Intrare | Ieșire |
|---|---|---|
| `validate_lyrics(text)` | text brut | `LyricsReport`: valid, warnings, errors, sections, is_instrumental |
| `validate_caption(text)` | text prompt | None sau mesaj de eroare |
| `format_for_engine(text, instrumental)` | text, flag | text pregătit pentru engine (`[Instrumental]` dacă e cazul) |

Reguli: max 4096 caractere versuri, max 512 caractere caption. Tag-urile necunoscute produc avertisment, nu eroare.

## 5. Preseturi — `synbai/engine/presets.py`

| Preset | Durata | Pași | LM | Batch |
|---|---|---|---|---|
| **Quick** | 30 s | 8 | Nu | 1 |
| **Standard** | 60 s | 8 | Da (0.6B) | 1 |
| **Extended** | 120 s | 8 | Da (0.6B) | 1 |

`apply_preset(preset, vram_gib)` capachează batch-ul la 1 pe GPU < 10 GiB.

## 6. Feature flags — `synbai/feature_flags.py`

Toate flag-urile sunt `False` implicit. Se activează prin variabile de mediu:

| Flag | Env var | Ce deblochează |
|---|---|---|
| `SHOW_ADVANCED` | `SYNBAI_SHOW_ADVANCED=1` | Panoul Advanced în UI |
| `ENABLE_TRAINING` | `SYNBAI_ENABLE_TRAINING=1` | Tab-ul Training |
| `ENABLE_CUSTOM_PROFILE` | `SYNBAI_ENABLE_CUSTOM_PROFILE=1` | Profile de download personalizate |
| `ENABLE_BATCH` | `SYNBAI_ENABLE_BATCH=1` | Batch > 1 |
| `ENABLE_BASE_MODELS` | `SYNBAI_ENABLE_BASE_MODELS=1` | Modelele base/SFT |

## 7. UI Gradio — `synbai/app.py` + `synbai/ui/generate_tab.py`

`app.py` (100 LOC) este shell-ul: creează `gr.Blocks`, asamblează tab-urile, lansează serverul.

`generate_tab.py` (158 LOC) conține:
- layout-ul tab-ului Generate (caption, versuri, instrumental, limbă, BPM, tonalitate, preset, seed, buton)
- `on_generate()`: validare → construcție request → inițializare engine lazy → generare → returnare audio

Tab-ul **Models** arată statusul verificării catalogului și comanda de download.

Tab-ul **Training** e vizibil doar cu `ENABLE_TRAINING=1`.

**LOC justification.** `generate_tab.py` are 158 LOC (target 150, cap 200). Conține un singur concept: tab-ul de generare cu componentele Gradio și handler-ul de eveniment. Separarea în mai mult de 2 fișiere ar rupe cuplarea naturală dintre componente și handler.

## 8. Testele noi (Etapa 5)

| Fișier | Teste | Ce acoperă |
|---|---|---|
| `synbai/engine/guard_test.py` | 7 | required_dirs, verify_required (tempdir), patch/restore hooks, MissingModelsError |
| `synbai/engine/lyrics_test.py` | 9 | validate_lyrics, validate_caption, format_for_engine |
| `synbai/engine/presets_test.py` | 7 | PRESETS, get_preset, apply_preset VRAM, frozen |
| `synbai/engine/facade_test.py` | 6 | SynbaiEngine cu mock handler: init, generate, cancel, erori |
| `synbai/engine/feature_flags_test.py` | 4 | defaults, env vars truthy/falsy |
| `synbai/app_test.py` | 4 | on_generate: caption prea lungă, BPM invalid, instrumental, modele lipsă |

**Total Etapa 5: 37 teste noi. Total Synbai: 116/116 OK pe ambele runtime-uri.**

## 9. Pornire UI (după descărcarea modelelor)

```
# Cu runtime-ul implicit (cu128)
python -m synbai.app

# Cu runtime-ul Blackwell (cu132)
# (activat din .venv\cu132 cu SYNBAI_ENABLE_CUDA132=1)
.venv\cu132\Scripts\python.exe -m synbai.app
```

La prima pornire, motorul se inițializează la primul clic pe „Generate" (inițializare lazy). Dacă modelele din profilul fast lipsesc, se afișează eroarea și comanda de download.

## 10. Limitări și ce rămâne

- **Progres în timp real** la generare: Gradio progress callback e transmis la handler, dar nu e conectat la o bară de progres în UI (Etapa 6).
- **Anulare** la mijlocul generării: `engine.cancel()` setează event-ul, dar ACE-Step nu verifică event-ul intern încă. Funcționează doar între pași (Etapa 6).
- **Export proiect** (JSON + audio), **crash recovery**, **undo/redo versuri**: Etapa ulterioară.
- **Branding juridic**: MIT/Apache ACE-Step și atribuirea originală păstrate; logo-ul și titlul Synbai sunt adăugate fără a elimina atribuirile.
