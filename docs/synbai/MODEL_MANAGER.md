# Synbai Music Studio — Model Manager (Etapa 4)

> Data: 2026-11-30. Codul nou e în `synbai/models/`. `acestep/**` **nu a fost modificat**.
> Testele folosesc un server HF fals (`synbai/models/fakes.py`) și **nu descarcă nimic**.

## 1. Catalog versionat — `synbai/models/catalog.json`
Catalogul e generat din **metadatele** Hugging Face, fără weights, cu `python -m synbai.models.build_catalog`. Diff-ul se revizuiește înainte de commit.

Fiecare intrare conține:
- ID intern, repo, **commit fixat (40 hex)**, subfolder sursă și folder țintă;
- **lista exactă de fișiere**, cu mărime și checksum: SHA-256 pentru LFS, git blob SHA-1 pentru fișierele mici;
- licența, URL-ul și statusul licenței;
- regimul de redistribuire, scopul, VRAM estimat și VRAM minim;
- modelele de bază upstream.

Validarea respinge:
- reviziile nefixate (de exemplu `main`);
- fișierele fără checksum;
- căile cu `..` sau absolute;
- ID-urile duplicate.

| ID | Repo @ commit | Mărime | Licență (status) | VRAM min |
|---|---|---|---|---|
| dit-turbo | ACE-Step/Ace-Step1.5 @ 19671f40 | 4,79 GB | MIT (doar tag HF, fără fișier LICENSE) | 6 GiB |
| vae | ACE-Step/Ace-Step1.5 @ 19671f40 | 0,34 GB | MIT (doar tag) | — |
| text-encoder | ACE-Step/Ace-Step1.5 @ 19671f40 | 1,21 GB | Apache-2.0 (upstream Qwen3-Embedding-0.6B) | — |
| lm-0.6b | ACE-Step/acestep-5Hz-lm-0.6B @ 148d8ea0 | 1,37 GB | MIT (doar tag), bază Qwen3-0.6B | 6 GiB |
| lm-1.7b | ACE-Step/Ace-Step1.5 @ 19671f40 | 3,76 GB | MIT (doar tag), bază Qwen3-1.7B | 12 GiB |
| lm-4b | ACE-Step/acestep-5Hz-lm-4B @ 0a3ec94b | 8,43 GB | MIT (doar tag), bază Qwen3-4B | 20 GiB |
| dit-sft | ACE-Step/acestep-v15-sft @ c410d249 | 4,79 GB | MIT (doar tag) | 16 GiB |
| dit-base | ACE-Step/acestep-v15-base @ e432212f | 4,79 GB | MIT (doar tag) | 16 GiB |

Redistribuirea e marcată `unclear_not_redistributed`. **Synbai nu redistribuie weights.** Utilizatorul le descarcă direct de pe Hugging Face, la revizia fixată.

Fișierele `.py` din folderele de model sunt marcate `engine_managed`, pentru că ACE-Step le rescrie la încărcare (`_sync_model_code_files`). De aceea verificarea cere doar prezența lor.

## 2. Profile de descărcare

| Profil | Modele | Mărime | VRAM min | Pe RTX 5050 (7,93 GiB) |
|---|---|---|---|---|
| **Fast / 8 GB** | dit-turbo, vae, text-encoder, lm-0.6b | 7,71 GB | 6 GiB | **compatibil, preselectat** (confirmat prin benchmark în Etapa 3) |
| Balanced | dit-turbo, vae, text-encoder, lm-1.7b | 10,09 GB | 12 GiB | marcat incompatibil |
| Maximum Quality | dit-turbo, dit-sft, vae, text-encoder, lm-4b | 19,55 GB | 20 GiB | marcat incompatibil |
| Custom / Advanced | orice ID-uri din catalog; VRAM minim = maximul dintre ele | — | — | — |

Preselecția se face **doar** pentru hardware-ul confirmat prin benchmark (`rtx5050_profile.matches`). Orice alt hardware nu primește preselecție.

## 3. Descărcare (`downloader.py`)
- **Pin și fișiere exacte**: `hf_hub_download(repo, file, revision=<commit>)`, fișier cu fișier, doar cele din catalog. Echivalează cu un `allow_patterns` exact. Nu se folosește Git sau Git LFS.
- **Staging**: totul se descarcă în `<root>/.synbai-staging/<id>-<rev>`. Numele diferă de `.staging`, folderul altor installere, care e lăsat neatins.
- **Verificare**: fiecare fișier e verificat față de checksum. Un fișier corupt e șters din staging și ridică `IntegrityError`.
- **Commit**: se face **doar după ce toate fișierele sunt valide**, prin `os.replace` atomic per fișier, pe același volum. Apoi staging-ul e curățat.
- **Resume**:
  - fișierele deja valide în staging sau în folderul final nu se descarcă din nou;
  - un fișier întrerupt continuă prin mecanismul `.incomplete` din huggingface_hub.
- **Retry și backoff**: până la 4 încercări, cu pauze de 2, 4 și 8 s pentru erori de rețea/IO. Erorile HTTP 4xx (autentificare, not found) nu se reîncearcă.
- **Anulare**: un `threading.Event` e verificat între fișiere. Staging-ul rămâne pentru resume. *Limitare: un fișier deja început nu se poate întrerupe la mijloc.*
- **Progres**: callback per fișier, cu `(model, fișier, bytes_done, bytes_total)`.
- **Spațiu pe disc**: verificat înainte de orice fetch, cu o marjă de 512 MiB.

## 4. Licențe și token
- `LicenseLedger` (`licenses_accepted.json`, lângă settings) păstrează doar:
  - ID-ul modelului, repo-ul și revizia;
  - licența, URL-ul și statusul ei;
  - versiunea catalogului și ora UTC a acceptării.
- Fără acceptare, `download` refuză **înainte de orice apel de rețea**. O revizie nouă cere o acceptare nouă.
- **Tokenul HF** vine din sursele huggingface_hub (`HF_TOKEN` sau login-ul HF), e trimis doar către Hugging Face și **nu e scris de Synbai**. Există un test care verifică asta.

## 5. Operații de întreținere (`manager.py`, CLI `python -m synbai.models …`)
| Operație | Comandă CLI |
|---|---|
| Listă catalog | `list` |
| Profile + compatibilitate | `profiles --vram 7.93` |
| Verify (SHA complet) | `verify profile:fast` / `verify lm-0.6b` |
| Acceptare licență | `accept profile:fast` |
| Download / repair (doar fișierele lipsă sau corupte) | `download profile:fast` |
| Ștergere model (doar în interiorul root-ului) | `remove lm-0.6b` |
| Import din folder existent (copiere + verificare; sursa nu e atinsă) | `import-dir lm-0.6b D:\models\acestep-5Hz-lm-0.6B` |
| Import din cache-ul HF (snapshot la revizia fixată) | `import-hf-cache lm-0.6b` |
| Schimbarea locației stocării (mută modelele, salvează setarea) | `set-storage D:\SynbaiModels` |
| Offline mode (blochează descărcarea, verify rămâne activ) | `offline on` |

Setările se află în `%LOCALAPPDATA%\Synbai\settings.json` și conțin doar `models_root` și `offline`. Root-ul implicit e `checkpoints/` din proiect, compatibil cu ACE-Step.

## 6. Verificări reale pe mașina țintă
- `python -m synbai.models verify profile:fast` pe `checkpoints/` (inclusiv modelele copiate manual): **dit-turbo, vae, text-encoder, lm-0.6b: toate OK**. SHA-ul fiecărui fișier se potrivește cu revizia fixată (7,7 GB verificați în ~8 s).
- Fetch real prin `hf_fetch` al unor fișiere mici (`lm-0.6b/config.json`, 1386 B, și `vae/config.json`, 425 B, din subfolder) într-un folder temporar. Rezultatul a fost verificat prin git blob SHA-1, iar staging-ul a fost curățat. **Nu s-au descărcat weights.**
- Teste unittest Synbai: **75/75 trec** (24 noi în `synbai/models/`).

## 7. Ținta de mărime a installerului (măsurat, necomprimat)
| Componentă | Mărime pe disc |
|---|---|
| Runtime `cuda128_compat` (`python_embeded`, din care torch 5,41 GB) | 7,19 GB |
| Runtime `cuda132_blackwell` (`.venv\cu132`, din care torch 2,95 GB) | 3,93 GB |
| Cod `acestep` + `synbai` | ~0,01 GB |
| Modele profil Fast | 7,71 GB (descărcate separat) |

Concluzie:
- Un installer care include runtime-ul CUDA nu poate fi „mic”. Ținta realistă e un **bootstrapper** care descarcă runtime-ul după detectarea hardware-ului, apoi modelele prin Model Manager.
- Mărimea comprimată a pachetului de runtime se măsoară în Etapa 9. Aici nu se promite o cifră.
- Runtime-ul cu132 e cu ~3,3 GB mai mic decât cel cu128 pe disc. E un argument pentru Etapa 9, nu o decizie.

## 8. Limitări / ce rămâne
- ACE-Step încă descarcă automat 10 GB dacă lipsește `acestep-5Hz-lm-1.7B` (Etapa 2). Model Manager-ul nu e încă legat de pornirea motorului. Integrarea (folosirea `block_auto_download` sau verificarea prin catalog) se face în Etapa 5, odată cu UI-ul.
- Progresul e per fișier, nu per byte. Anularea e între fișiere.
- Statusul licențelor ACE-Step rămâne „doar tag HF, fără fișier LICENSE” ⚖️ (vezi `THIRD_PARTY_INVENTORY.md`).
