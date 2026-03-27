from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class TranscriptResult:
    text: str
    language: str
    backend: str
    metadata: dict[str, object] = field(default_factory=dict)


class STTBackendError(RuntimeError):
    """Raised when an STT backend fails while processing a request."""


class STTBackendUnavailableError(STTBackendError):
    """Raised when an STT backend is configured but not available."""


class STTBackend(Protocol):
    backend_name: str

    def is_ready(self) -> bool: ...

    def runtime_status(self) -> dict[str, object]: ...

    def warmup(self) -> dict[str, object]: ...

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
        language: str | None,
        prompt: str | None,
        temperature: float | None,
    ) -> TranscriptResult: ...
