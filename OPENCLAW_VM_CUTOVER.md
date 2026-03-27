# OpenClaw VM Cutover

This file turns the current host `19090` prototype state into a practical VM-side cutover checklist for OpenClaw.

## What Is Stable Now

- Host speech endpoint stays on `http://192.168.126.1:19090`
- Stable model IDs:
  - `sensevoice-small`
  - `faster-whisper-small`
  - `cosyvoice-v3`
- Stable logical voice IDs:
  - `preset:calm-narrator`
  - `preset:warm-host`
  - `preset:bright-story`
  - `preset:soft-care`
- TTS public response formats:
  - `mp3`
  - `wav`
  - `ogg`
- Optional low-first-reply host setting:
  - `VOICE_SERVICE_TTS_WARMUP_ON_STARTUP=1`

## Channel Defaults To Carry Into OpenClaw

- Feishu validation target: request `mp3`
- QQ validation target: request `wav`, then let OpenClaw keep handling downstream `.silk` conversion or upload policy

These defaults intentionally preserve the existing architecture boundary:

- `19090` is responsible for speech generation and format conversion up to `mp3/wav/ogg`
- OpenClaw channel adapters remain responsible for channel-native upload quirks such as QQ `.silk`

## Minimal VM Config Targets

Use the sample matrix in [openclaw-channel-smoke-matrix.sample.json](D:\AI\CodeX\Codex-Manager\tools\openclaw-audio-server-v2\config\openclaw-channel-smoke-matrix.sample.json) as the validation reference.

If you already have the real OpenClaw config JSON exported from the VM, validate it directly before patching by running:

```powershell
python .\scripts\validate_openclaw_cutover.py D:\path\to\openclaw.config.json --print-overlay
```

The validator checks the current host `19090` contract for:

- `messages.tts.openai.baseUrl`, `model`, and `voice`
- Feishu `stt`, `tts`, and `voicePolicy` defaults
- QQ `stt`, `tts`, `voicePolicy`, and `.silk` upload boundary

If the config drifts from the expected cutover shape, the CLI prints the exact dotted paths to patch plus a minimal merge-ready overlay snippet.

At minimum, make sure the live OpenClaw config matches these logical values:

- `messages.tts.provider = "openai"`
- `messages.tts.openai.baseUrl = "http://192.168.126.1:19090"`
- `messages.tts.openai.model = "cosyvoice-v3"`
- `messages.tts.openai.voice = "preset:calm-narrator"`
- `channels.feishu.stt.model = "sensevoice-small"`
- `channels.feishu.tts.model = "cosyvoice-v3"`
- `channels.feishu.tts.voice = "preset:calm-narrator"`
- `channels.qqbot.stt.model = "sensevoice-small"`
- `channels.qqbot.tts.model = "cosyvoice-v3"`
- `channels.qqbot.tts.voice = "preset:calm-narrator"`
- `channels.qqbot.audioFormatPolicy.uploadDirectFormats = [".silk"]`

## Host-Side Bringup

1. Apply the sample env from [host-service.env.sample](D:\AI\CodeX\Codex-Manager\tools\openclaw-audio-server-v2\config\host-service.env.sample) or merge the same keys into your real host startup method.
2. Start the host service on `19090`.
3. Verify:
   - `GET /health`
   - `GET /v1/models`
   - `POST /audio/transcriptions`
   - `POST /audio/speech`

If the host currently runs the service manually, the repo now also includes a Windows persistence path:

```powershell
$env:OPENCLAW_AUDIO_API_KEY = "your-live-audio-key"
.\scripts\install_host_service_task.ps1
.\scripts\restart_host_service_v2.ps1
```

That creates a logon-triggered scheduled task which relaunches `tools/openclaw-audio-server-v2` on `19090` with the same V2 settings used by the current cutover.

## Pre-Cutover Smoke

Run these from the host prototype directory:

```powershell
python .\scripts\run_channel_smoke.py feishu --backend cosyvoice
python .\scripts\run_channel_smoke.py qqbot --backend cosyvoice
```

Expected artifacts:

- Feishu: [feishu-speech-smoke.mp3](D:\AI\CodeX\Codex-Manager\tools\openclaw-audio-server-v2\.runtime\smoke\feishu-speech-smoke.mp3)
- QQ: [qqbot-speech-smoke.wav](D:\AI\CodeX\Codex-Manager\tools\openclaw-audio-server-v2\.runtime\smoke\qqbot-speech-smoke.wav)

## VM Cutover Steps

1. Keep `OPENCLAW_AUDIO_API_KEY` injected from environment.
2. Patch only logical model and voice IDs in OpenClaw config.
3. Run `openclaw config validate`.
4. Trigger one Feishu voice-in -> voice-out path and confirm the reply is using the `mp3` path cleanly.
5. Trigger one QQ voice-in -> voice-out path and confirm the reply still completes through OpenClaw's downstream `.silk` handling.

## Rollback Rule

If the new host service is reachable but reply audio is unstable:

- keep the same `19090` base URL
- keep the same logical model and voice IDs in OpenClaw
- roll back only host-side internals or warmup settings first

Avoid repeatedly changing VM-side config during rollback. The host service should absorb most reversions behind the same contract.
