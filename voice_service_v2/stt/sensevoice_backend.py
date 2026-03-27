from __future__ import annotations

from pathlib import Path
import time

from ..media.tempfiles import temporary_audio_file
from .base import TranscriptResult, STTBackendError, STTBackendUnavailableError


class SenseVoiceSTTBackend:
    backend_name = "sensevoice"

    def __init__(
        self,
        *,
        model_name: str,
        vad_model_name: str | None,
        device: str,
        max_single_segment_time_ms: int,
        disable_update: bool,
        temp_dir: Path,
    ) -> None:
        self._model_name = model_name
        self._vad_model_name = vad_model_name
        self._device = device
        self._max_single_segment_time_ms = max_single_segment_time_ms
        self._disable_update = disable_update
        self._temp_dir = temp_dir
        self._model = None
        self._last_model_load_ms: float | None = None
        self._last_inference_ms: float | None = None

    def is_ready(self) -> bool:
        return self._dependency_available()

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": self.is_ready(),
            "warmed": self._model is not None,
            "model_name": self._model_name,
            "device": self._device,
            "last_model_load_ms": self._last_model_load_ms,
            "last_inference_ms": self._last_inference_ms,
        }

    def warmup(self) -> dict[str, object]:
        if not self._dependency_available():
            raise STTBackendUnavailableError(
                "SenseVoice backend requires funasr to be installed"
            )
        self._get_model()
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
        if not self._dependency_available():
            raise STTBackendUnavailableError(
                "SenseVoice backend requires funasr to be installed"
            )
        model, cold_start, model_load_ms = self._get_model()
        suffix = Path(filename or "audio.wav").suffix or ".wav"
        try:
            with temporary_audio_file(
                audio_bytes=audio_bytes,
                suffix=suffix,
                temp_dir=self._temp_dir,
            ) as temp_path:
                inference_started_at = time.perf_counter()
                result = model.generate(
                    input=str(temp_path),
                    cache={},
                    language=language or "auto",
                    use_itn=True,
                    batch_size_s=60,
                    merge_vad=True,
                    merge_length_s=15,
                )
                inference_ms = round((time.perf_counter() - inference_started_at) * 1000, 2)
                self._last_inference_ms = inference_ms
                text = self._postprocess_result(result)
                return TranscriptResult(
                    text=text,
                    language=language or "auto",
                    backend=self.backend_name,
                    metadata={
                        "cold_start": cold_start,
                        "inference_ms": inference_ms,
                        "model_load_ms": model_load_ms,
                    },
                )
        except STTBackendUnavailableError:
            raise
        except Exception as exc:
            raise STTBackendError(f"SenseVoice transcription failed: {exc}") from exc

    def _dependency_available(self) -> bool:
        try:
            import funasr  # noqa: F401
        except Exception:
            return False
        return True

    def _get_model(self):
        if self._model is not None:
            return self._model, False, None
        try:
            from funasr import AutoModel
        except Exception as exc:
            raise STTBackendUnavailableError(
                "Unable to import funasr AutoModel for SenseVoice"
            ) from exc

        started_at = time.perf_counter()
        kwargs = {
            "model": self._model_name,
            "device": self._device,
            "disable_update": self._disable_update,
        }
        if self._vad_model_name:
            kwargs["vad_model"] = self._vad_model_name
            kwargs["vad_kwargs"] = {
                "max_single_segment_time": self._max_single_segment_time_ms
            }
        self._model = AutoModel(**kwargs)
        self._last_model_load_ms = round((time.perf_counter() - started_at) * 1000, 2)
        return self._model, True, self._last_model_load_ms

    def _postprocess_result(self, result) -> str:
        if not result:
            raise STTBackendError("SenseVoice returned an empty result")
        raw_text = str(result[0].get("text", "")).strip()
        if not raw_text:
            raise STTBackendError("SenseVoice result did not contain text")
        try:
            from funasr.utils.postprocess_utils import rich_transcription_postprocess
        except Exception:
            return raw_text
        return str(rich_transcription_postprocess(raw_text)).strip()
