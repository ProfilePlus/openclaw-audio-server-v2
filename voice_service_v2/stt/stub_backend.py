from __future__ import annotations

import time

from .base import TranscriptResult


class StubSTTBackend:
    backend_name = "stub"

    def is_ready(self) -> bool:
        return True

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": True,
            "warmed": True,
        }

    def warmup(self) -> dict[str, object]:
        return self.runtime_status()

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
        language: str | None,
        prompt: str | None,
        temperature: float | None,
    ) -> TranscriptResult:
        started_at = time.perf_counter()
        text = (
            f"[stub] transcription route reachable; filename={filename or 'unknown'}; "
            f"bytes={len(audio_bytes)}"
        )
        if prompt:
            text += "; prompt_accepted=true"
        if temperature is not None:
            text += "; temperature_accepted=true"
        return TranscriptResult(
            text=text,
            language=language or "zh",
            backend=self.backend_name,
            metadata={
                "inference_ms": round((time.perf_counter() - started_at) * 1000, 2),
                "cold_start": False,
            },
        )
