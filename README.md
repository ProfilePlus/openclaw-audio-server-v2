# OpenClaw Audio Server V2

Host-side FastAPI voice service for the OpenClaw `19090` boundary.

Current scope:

- freeze the HTTP contract
- keep bearer auth behavior
- expose stable model and voice aliases
- provide pluggable STT and TTS routes for smoke testing
- normalize uploaded audio into STT-friendly mono `16kHz` wav via `ffmpeg`

Still intentionally out of scope:

- real faster-whisper fallback
- clone registry jobs

## Highlights

- OpenAI-shaped HTTP surface for `GET /v1/models`, `POST /audio/transcriptions`, and `POST /audio/speech`
- Stable logical model and voice IDs for VM-side cutover
- `ffmpeg`-backed audio normalization into mono `16kHz` wav for STT
- Optional SenseVoice STT and CosyVoice TTS backends behind the same host contract
- Channel-shaped smoke scripts for Feishu and QQ
- Windows host bring-up, restart, and scheduled-task helpers

## Layout

```text
openclaw-audio-server-v2/
  config/
  scripts/
  tests/
  requirements.txt
  voice_service_v2/
```

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set VOICE_SERVICE_API_KEY=dev-openclaw-audio-key
python -m uvicorn voice_service_v2.main:app --host 0.0.0.0 --port 19090
```

## Environment

- `VOICE_SERVICE_BIND`
- `VOICE_SERVICE_API_KEY`
- `VOICE_SERVICE_DEFAULT_VOICE_ID`
- `VOICE_SERVICE_TEMP_DIR`
- `VOICE_SERVICE_FFMPEG_BIN`
- `VOICE_SERVICE_STT_SAMPLE_RATE`
- `VOICE_SERVICE_STT_CHANNELS`
- `VOICE_SERVICE_MODEL_REGISTRY_PATH`
- `VOICE_SERVICE_VOICE_REGISTRY_PATH`
- `VOICE_SERVICE_STT_BACKEND`
- `VOICE_SERVICE_STT_WARMUP_ON_STARTUP`
- `VOICE_SERVICE_TTS_BACKEND`
- `VOICE_SERVICE_TTS_WARMUP_ON_STARTUP`
- `SENSEVOICE_MODEL_NAME`
- `SENSEVOICE_VAD_MODEL_NAME`
- `SENSEVOICE_DEVICE`
- `SENSEVOICE_DISABLE_UPDATE`
- `COSYVOICE_MODEL_DIR`
- `COSYVOICE_DEVICE`
- `COSYVOICE_HELPER_PYTHON`
- `COSYVOICE_HELPER_SCRIPT`
- `COSYVOICE_REPO_DIR`
- `COSYVOICE_HELPER_TIMEOUT_SECS`

## Smoke Test

```bash
curl http://127.0.0.1:19090/health
curl -H "Authorization: Bearer dev-openclaw-audio-key" http://127.0.0.1:19090/v1/models
```

The default `POST /audio/speech` route still uses the stub backend unless you explicitly set `VOICE_SERVICE_TTS_BACKEND=cosyvoice`.

The prototype now creates a repo-local temp directory for backend media work by default:

- `.runtime/tmp`

The transcription route now decodes uploads through `ffmpeg` and normalizes them to mono `16kHz` PCM wav before handing audio to the STT backend. Decode failures return `422`, while a missing `ffmpeg` runtime returns `503`.

Request logs now also include compact STT timing fields such as `decode_ms`, `model_load_ms`, `inference_ms`, `cold_start`, and byte sizes so cold and warm behavior can be distinguished without changing the public JSON response.

## STT Backends

Default:

- `VOICE_SERVICE_STT_BACKEND=stub`

Optional first real backend:

- `VOICE_SERVICE_STT_BACKEND=sensevoice`

SenseVoice follows the official `funasr.AutoModel` path and expects `funasr` plus the related model dependencies to be installed separately. The prototype keeps this optional so local contract tests can still run without pulling the full speech stack.

The service now defaults `SENSEVOICE_DISABLE_UPDATE=1` so `funasr` skips its remote version check during local and host-side inference startup.

If you want the service to load the STT model during app creation instead of first request, set:

```bash
VOICE_SERVICE_STT_WARMUP_ON_STARTUP=1
```

Optional install helper:

```bash
pip install -r requirements-sensevoice.txt
```

On this Windows host with Python `3.14`, the plain `pip install -r requirements-sensevoice.txt` path currently fails on `editdistance`, which wants local MSVC build tools. The working bootstrap path is:

```powershell
.\scripts\install_sensevoice_runtime.ps1
```

That script installs the actual inference runtime, verifies `from funasr import AutoModel`, and intentionally skips `editdistance` because it is not needed for the current SenseVoice `AutoModel` inference path.

Example in-process smoke check after runtime install:

```powershell
python .\scripts\run_transcription_smoke.py .\sample.mp3 --backend sensevoice --language zh
```

## TTS Backends

Default:

- `VOICE_SERVICE_TTS_BACKEND=stub`

Optional first real backend:

- `VOICE_SERVICE_TTS_BACKEND=cosyvoice`

The CosyVoice route now uses a py310 helper subprocess instead of importing CosyVoice into the main service interpreter. This is the current preferred host path because the vendored CosyVoice runtime and its dependency stack are already proven in the dedicated `.runtime/cosyvoice-py310` environment.

Default helper assumptions:

- `COSYVOICE_MODEL_DIR=iic/CosyVoice-300M-SFT`
- `COSYVOICE_HELPER_PYTHON=.runtime/cosyvoice-py310/Scripts/python.exe`
- `COSYVOICE_REPO_DIR=.runtime/vendor/CosyVoice`

The bundled preset voices now map to real SFT speakers:

- `preset:calm-narrator` -> `中文女`
- `preset:warm-host` -> `粤语女`
- `preset:bright-story` -> `英文女`
- `preset:soft-care` -> `韩语女`

The first `/audio/speech` request will cold-start the helper and load the model. Request logs now include `tts_cold_start`, `tts_model_load_ms`, `tts_inference_ms`, and `tts_audio_bytes` so cold/warm behavior can be compared directly.

If you want the service to start the helper and load the TTS runtime during app creation instead of first speech request, set:

```bash
VOICE_SERVICE_TTS_WARMUP_ON_STARTUP=1
```

The speech route now keeps wav as the internal working format and formats the final response through a shared output layer. Supported `response_format` values are:

- `mp3` (default)
- `wav`
- `ogg`

Example in-process speech smoke check:

```powershell
python .\scripts\run_speech_smoke.py --backend cosyvoice --voice preset:calm-narrator --text "你好，这里是 OpenClaw 语音服务。"
```

Channel-shaped smoke checks:

```powershell
python .\scripts\run_channel_smoke.py feishu --backend cosyvoice
python .\scripts\run_channel_smoke.py qqbot --backend cosyvoice
```

Regression checks:

```powershell
.\scripts\run_tests.ps1
```

The bundled test suite uses `unittest` and runs from the repo-local `.venv`, so you do not need a separate global `pytest` install just to validate this prototype.

Current smoke profile defaults:

- `feishu` -> request `mp3` from `19090`
- `qqbot` -> request `wav` from `19090` and leave downstream `.silk` conversion to OpenClaw

VM cutover references:

- [OPENCLAW_VM_CUTOVER.md](./OPENCLAW_VM_CUTOVER.md)
- [config/host-service.env.sample](./config/host-service.env.sample)
- [config/openclaw-channel-smoke-matrix.sample.json](./config/openclaw-channel-smoke-matrix.sample.json)

If you have a real OpenClaw config JSON from the VM, you can validate it against the cutover contract before patching:

```powershell
python .\scripts\validate_openclaw_cutover.py D:\path\to\openclaw.config.json --print-overlay
```

## Host Runtime Ops

Windows host helper scripts:

- `scripts\run_host_service_v2.ps1`
- `scripts\start_host_service_v2.ps1`
- `scripts\stop_host_service_v2.ps1`
- `scripts\restart_host_service_v2.ps1`
- `scripts\install_host_service_task.ps1`

Minimal durable host setup:

```powershell
$env:OPENCLAW_AUDIO_API_KEY = "your-live-audio-key"
.\scripts\install_host_service_task.ps1
.\scripts\restart_host_service_v2.ps1
```

The scheduled task uses the persisted user-scope `OPENCLAW_AUDIO_API_KEY` / `VOICE_SERVICE_API_KEY` values and relaunches the V2 host service at logon.

## Initial Release

The first standalone release focuses on making the host boundary reproducible and easy to validate:

- stable OpenClaw-facing model and voice aliases
- smoke coverage for host-only STT/TTS and channel-shaped output expectations
- a cutover validator that compares real VM config against the expected `19090` contract
- host operation scripts for start, stop, restart, and Windows scheduled-task persistence

See [CHANGELOG.md](./CHANGELOG.md) for the release summary that matches the first standalone tag.
