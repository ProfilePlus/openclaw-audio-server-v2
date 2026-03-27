from __future__ import annotations

from fastapi import Request
import logging
import time
import uuid


logger = logging.getLogger("voice_service_v2")


def record_request_log_context(request: Request, **fields: object) -> None:
    current = getattr(request.state, "log_context", None)
    if current is None:
        current = {}
        request.state.log_context = current
    for key, value in fields.items():
        if value is not None:
            current[key] = value


async def request_context_middleware(request: Request, call_next):
    request_id = uuid.uuid4().hex
    request.state.request_id = request_id
    started_at = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started_at) * 1000
    response.headers["X-Request-Id"] = request_id
    log_context = getattr(request.state, "log_context", {})
    extra_context = " ".join(
        f"{key}={value}" for key, value in sorted(log_context.items())
    )
    logger.info(
        "%s %s -> %s %.2fms request_id=%s%s",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        request_id,
        f" {extra_context}" if extra_context else "",
    )
    return response
