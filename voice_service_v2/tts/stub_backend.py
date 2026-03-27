from __future__ import annotations

from ..media.formats import MediaFormatError, normalize_response_format
from ..media.wav import build_wav_tone
from .base import SynthesisResult, TTSBackendUnsupportedFormatError


class StubTTSBackend:
    backend_name = "stub"

    def is_ready(self) -> bool:
        return True

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": True,
            "warmed": True,
            "helper_started": False,
            "helper_ready": True,
        }

    def warmup(self) -> dict[str, object]:
        return self.runtime_status()

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        engine_voice_ref: str,
        response_format: str,
        speed: float | None,
    ) -> SynthesisResult:
        try:
            normalize_response_format(response_format)
        except MediaFormatError as exc:
            raise TTSBackendUnsupportedFormatError(str(exc)) from exc
        return SynthesisResult(
            audio_bytes=build_wav_tone(),
            media_type="audio/wav",
            backend=self.backend_name,
            response_format="wav",
            metadata={},
        )

    def close(self) -> None:
        return None
