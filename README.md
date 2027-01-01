# Synbai Music Studio

Synbai Music Studio is a Windows desktop application for creating music with locally run AI models. Its product layer adds a hardware-aware setup flow, a desktop launcher, model management, and an optional local GGUF engine to the ACE-Step-based generation source.

## What the app includes

- **A desktop workspace:** the launcher hosts the Python/Gradio application and, when its runtime and models are installed, a separate ACE-Step C++ WebUI tab inside the same resizable window. The normal workflow does not need a separate browser window.
- **Two local generation paths:** the Python engine and an optional C++ `ace-server` GGUF path. Model inference runs on the user's computer; initial setup downloads the selected runtime and models after the user chooses to proceed.
- **GGUF mode:** the C++ path loads quantized GGUF models, including the configured Turbo Q8_0 synthesizer and 5 Hz LM Q8_0 model. It runs through the local loopback server and provides generation progress. The current Synbai request adapter is for one text-to-music job at a time and maps caption, lyrics or instrumental input, BPM, duration, key/scale, time signature, seed, and generation settings into the GGUF request.
- **Hardware-aware setup:** detect the machine, recommend a suitable model profile, show downloads, and resume interrupted model downloads. The model manager can verify, repair, import, and remove models, choose a storage folder, and enable offline mode.
- **Music controls:** write or provide lyrics, choose instrumental output, set language and musical metadata, and select generation presets and a seed in the Python workspace.
- **Optional binaural layer:** mix a quiet stereo tone layer after generation. It is off by default and makes no medical or wellness claims.

GGUF mode currently has narrower request support than the Python path: the Synbai adapter does not provide batch generation, source/reference-audio tasks, automatic scoring or lyric timestamps, Adaptive Dual Guidance, or custom CFG intervals. The Python workspace remains available as a separate tab.

## Windows packaging

The project contains a compact Inno Setup bootstrapper and an MSIX package under `packaging/windows/`. After a fresh install starts, each launches the downloader automatically; the full application archive is fetched from GitHub release assets, checked and assembled locally. The GitHub archive is split into files smaller than 2 GiB. Model weights are not included in the installer or application archive. See [`docs/synbai/WINDOWS_INSTALLER_AND_UPDATER.md`](docs/synbai/WINDOWS_INSTALLER_AND_UPDATER.md) and [`docs/synbai/MODEL_MANAGER.md`](docs/synbai/MODEL_MANAGER.md) for the current packaging and model workflow.

Synbai Music Studio is free forever: there is no subscription, usage fee, or paid feature tier. Optional donations do not unlock features. The installer presents [`legal/SYNBAI_EULA.txt`](legal/SYNBAI_EULA.txt); model providers' separate terms still apply to models downloaded by the user.

## Development

The Python engine uses Python 3.11–3.12 and `uv`:

```powershell
uv sync
uv run python -m synbai.app
```

The Windows desktop launcher source is in `packaging/windows/launcher/`. Release preparation, signing, archive validation, and MSIX packaging scripts are in `packaging/windows/`.

## ACE-Step and third-party credits

Synbai Music Studio began from ACE-Step 1.5 source and retains the upstream engine and notices. The Synbai desktop shell, product UI, model setup and management, Windows launcher, update workflow, and GGUF integration are Synbai application work. This repository does not claim ACE-Step, third-party library, or model ownership, and it does not imply endorsement by ACE-Step or StepFun.

- ACE-Step 1.5 source: <https://github.com/ACE-Step/ACE-Step-1.5>
- ACE-Step is used under its MIT license; see [`LICENSE`](LICENSE) and [`docs/synbai/ATTRIBUTION.md`](docs/synbai/ATTRIBUTION.md).
- Model weights have separate terms and are downloaded from their respective providers. See [`docs/synbai/MODEL_LICENSES.md`](docs/synbai/MODEL_LICENSES.md).
- Third-party notices and license inventory: [`docs/synbai/THIRD_PARTY_NOTICES.md`](docs/synbai/THIRD_PARTY_NOTICES.md) and [`docs/synbai/OPEN_SOURCE_LICENSES.md`](docs/synbai/OPEN_SOURCE_LICENSES.md).
