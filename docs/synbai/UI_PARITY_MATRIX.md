# Synbai Music Studio - matrice de paritate UI

> Data: 2026-11-30. Strategia este reutilizarea directă a interfeței și a
> event handler-elor ACE-Step, nu rescrierea incompletă a celor peste 100 de
> controale. Starea funcțiilor rămâne `IMPLEMENTED, NOT VERIFIED` până la un
> smoke test real cu modelul necesar.

## Decizie de arhitectură

`synbai.ui.full_app.create_full_app()` construiește interfața completă prin
`acestep.ui.gradio.create_gradio_interface()`, cu instanțele originale
`AceStepHandler`, `LLMHandler` și `DatasetHandler`. Brandingul este aplicat
temporar în timpul construcției și nu modifică traducerile sau lansatorul
ACE-Step original.

Această compoziție păstrează traseul existent UI -> events -> handlers pentru
Generation, Results, Dataset și Training. UI-ul minimal din
`synbai/ui/generate_tab.py` rămâne cod intern/fallback și nu mai este produsul
implicit.

## Matrice rezumat

| Grup | Funcții păstrate prin compoziție | Stare |
|---|---|---|
| Create | Simple, Custom, caption/lyrics, metadate, durată, batch, seed | IMPLEMENTED, NOT VERIFIED |
| Edit | Remix/Cover, Repaint, source/reference audio, analiză | IMPLEMENTED, NOT VERIFIED |
| Stems | Extract, Lego, Complete, track selection | IMPLEMENTED, NOT VERIFIED |
| Results | player, batch navigation, save, score, LRC, restore, send-to | IMPLEMENTED, NOT VERIFIED |
| Runtime | modele, LM, PT/vLLM, device, offload, quantization, compile | IMPLEMENTED, NOT VERIFIED |
| LoRA | load/unload/scale, dataset builder, LoRA și LoKr training/export | IMPLEMENTED, NOT VERIFIED |
| Help | tutoriale și ajutor contextual | IMPLEMENTED, NOT VERIFIED |
| API | rutele locale opționale din lansatorul ACE-Step | IMPLEMENTED, NOT VERIFIED |

Inventarul machine-readable complet este în
`synbai/ui/parity_manifest.json`. Nicio intrare nu este declarată `PARITY
VERIFIED` înaintea verificării reale a modelului/backendului corespunzător.

## Limitări deliberate

- Funcțiile dependente de Base/SFT/LoRA nu pot fi validate doar cu Turbo.
- MP3/Opus/AAC depind de buildul FFmpeg și de revizuirea licenței.
- API-ul local este păstrat în lansatorul original; CLI-ul Synbai nu îl expune
  încă drept opțiune implicită.
- Salvarea proiectului Synbai și crash recovery nu sunt funcții originale
  complete și rămân scope separat, fără a bloca paritatea ACE-Step.

## Gate de închidere

Etapa este `PARTIAL PARITY` până când fiecare workflow este rulat cu modelul
compatibil. Existența controlului și wiring-ul original demonstrează păstrarea
suprafeței, nu calitatea rezultatului audio.
