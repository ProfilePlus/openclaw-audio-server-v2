from __future__ import annotations

import io
import logging
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import wave
from unittest.mock import patch

from fastapi.testclient import TestClient

from voice_service_v2.main import create_app
from voice_service_v2.media.decode import STTAudioNormalizer
from voice_service_v2.media.wav import build_wav_tone
from voice_service_v2.stt.base import TranscriptResult
from voice_service_v2.tts.base import SynthesisResult


FIXTURE_DIR = Path(__file__).resolve().parent


def _build_mp3_fixture() -> bytes:
    wav_bytes = build_wav_tone(duration_seconds=0.2, sample_rate=24000)
    with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
        source_path = Path(temp_dir) / "fixture.wav"
        output_path = Path(temp_dir) / "fixture.mp3"
        source_path.write_bytes(wav_bytes)
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source_path),
                str(output_path),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return output_path.read_bytes()


class CapturingSTTBackend:
    backend_name = "capture"

    def __init__(self) -> None:
        self.last_call = None

    def is_ready(self) -> bool:
        return True

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
        language: str | None,
        prompt: str | None,
        temperature: float | None,
    ) -> TranscriptResult:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wav_handle:
            self.last_call = {
                "filename": filename,
                "sample_rate": wav_handle.getframerate(),
                "channels": wav_handle.getnchannels(),
                "sample_width": wav_handle.getsampwidth(),
                "frame_count": wav_handle.getnframes(),
            }
        return TranscriptResult(
            text="normalized",
            language=language or "zh",
            backend=self.backend_name,
        )


class WarmupTrackingSTTBackend:
    backend_name = "warmup-test"

    def __init__(self) -> None:
        self.warmup_called = False

    def is_ready(self) -> bool:
        return True

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": True,
            "warmed": self.warmup_called,
        }

    def warmup(self) -> dict[str, object]:
        self.warmup_called = True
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
        return TranscriptResult(
            text="warmup",
            language=language or "zh",
            backend=self.backend_name,
        )


class WarmupTrackingTTSBackend:
    backend_name = "tts-warmup-test"

    def __init__(self) -> None:
        self.warmup_called = False

    def is_ready(self) -> bool:
        return True

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": True,
            "warmed": self.warmup_called,
        }

    def warmup(self) -> dict[str, object]:
        self.warmup_called = True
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
        return SynthesisResult(
            audio_bytes=build_wav_tone(),
            media_type="audio/wav",
            backend=self.backend_name,
            response_format="wav",
            metadata={"cold_start": not self.warmup_called},
        )

    def close(self) -> None:
        return None


class ClosingTrackingBackend:
    def __init__(self, backend_name: str) -> None:
        self.backend_name = backend_name
        self.close_called = False

    def is_ready(self) -> bool:
        return True

    def runtime_status(self) -> dict[str, object]:
        return {
            "backend": self.backend_name,
            "ready": True,
            "warmed": False,
        }

    def warmup(self) -> dict[str, object]:
        return self.runtime_status()

    def close(self) -> None:
        self.close_called = True

    def transcribe(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
        language: str | None,
        prompt: str | None,
        temperature: float | None,
    ) -> TranscriptResult:
        return TranscriptResult(
            text="closed",
            language=language or "zh",
            backend=self.backend_name,
        )

    def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        engine_voice_ref: str,
        response_format: str,
        speed: float | None,
    ) -> SynthesisResult:
        return SynthesisResult(
            audio_bytes=build_wav_tone(),
            media_type="audio/wav",
            backend=self.backend_name,
            response_format="wav",
            metadata={"cold_start": False},
        )


def _create_test_app(temp_dir: str):
    original_temp_dir = os.environ.get("VOICE_SERVICE_TEMP_DIR")
    os.environ["VOICE_SERVICE_TEMP_DIR"] = temp_dir
    try:
        return create_app()
    finally:
        if original_temp_dir is None:
            os.environ.pop("VOICE_SERVICE_TEMP_DIR", None)
        else:
            os.environ["VOICE_SERVICE_TEMP_DIR"] = original_temp_dir


def _set_env(name: str, value: str | None):
    original = os.environ.get(name)
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value
    return original


def _restore_env(name: str, original: str | None):
    if original is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = original


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required for media pipeline tests")
class MediaPipelineTests(unittest.TestCase):
    def test_stt_audio_normalizer_converts_mp3_to_mono_16khz_wav(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            normalizer = STTAudioNormalizer(
                ffmpeg_binary="ffmpeg",
                temp_dir=Path(temp_dir),
                sample_rate=16000,
                channels=1,
            )

            normalized_audio = normalizer.normalize(
                audio_bytes=_build_mp3_fixture(),
                filename="voice-note.mp3",
            )

        self.assertEqual(normalized_audio.filename, "voice-note.wav")
        self.assertEqual(normalized_audio.content_type, "audio/wav")

        with wave.open(io.BytesIO(normalized_audio.audio_bytes), "rb") as wav_handle:
            self.assertEqual(wav_handle.getframerate(), 16000)
            self.assertEqual(wav_handle.getnchannels(), 1)
            self.assertEqual(wav_handle.getsampwidth(), 2)
            self.assertGreater(wav_handle.getnframes(), 0)

    def test_transcriptions_route_normalizes_before_stt_backend(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)
            capturing_backend = CapturingSTTBackend()
            app.state.stt_backend = capturing_backend

            with TestClient(app) as client:
                response = client.post(
                    "/audio/transcriptions",
                    headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                    files={"file": ("voice-note.mp3", _build_mp3_fixture(), "audio/mpeg")},
                    data={"model": "sensevoice-small"},
                )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["text"], "normalized")
            self.assertIsNotNone(capturing_backend.last_call)
            self.assertEqual(capturing_backend.last_call["filename"], "voice-note.wav")
            self.assertEqual(capturing_backend.last_call["sample_rate"], 16000)
            self.assertEqual(capturing_backend.last_call["channels"], 1)
            self.assertEqual(capturing_backend.last_call["sample_width"], 2)

    def test_transcriptions_route_rejects_invalid_audio_upload(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)

            with TestClient(app) as client:
                response = client.post(
                    "/audio/transcriptions",
                    headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                    files={"file": ("broken.mp3", b"not-a-real-audio-file", "audio/mpeg")},
                    data={"model": "sensevoice-small"},
                )

            self.assertEqual(response.status_code, 422)
            self.assertIn("ffmpeg failed to process audio", response.json()["detail"])

    def test_speech_route_formats_stub_wav_output_to_mp3(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)

            with TestClient(app) as client:
                response = client.post(
                    "/audio/speech",
                    headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                    json={
                        "model": "cosyvoice-v3",
                        "input": "hello from formatter",
                        "voice": "preset:calm-narrator",
                        "response_format": "mp3",
                    },
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-TTS-Backend"], "stub")
        self.assertEqual(response.headers["X-Response-Format"], "mp3")
        self.assertTrue(response.headers["content-type"].startswith("audio/mpeg"))
        self.assertGreater(len(response.content), 0)
        self.assertNotEqual(response.content[:4], b"RIFF")

    def test_speech_route_rejects_unsupported_output_format(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)

            with TestClient(app) as client:
                response = client.post(
                    "/audio/speech",
                    headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                    json={
                        "model": "cosyvoice-v3",
                        "input": "hello from formatter",
                        "voice": "preset:calm-narrator",
                        "response_format": "flac",
                    },
                )

        self.assertEqual(response.status_code, 501)
        self.assertIn("Supported response formats", response.json()["detail"])

    def test_health_reports_stt_runtime_status(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)

            with TestClient(app) as client:
                response = client.get("/health")

            self.assertEqual(response.status_code, 200)
            body = response.json()
            self.assertIn("runtime", body["stt"])
            self.assertEqual(body["stt"]["runtime"]["backend"], "stub")
            self.assertTrue(body["stt"]["warmed"])
            self.assertIn("runtime", body["tts"])
            self.assertEqual(body["tts"]["runtime"]["backend"], "stub")
            self.assertTrue(body["tts"]["warmed"])

    def test_create_app_can_warm_stt_backend_on_startup(self) -> None:
        tracking_backend = WarmupTrackingSTTBackend()
        original_temp_dir = _set_env("VOICE_SERVICE_TEMP_DIR", str(FIXTURE_DIR))
        original_warmup = _set_env("VOICE_SERVICE_STT_WARMUP_ON_STARTUP", "1")
        try:
            with patch("voice_service_v2.main.build_stt_backend", return_value=tracking_backend):
                app = create_app()
        finally:
            _restore_env("VOICE_SERVICE_STT_WARMUP_ON_STARTUP", original_warmup)
            _restore_env("VOICE_SERVICE_TEMP_DIR", original_temp_dir)

        self.assertIs(app.state.stt_backend, tracking_backend)
        self.assertTrue(tracking_backend.warmup_called)

    def test_create_app_can_warm_tts_backend_on_startup(self) -> None:
        tracking_backend = WarmupTrackingTTSBackend()
        original_temp_dir = _set_env("VOICE_SERVICE_TEMP_DIR", str(FIXTURE_DIR))
        original_tts_warmup = _set_env("VOICE_SERVICE_TTS_WARMUP_ON_STARTUP", "1")
        try:
            with patch("voice_service_v2.main.build_tts_backend", return_value=tracking_backend):
                app = create_app()
        finally:
            _restore_env("VOICE_SERVICE_TTS_WARMUP_ON_STARTUP", original_tts_warmup)
            _restore_env("VOICE_SERVICE_TEMP_DIR", original_temp_dir)

        self.assertIs(app.state.tts_backend, tracking_backend)
        self.assertTrue(tracking_backend.warmup_called)

    def test_lifespan_shutdown_closes_backends(self) -> None:
        tracking_stt_backend = ClosingTrackingBackend("stt-close-test")
        tracking_tts_backend = ClosingTrackingBackend("tts-close-test")
        original_temp_dir = _set_env("VOICE_SERVICE_TEMP_DIR", str(FIXTURE_DIR))
        try:
            with patch("voice_service_v2.main.build_stt_backend", return_value=tracking_stt_backend):
                with patch("voice_service_v2.main.build_tts_backend", return_value=tracking_tts_backend):
                    app = create_app()
        finally:
            _restore_env("VOICE_SERVICE_TEMP_DIR", original_temp_dir)

        with TestClient(app):
            pass

        self.assertTrue(tracking_stt_backend.close_called)
        self.assertTrue(tracking_tts_backend.close_called)

    def test_transcriptions_route_logs_timing_context(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            app = _create_test_app(temp_dir)

            with self.assertLogs("voice_service_v2", level="INFO") as captured_logs:
                with TestClient(app) as client:
                    response = client.post(
                        "/audio/transcriptions",
                        headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                        files={"file": ("voice-note.mp3", _build_mp3_fixture(), "audio/mpeg")},
                        data={"model": "sensevoice-small"},
                    )

        self.assertEqual(response.status_code, 200)
        middleware_logs = [line for line in captured_logs.output if "POST /audio/transcriptions" in line]
        self.assertTrue(middleware_logs)
        final_log = middleware_logs[-1]
        self.assertIn("decode_ms=", final_log)
        self.assertIn("inference_ms=", final_log)
        self.assertIn("cold_start=", final_log)
