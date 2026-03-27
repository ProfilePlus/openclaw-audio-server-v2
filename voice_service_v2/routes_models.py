from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from .auth import require_bearer_token


router = APIRouter()


@router.get("/v1/models", dependencies=[Depends(require_bearer_token)])
def list_models(request: Request) -> dict:
    data = [
        {
            "id": entry.id,
            "object": "model",
            "owned_by": entry.owned_by,
        }
        for entry in request.app.state.model_registry
    ]
    return {"object": "list", "data": data}
