# OpenClaw Audio Server V2 v0.1.0-prototype

Initial standalone release of the host-side OpenClaw audio service for the `19090` boundary.

## Highlights

- Added an OpenAI-shaped FastAPI service with `GET /health`, `GET /v1/models`, `POST /audio/transcriptions`, and `POST /audio/speech`.
- Added stable logical model and voice IDs for OpenClaw VM cutover:
  - `sensevoice-small`
  - `faster-whisper-small`
  - `cosyvoice-v3`
  - `preset:calm-narrator`
  - `preset:warm-host`
  - `preset:bright-story`
  - `preset:soft-care`
- Added `ffmpeg`-backed input normalization to mono `16kHz` wav for STT.
- Added optional SenseVoice STT and helper-driven CosyVoice TTS backends behind the same host contract.
- Added shared output formatting for `mp3`, `wav`, and `ogg`.
- Added Feishu and QQ channel-shaped smoke scripts and cutover validation tooling.
- Added Windows host operation scripts for start, stop, restart, and scheduled-task persistence.

## Included Docs

- `README.md` for setup, smoke checks, and host runtime operations
- `OPENCLAW_VM_CUTOVER.md` for VM-side cutover and rollback guidance
- `CHANGELOG.md` for release summary

## Validation

- `21` regression tests passed via `unittest`
- Feishu smoke path validated as `mp3`
- QQ smoke path validated as `wav` before downstream `.silk` conversion
- Real VM config snapshots were checked against the cutover validator

## Known Gaps

- `faster-whisper` fallback is not implemented yet
- clone registry jobs are still out of scope
- CosyVoice runtime bootstrap is still environment-dependent and expects the helper runtime to be prepared on the host
