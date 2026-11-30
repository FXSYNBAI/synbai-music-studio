# Synbai Music Studio — Baseline reproductibil (Etapa 2)

> Data: 2026-11-30. Commit de bază: `1b62344` (tag `v0.1.0`). Codul ACE-Step și dependențele **nu au fost modificate**.
> Toate cifrele de mai jos provin din rulări reale pe mașina țintă. Fiecare configurație are **o singură rulare măsurată** după warm-up, deci variația dintre rulări nu e încă măsurată. Etapa 6 cere minimum 3.

## 1. Instrumente

| Comandă | Ce face |
|---|---|
| `python -m synbai.hardware [--json] [--out FILE]` | Diagnostic în text sau JSON: GPU, VRAM total/liber, compute capability, arch list, driver, OS, Python, torch, runtime CUDA, RAM, disc, tier ACE-Step. **Nu colectează** hostname, user, UUID, serial sau bus id. |
| `python -m synbai.benchmark --out FILE [--lm NAME] [--lm-backend pt\|vllm] [--offload] [--offload-dit] [--quantization …] [--compile] [--durations …] [--repeats N]` | Benchmark standard, doar cu modele locale. Iese cu codul 2 dacă lipsesc checkpoint-uri. **Nu descarcă niciodată nimic.** |
| `python -m unittest discover -s synbai -t . -p "*_test.py"` | Testele Synbai (32), fără GPU și fără rețea. |

Toate se rulează din rădăcina proiectului, cu `python_embeded\python.exe` și `PYTHONPATH` setat la rădăcină.

### Protecția anti-download
`AceStepHandler.initialize_service` consideră modelul principal „lipsă” dacă nu există `checkpoints/acestep-5Hz-lm-1.7B` (`acestep/model_downloader.py:299-339`). În acest caz descarcă automat **tot repo-ul `ACE-Step/Ace-Step1.5` (10,1 GB)**, chiar dacă DiT, VAE și text encoder sunt prezente.

`synbai/benchmark/local_models.py` rezolvă asta pe două căi:
- verifică pe disc doar componentele necesare;
- pe durata inițializării, înlocuiește `ensure_main_model`, `ensure_dit_model` și `check_main_model_exists` din `acestep.handler`, apoi le restaurează garantat după.

Codul `acestep` nu e modificat. Problema trebuie rezolvată definitiv în Model Manager (Etapa 4).

## 2. Definiția benchmark-ului standard

| Parametru | Valoare |
|---|---|
| Corpus | `synbai/benchmark/corpus.py`: caption, versuri (EN), BPM 110, G Major și **seed 42**, fixe pentru toate configurațiile |
| Durate | 30, 60 și 120 s, precedate de **un warm-up separat de 10 s** (marcat `warmup: true`) |
| Model | `acestep-v15-turbo`, 8 pași, ODE, batch 1, `use_random_seed=False`, export WAV |
| Măsurători per rulare | timp total (`wall_s`), faze din `time_costs` (LM fază 1/2, encoder, difuzie, timp per pas, offload, decodare VAE), **peak VRAM allocated/reserved** (`torch.cuda.max_memory_*`, resetat per rulare), **peak working set al procesului** (psutil `peak_wset`, cumulativ pe proces), durata audio citită din fișier, RTF |
| Per sesiune | `init_s` (încărcarea modelelor), hardware complet, setările motorului |
| RTF | `wall_s / audio_duration_s`. Mai mic e mai bine; sub 1 înseamnă mai rapid decât timpul real |

Schema JSON e în `synbai/benchmark/schema.py` (`schema_version: 1`).

## 3. Mediu (din `baseline/example_hardware_report.json`)
RTX 5050 Laptop, 7,93 GiB VRAM (6,9 GiB liberi în idle), CC 12.0, `sm_120` prezent în arch list, driver 621.14. Software: torch 2.7.1+cu128, Python 3.11.9 embedded, Windows 10.0.26300, 31,6 GiB RAM. ACE-Step îl încadrează în tier3 (LM recomandat: 0.6B).

Modele locale:
- `acestep-v15-turbo`, `vae`, `Qwen3-Embedding-0.6B`: copiate manual, cu proveniența neverificată prin SHA.
- `acestep-5Hz-lm-0.6B`: revizia `148d8ea0225bdab342ee1ae3a354275ccd60ca80`, cu `model.safetensors` SHA-256 `5d92a608…bc6b82`, **verificat, se potrivește** cu metadatele HF.

## 4. Rezultate reale

Setări comune: BF16 (implicit motor), eager (`compile_model=False`), fără cuantizare, fără flash-attn, `offload_to_cpu=True`, `offload_dit_to_cpu=True` (offload-ul implicit al tier3).

### 4.1 Turbo, fără LM — `baseline/2026-11-30_nolm_offload_eager.json`
Init: **7,57 s**

| Caz | Total (s) | RTF | Peak VRAM alloc / reserved (GiB) | Peak RAM proces (GiB) |
|---|---|---|---|---|
| warm-up 10 s | 27,87 | 2,787 | 4,52 / 4,55 | 8,73 |
| 30 s | 5,68 | 0,189 | 4,69 / 4,74 | 9,10 |
| 60 s | 6,94 | 0,116 | 4,74 / 4,83 | 9,84 |
| 120 s | 10,68 | 0,089 | 4,85 / 5,02 | 10,21 |

Faze la 30 s: difuzie 1,01 s (0,126 s/pas), decodare VAE 1,66 s, **offload 3,11 s**. Offload-ul e cea mai costisitoare fază.

### 4.2 Turbo + LM 0.6B (backend `pt`) — `baseline/2026-11-30_lm06b-pt_offload_eager.json`
Init: **25,17 s** (tokenizer-ul LM singur: ~13 s)

| Caz | Total (s) | RTF | Peak VRAM alloc / reserved (GiB) | Peak RAM proces (GiB) |
|---|---|---|---|---|
| warm-up 10 s | 37,48 | 3,748 | 4,81 / 4,84 | 10,99 |
| 30 s | 22,33 | 0,744 | 5,00 / 5,03 | 11,29 |
| 60 s | 29,46 | 0,491 | 5,05 / 5,12 | 11,29 |
| 120 s | 44,72 | 0,373 | 5,15 / 5,22 | 11,29 |

Faze la 120 s:
- LM: 30,71 s în total (faza 1: 7,44 s, faza 2: 23,28 s)
- DiT: 8,07 s în total (difuzie 2,57 s, offload 5,99 s, decodare VAE 5,46 s)

### 4.3 Turbo fără LM, **fără offload**: eșuat (oprit manual)
Comanda: `python -m synbai.benchmark --out …nooffload….json`, fără `--offload`.
- Toate modelele rămân pe GPU (~7 GB folosiți). Înainte de decodare au rămas doar **0,16 GB VRAM liberi** (log: „Only 0.16 GB free VRAM; auto-enabling CPU VAE decode”).
- Motorul a mutat automat decodarea VAE pe CPU (tiled, chunk 128). Warm-up-ul de 10 s nu s-a terminat în **~24 de minute**, așa că procesul a fost oprit manual.
- Nu există JSON pentru această configurație. Dovada este logul rulării.

## 5. Interpretare (fără concluzii peste date)
- Pe această mașină, cu torch 2.7.1+cu128, **generarea funcționează pe `sm_120`**: rulări reale, audio valid, fără OOM în configurațiile cu offload.
- **Zero CPU offload în BF16 nu e practic** nici măcar fără LM. Rezultatul confirmă estimarea din `AUDIT.md`.
- Offload-ul costă 3–6 s per generare. Ținta Etapelor 3/6 e un *offload minim*: VAE și text encoder pe CPU, DiT pe GPU, sau DiT INT8 pe GPU. Fiecare variantă trebuie măsurată.
- LM 0.6B multiplică timpul de ~4 ori la 120 s. Câștigul de calitate nu e măsurat (Etapa 6, A/B orb).

## 6. Limitări
- O singură rulare per caz. Sistemul nu e izolat (alte aplicații foloseau GPU-ul pentru afișare).
- `peak_process_ram_gib` e vârful cumulativ al procesului, nu per rulare.
- `torch.cuda.max_memory_*` nu include contextul CUDA și memoria altor procese. `nvidia-smi` a arătat ~7 GB folosiți în rularea fără offload.
- Netestate încă: backend `vllm`, `torch.compile`, cuantizarea INT8, durate peste 120 s, CUDA 13.2.
- Modelele turbo/VAE/text encoder copiate manual nu au fost verificate prin SHA.
