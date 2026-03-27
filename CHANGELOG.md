# Changelog

## v0.1.0-prototype

Initial standalone release of the host-side OpenClaw audio service.

- Added an OpenAI-shaped FastAPI service for `19090` with bearer auth, model listing, transcription, speech synthesis, and health reporting.
- Added pluggable STT/TTS backends, including SenseVoice STT and a helper-driven CosyVoice TTS path.
- Added shared media normalization and output formatting for `wav`, `mp3`, and `ogg`.
- Added channel-shaped smoke scripts and config validation for Feishu and QQ cutover expectations.
- Added Windows host operation scripts for startup, restart, stop, and scheduled-task persistence.
- Added regression coverage for media normalization, helper-backed TTS, cutover validation, and smoke profile defaults.
