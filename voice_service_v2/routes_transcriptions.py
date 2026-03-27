from __future__ import annotations

import time

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from .auth import require_bearer_token
from .media.decode import AudioDecodeError, AudioDecodeUnavailableError
from .route_helpers import get_request_id, require_model
from .request_context import record_request_log_context
from .stt.base import STTBackendError, STTBackendUnavailableError


router = APIRouter()


@router.post("/audio/transcriptions", dependencies=[Depends(require_bearer_token)])
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    model: str = Form(...),
    language: str | None = Form(default=None),
    prompt: str | None = Form(default=None),
    temperature: float | None = Form(default=None),
) -> dict:
    require_model(request, model, "stt")
    payload = await file.read()

    decode_started_at = time.perf_counter()
    try:
        normalized_audio = request.app.state.stt_audio_normalizer.normalize(
            audio_bytes=payload,
            filename=file.filename,
        )
    except AudioDecodeUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except AudioDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    decode_ms = round((time.perf_counter() - decode_started_at) * 1000, 2)
    record_request_log_context(
        request,
        stt_model=model,
        stt_backend=request.app.state.stt_backend.backend_name,
        upload_bytes=len(payload),
        normalized_bytes=len(normalized_audio.audio_bytes),
        decode_ms=decode_ms,
    )

    try:
        result = request.app.state.stt_backend.transcribe(
            audio_bytes=normalized_audio.audio_bytes,
            filename=normalized_audio.filename,
            language=language,
            prompt=prompt,
            temperature=temperature,
        )
    except STTBackendUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except STTBackendError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    record_request_log_context(
        request,
        text_chars=len(result.text),
        cold_start=result.metadata.get("cold_start"),
        model_load_ms=result.metadata.get("model_load_ms"),
        inference_ms=result.metadata.get("inference_ms"),
    )
    return {
        "text": result.text,
        "language": result.language,
        "backend": result.backend,
        "request_id": get_request_id(request),
    }
