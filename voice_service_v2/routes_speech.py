from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from .auth import require_bearer_token
from .media.encode import (
    AudioEncodeError,
    AudioEncodeUnavailableError,
    AudioEncodeUnsupportedFormatError,
)
from .request_context import record_request_log_context
from .route_helpers import get_request_id, require_model, resolve_voice
from .tts.base import (
    TTSBackendError,
    TTSBackendUnavailableError,
    TTSBackendUnsupportedFormatError,
)


router = APIRouter()


class SpeechRequest(BaseModel):
    model: str
    input: str = Field(min_length=1)
    voice: str | None = None
    response_format: str = "mp3"
    speed: float | None = Field(default=None, gt=0.0, le=4.0)

@router.post("/audio/speech", dependencies=[Depends(require_bearer_token)])
def synthesize_speech(request: Request, payload: SpeechRequest) -> Response:
    require_model(request, payload.model, "tts")
    voice, fell_back = resolve_voice(request, payload.voice)
    record_request_log_context(
        request,
        tts_model=payload.model,
        tts_voice=voice.id,
        tts_backend=request.app.state.tts_backend.backend_name,
        tts_chars=len(payload.input),
        tts_requested_format=payload.response_format,
    )

    try:
        result = request.app.state.tts_backend.synthesize(
            text=payload.input,
            voice_id=voice.id,
            engine_voice_ref=voice.engine_voice_ref,
            response_format=payload.response_format,
            speed=payload.speed,
        )
    except TTSBackendUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except TTSBackendUnsupportedFormatError as exc:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(exc),
        ) from exc
    except TTSBackendError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    try:
        formatted_audio = request.app.state.tts_audio_formatter.format_from_wav(
            audio_bytes=result.audio_bytes,
            response_format=payload.response_format,
        )
    except AudioEncodeUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AudioEncodeUnsupportedFormatError as exc:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(exc),
        ) from exc
    except AudioEncodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    record_request_log_context(
        request,
        tts_audio_bytes=len(formatted_audio.audio_bytes),
        tts_working_audio_bytes=result.metadata.get("audio_bytes"),
        tts_cold_start=result.metadata.get("cold_start"),
        tts_model_load_ms=result.metadata.get("model_load_ms"),
        tts_inference_ms=result.metadata.get("inference_ms"),
        tts_output_format=formatted_audio.response_format,
        tts_speaker_id=result.metadata.get("speaker_id"),
    )
    headers = {
        "X-Voice-Id": voice.id,
        "X-Model-Id": payload.model,
        "X-Request-Id": get_request_id(request),
        "X-Voice-Fallback": "true" if fell_back else "false",
        "X-TTS-Backend": result.backend,
        "X-Response-Format": formatted_audio.response_format,
    }
    return Response(
        content=formatted_audio.audio_bytes,
        media_type=formatted_audio.media_type,
        headers=headers,
    )
