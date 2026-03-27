from __future__ import annotations

from fastapi import APIRouter, Request


router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict:
    config = request.app.state.config
    stt_runtime = request.app.state.stt_backend.runtime_status()
    tts_runtime = request.app.state.tts_backend.runtime_status()
    return {
        "ok": True,
        "service": config.service_name,
        "version": config.service_version,
        "stt": {
            "primary": "sensevoice-small",
            "fallback": "faster-whisper-small",
            "backend": config.stt_backend,
            "ready": request.app.state.stt_backend.is_ready(),
            "warmed": bool(stt_runtime.get("warmed", False)),
            "runtime": stt_runtime,
        },
        "tts": {
            "primary": "cosyvoice-v3",
            "backend": config.tts_backend,
            "ready": request.app.state.tts_backend.is_ready(),
            "warmed": bool(tts_runtime.get("warmed", False)),
            "runtime": tts_runtime,
        },
        "voices": {
            "default": config.default_voice_id,
            "count": len(request.app.state.voice_registry),
        },
    }
