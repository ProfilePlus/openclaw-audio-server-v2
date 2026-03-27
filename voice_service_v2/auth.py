from __future__ import annotations

from fastapi import HTTPException, Request, status
import secrets


def require_bearer_token(request: Request) -> None:
    header = request.headers.get("Authorization", "").strip()
    prefix = "Bearer "
    if not header.startswith(prefix):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    token = header[len(prefix) :].strip()
    expected = request.app.state.config.api_key
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )
