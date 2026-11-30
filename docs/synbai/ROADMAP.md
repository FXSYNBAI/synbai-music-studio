# Synbai Music Studio — Roadmap (Etapa 1)

> Fiecare etapă se oprește pentru verificare înainte de următoarea. Commit, push, release și deploy se fac doar la cerere explicită.
> „Gate” = condiția verificabilă fără de care etapa următoare nu începe.

| Etapă | Obiectiv | Livrabile | Gate de ieșire | Dependențe externe |
|---|---|---|---|---|
| **1. Audit** (curentă) | Audit pe bază de dovezi | `AUDIT.md`, `ARCHITECTURE.md`, `THIRD_PARTY_INVENTORY.md`, `ROADMAP.md` | Aprobarea proprietarului | — |
| **2. Baseline** | Diagnostic hardware (text + JSON, fără PII), smoke tests, schema de benchmark | `synbai/hardware/` (module mici), teste, `BASELINE.md`, raport exemplu | Testele trec. Baseline real rulat pe turbo fără LM (modelele locale există). Rezultate cu LM 0.6B doar după descărcarea aprobată (~1,4 GB, tag `mit`) | Acord pentru download LM 0.6B |
| **3. Profil RTX 5050 / CUDA 13.x** | `cuda128_compat` și `cuda132_blackwell`, cu rollback automat | Profiluri izolate, teste, raport comparativ | Kernel sm_120 real, matmul BF16, torchaudio/torchcodec save, generare deterministă comparabilă cu baseline-ul. Fără OOM | Wheel-uri torch cu132 oficiale. Soluție flash-attn/Triton sau fallback SDPA |
| **4. Model Manager** | Catalog versionat + download sigur | `synbai/models/` (catalog, downloader, verify/repair), mock server în teste | Teste fără rețea. SHA-uri reale din catalog verificate pe fișierele locale | Fixarea reviziilor HF |
| **5. UI + versuri** | Shell Synbai peste motor | UI, lyrics workflow, project/export, preseturi | Teste pentru state, validare versuri, preseturi, anulare, recovery. UI responsiv în timpul generării | Decizia tehnologiei UI |
| **6. Calitate și performanță** | Comparații controlate | Raport benchmark MD + JSON, set A/B orb | ≥ 3 rulări stabile per configurație. Presetul implicit se schimbă doar cu dovezi | Evaluatori umani pentru A/B |
| **7. Licențe și EULA** | Pachet juridic | `THIRD_PARTY_NOTICES.md`, `OPEN_SOURCE_LICENSES.md`, `MODEL_LICENSES.md`, `ATTRIBUTION.md`, `SYNBAI_EULA_DRAFT.md`, About | Review de avocat ⚖️. Licența weights clarificată | Avocat. Răspuns de la ACE-Step |
| **8. Licențiere Shopify + Cloudflare** | Abonamente lunar/anual | Threat model, API contract, Worker + D1 local (miniflare), client de licență | Teste de state machine, idempotency, replay, offline grace. Niciun secret în Git | Conturi Shopify/Cloudflare (doar proprietarul) |
| **9. Installer + updater** | Pipeline de release Windows | Bootstrapper (Inno Setup, conform kitului de listare), manifest semnat, SBOM, checksums | Install/upgrade/repair/uninstall testate pe Windows curat. Semnare în CI | Certificat de semnare (Azure Artifact Signing) |
| **10. Website + release gate** | Lansare pregătită, nepublicată | Site Pages, pagină Softonic, `RELEASE_READINESS.md` | Fiecare criteriu PASS cu dovadă. Verdict GO/NO-GO | Aprobarea proprietarului pentru publicare |

## Riscuri principale (ordonate)
1. **Licența weights** fără fișier LICENSE ⚖️ blochează distribuția comercială (Etapa 7/10). Acțiune: cerere de confirmare scrisă către ACE-Step încă din etapele timpurii. Utilizatorul descarcă weights direct de pe HF, nu de la Synbai.
2. **Lanțul Windows al upgrade-ului CUDA** (flash-attn, triton-windows, torchaudio → torchcodec, torchao) poate face cu132 nefezabil în timp util. Mitigare: profilul cu128 rămâne implicit până trece gate-ul Etapei 3.
3. **Bugetul de 8 GB**: zero offload e imposibil în bf16. Depindem de INT8 sau de offload minim, iar calitatea INT8 trebuie dovedită.
4. **Granița de tier `<= 8 GB`**: laptopurile „8 GB” pot cădea în tier3 sau tier4 în funcție de raportarea driverului. Profilul RTX 5050 trebuie să decidă explicit, nu prin praguri.
5. **Mărimea runtime-ului** (torch CUDA + Python) face „installer mic” posibil doar ca bootstrapper.
6. **Teste pre-existente eșuate** (3 din 291) trebuie urmărite separat. Nu se repară în PR-urile Synbai (scope).

## Decizii cerute proprietarului (nu blochează Etapa 2)
- Acord pentru descărcarea `ACE-Step/acestep-5Hz-lm-0.6B` (~1,4 GB, tag `mit`, bază Qwen3-0.6B Apache-2.0) pentru baseline-ul cu LM.
- Tehnologia UI desktop (Etapa 5): web UI în WebView2 față de Qt.
- Export MP3 în v1 (cere FFmpeg LGPL inclus) sau doar WAV/FLAC.
