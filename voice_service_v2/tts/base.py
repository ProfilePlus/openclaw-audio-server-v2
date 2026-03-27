from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SynthesisResult:
    audio_bytes: bytes
    media_type: str
    backend: str
    response_format: str
    metadata: dict[str, object]


class TTSBackendError(RuntimeError):
    """Raised when a TTS backend fails while synthesizing speech."""


class TTSBackendUnavailableError(TTSBackendError):
    """Raised when a TTS backend is configured but not available."""


class TTSBackendUnsupportedFormatError(TTSBackendError):
    """Raised when the backend cannot produce the requested response format."""


class TTSBackend(Protocol):
    backend_name: str

    def is_ready(self) -> bool: ...

    def runtime_status(self) -> dict[str, object]: ...

    def warmup(self) -> dict[str, object]: ...

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        engine_voice_ref: str,
        response_format: str,
        speed: float | None,
    ) -> SynthesisResult: ...

    def close(self) -> None: ...
