# Synbai Music Studio — Benchmark de calitate și performanță (Etapa 6)

> Data: 2026-11-30. Codul `acestep/**` **nu a fost modificat**.
> Cifrele de bază din Etapa 3 au o singură rulare per configurație — Etapa 6 furnizează
> infrastructura pentru ≥ 3 rulări stabile și comparații cu dovezi statistice.
>
> **Etapa 6 nu este declarată completă** până când rulările reale (≥ 3 × 3 configurații)
> și evaluarea umană A/B nu sunt efectuate și consemnate.

## 1. Obiectivul gate-ului

Gate-ul de ieșire din Etapa 6:

> **≥ 3 rulări stabile per configurație.  
> Presetul implicit se schimbă doar cu dovezi.**

### Criterii de schimbare a presetului (toate obligatorii — fail closed)

Implementate în `synbai/benchmark/preset_gate.py::check_preset_gate()`:

| Criteriu | Condiție | Impl. |
|---|---|---|
| **Stabilitate** | Ambele configurații au `RunStats.stable=True` pentru duratele 30/60/120 s (n ≥ 3 **și** CV ≤ 5 %) | `_check_stability` |
| **Viteză** | Configurația candidat câștigă >10 % pe ≥ 2 din 3 durate | `_check_speed` |
| **VRAM** | Peak VRAM candidat ≤ 7,0 GiB | `_check_vram` |
| **A/B uman** | `AB_LISTENING.json` valid, verdict non-"pending", ≥ 60 % preferință candidat sau verdict "equivalent" | `_check_ab` |

**Fiecare criteriu lipsă sau invalid = eșec.** `GateResult.passed=True` numai dacă TOATE sunt `True`.

Nota: `RunStats.stable` necesită **atât** n ≥ 3 **cât și** CV ≤ 5 %. Trei rulări cu varianță mare (1 s, 10 s, 100 s) → CV >> 5 % → `stable=False` → comparația e `inconclusive`, nu `conclusive`.

## 2. Module noi

| Fișier | LOC | Responsabilitate |
|---|---|---|
| `synbai/benchmark/stats.py` | 107 | `aggregate_runs()` → `RunStats` per case_id: mean/std/min/max/cv/stable |
| `synbai/benchmark/compare.py` | 132 | `compare_reports()` → `CaseComparison`: winner, speedup, bandă ±10 %, conclusiv = ambele stable |
| `synbai/benchmark/report_md.py` | 121 | `render_stats_md()`, `render_comparison_md()` → Markdown cu verdict de gate |
| `synbai/benchmark/compare_cmd.py` | 95 | CLI: `python -m synbai.benchmark.compare_cmd a.json b.json` |
| `synbai/benchmark/preset_gate.py` | 154 | Gate complet pentru schimbarea presetului (4 criterii, fail-closed) |
| `docs/synbai/QUALITY_BENCHMARK.md` | — | Metodologie, comenzi, criterii schimbare preset |
| + 4 fișiere `*_test.py` | — | 55 teste noi în Etapa 6 |

**LOC policy:** Toate modulele ≤ 200 (cap). `preset_gate.py` la 154 LOC (target 150, cap 200) —
conține un singur concept: 4 criterii + orchestratorul `check_preset_gate`; o scindare suplimentară
ar dispersa logica de decizie. `generate_tab.py` la 182 LOC (justificare în `ENGINE_AND_UI.md`).

**`synbai/ui/generate_tab.py`** — adăugat suport `gr.Progress`: progres la 5 % (init motor),
15 % (generare), 95 % (finalizare). Gradio detectează automat `progress=gr.Progress()` în signatura
handler-ului `_generate_handler`.

## 3. Cum se rulează benchmark-ul (≥ 3 rulări)

### 3a. Profil offload-min fără LM

```powershell
python_embeded\python.exe -m synbai.benchmark `
    --out baseline\offload_min_nolm.json `
    --offload `
    --repeats 3
```

### 3b. Profil offload-min cu LM 0.6B

```powershell
python_embeded\python.exe -m synbai.benchmark `
    --out baseline\offload_min_lm.json `
    --lm acestep-5Hz-lm-0.6B `
    --offload `
    --repeats 3
```

### 3c. INT8 + compile fără offload (referință viteza maximă)

```powershell
python_embeded\python.exe -m synbai.benchmark `
    --out baseline\int8_compile_nolm.json `
    --quantization int8_weight_only `
    --compile `
    --repeats 3 `
    --save-dir baseline\audio\int8
```

## 4. Compararea a două configurații

```powershell
python_embeded\python.exe -m synbai.benchmark.compare_cmd `
    baseline\offload_min_nolm.json `
    baseline\int8_compile_nolm.json `
    --label-a "offload-min" `
    --label-b "int8-compile" `
    --out docs\synbai\AB_REPORT.md
```

Raportul MD rezultat conține:
- Tabel cu mean/std/min/max/RTF + verdict `stable` per case
- Tabel comparativ cu speedup A/B și winner per durată
- Concluzie: configurația câștigătoare sau "inconclusive"

## 5. Verificarea gate-ului cu codul

```python
from pathlib import Path
import json

from synbai.benchmark.compare_cmd import load_report
from synbai.benchmark.stats import aggregate_runs
from synbai.benchmark.preset_gate import check_preset_gate

report_cur = load_report(Path("baseline/offload_min_nolm.json"))
report_cnd = load_report(Path("baseline/int8_compile_nolm.json"))
stats_cur  = aggregate_runs(report_cur.runs)
stats_cnd  = aggregate_runs(report_cnd.runs)
ab_data    = json.loads(open("baseline/AB_LISTENING.json").read())

result = check_preset_gate(stats_cur, stats_cnd, candidate_vram_max_gib=4.5, ab_data=ab_data)
print(result.passed, result.reason, result.checks)
```

## 6. Setul A/B orb (evaluare umană)

**Workflow propus:**

1. Generați aceeași piesă cu seed fix din ambele configurații și redați-le orbit.
2. Consemnați rezultatele în `baseline/AB_LISTENING.json`:

```json
{
  "seed": 42,
  "caption": "warm indie pop, acoustic guitar...",
  "config_a": "offload-min-bf16",
  "config_b": "int8-compile",
  "candidate_label": "B",
  "evaluators": [
    {"name": "Evaluator1", "preference": "B", "comment": "mai clar"},
    {"name": "Evaluator2", "preference": "A", "comment": "nu sesizez diferenta"}
  ],
  "verdict": ""
}
```

Setați `"verdict": "equivalent"` dacă evaluatorii nu sesizează o diferență calitativă.

## 7. Datele din Etapa 3 (una singură rulare — referință)

Din `CUDA_PROFILES.md`:

| Config | 30 s (s) | 60 s (s) | 120 s (s) | VRAM alloc (GiB) |
|---|---|---|---|---|
| Fără LM — offload complet | 5,68 | 6,94 | 10,68 | 4,85 |
| **Fără LM — offload minim** | 3,58 | 5,38 | **9,42** | 5,78 |
| INT8+compile, fără offload | 2,80 | 4,54 | 8,52 | 4,43 |
| Cu LM 0.6B — offload complet | 22,33 | 29,46 | 44,72 | 5,15 |
| Cu LM 0.6B — offload minim | 15,98 | 23,45 | **52,38** | 6,12 |

Observații notate în Etapa 3:
- Cazul LM 120 s cu offload minim (52,4 s) e **mai lent** decât cu offload complet (44,7 s)
  → necesită re-măsurare cu ≥ 3 rulări pentru a separa varianța de un efect real.
- INT8+compile e cel mai rapid în toate cazurile fără LM, dar calitatea audio diferă
  (corelație 0,937, SNR 8,4 dB față de BF16) → necesită evaluare umană A/B.

## 8. Teste noi în Etapa 6 (total 55 — toate fără GPU)

| Fișier | Teste | Ce acoperă |
|---|---|---|
| `synbai/benchmark/stats_test.py` | 11 | aggregate_runs: excludere warmup/fail, mean/std, stable/unstable, RTF, VRAM, CV |
| `synbai/benchmark/compare_test.py` | 8 | compare_stats: B faster, A faster, tie, inconclusive, labels, summary; **regresie n=3+CV>5%** |
| `synbai/benchmark/report_md_test.py` | 8 | render_stats_table, render_stats_md (gate/no-gate/**empty→NOT met**), render_comparison_md |
| `synbai/benchmark/preset_gate_test.py` | 18 | Fiecare criteriu (stabilitate/viteză/VRAM/AB) + date lipsă/invalide + checks map |
| `synbai/app_test.py` (noi) | 6 | Gradio progress: init-phase, generate-phase, final 100%, eroare, progress=None, eroare→no-generate |

**Teste pe ambele runtime-uri:**
```
171/171 OK — cu128 (8,3 s)
171/171 OK — cu132 (9,5 s)
```

## 9. Starea presetului implicit

**Standard (60 s, LM 0.6B, BF16 eager, offload minim)** rămâne presetul implicit.

Nu există dovezi complete (rulările reale ≥ 3 × 3 configurații și evaluarea umană A/B
nu au fost efectuate). `check_preset_gate()` ar returna `passed=False` pe orice date lipsă.

## 10. Limitări și ce rămâne manual

1. **Rulările reale ≥ 3 × 3 configurații** — cer GPU și modele locale; comenzile sunt la §3.
2. **Re-măsurarea LM 120 s cu offload-min** — o singură rulare în Etapa 3 (52,4 s vs 44,7 s), neconcluzivă.
3. **Evaluarea A/B umană** — înregistrată în `baseline/AB_LISTENING.json`; infrastructura e gata (§5-6).
4. **Nicio modificare a presetului** fără dovezi complete validate de `check_preset_gate()`.
