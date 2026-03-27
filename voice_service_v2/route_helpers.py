from __future__ import annotations

from fastapi import HTTPException, Request, status


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def require_model(request: Request, model_id: str, kind: str):
    for entry in request.app.state.model_registry:
        if entry.id == model_id and entry.kind == kind:
            return entry
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported {kind} model: {model_id}",
    )


def resolve_voice(request: Request, voice_id: str | None):
    registry = {entry.id: entry for entry in request.app.state.voice_registry if entry.enabled}
    if voice_id and voice_id in registry:
        return registry[voice_id], False

    default_voice_id = request.app.state.config.default_voice_id
    default_voice = registry.get(default_voice_id)
    if not default_voice:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No default voice is available",
        )
    return default_voice, True
