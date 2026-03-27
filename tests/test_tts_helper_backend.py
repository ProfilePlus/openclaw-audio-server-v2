from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest

from fastapi.testclient import TestClient

from voice_service_v2.main import create_app
from voice_service_v2.tts.cosyvoice_backend import CosyVoiceTTSBackend


FIXTURE_DIR = Path(__file__).resolve().parent


def _write_fake_helper(path: Path) -> None:
    path.write_text(
        textwrap.dedent(
            """
            import argparse
            import json
            import math
            import struct
            import sys
            import wave

            parser = argparse.ArgumentParser()
            parser.add_argument("--model-dir", required=True)
            parser.add_argument("--repo-dir", required=True)
            parser.parse_args()

            def emit(payload):
                sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\\n")
                sys.stdout.flush()

            emit(
                {
                    "type": "ready",
                    "ok": True,
                    "model_load_ms": 12.5,
                    "sample_rate": 24000,
                    "available_speakers": ["中文女", "粤语女"],
                }
            )

            for line in sys.stdin:
                payload = json.loads(line)
                if payload.get("action") == "shutdown":
                    emit({"ok": True})
                    break
                if payload.get("action") != "synthesize":
                    emit({"ok": False, "error": "unsupported action"})
                    continue
                output_path = payload["output_path"]
                sample_rate = 24000
                frame_count = int(0.15 * sample_rate)
                with wave.open(output_path, "wb") as wav_handle:
                    wav_handle.setnchannels(1)
                    wav_handle.setsampwidth(2)
                    wav_handle.setframerate(sample_rate)
                    for index in range(frame_count):
                        sample = int(12000 * math.sin(2 * math.pi * 440.0 * (index / sample_rate)))
                        wav_handle.writeframesraw(struct.pack("<h", sample))
                emit(
                    {
                        "ok": True,
                        "output_path": output_path,
                        "speaker_id": payload["speaker_id"],
                        "sample_rate": sample_rate,
                        "inference_ms": 34.2,
                    }
                )
            """
        ),
        encoding="utf-8",
    )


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


class CosyVoiceHelperBackendTests(unittest.TestCase):
    def test_backend_can_warmup_via_helper_protocol(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            temp_path = Path(temp_dir)
            helper_script = temp_path / "fake_helper.py"
            _write_fake_helper(helper_script)
            backend = CosyVoiceTTSBackend(
                model_dir="fake-model",
                device="cpu",
                python_executable=Path(sys.executable),
                helper_script=helper_script,
                repo_dir=temp_path,
                helper_timeout_secs=5,
                temp_dir=temp_path,
            )
            try:
                status = backend.warmup()
            finally:
                backend.close()

        self.assertTrue(status["ready"])
        self.assertTrue(status["warmed"])
        self.assertTrue(status["helper_ready"])
        self.assertEqual(status["backend"], "cosyvoice")

    def test_backend_can_synthesize_via_helper_protocol(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            temp_path = Path(temp_dir)
            helper_script = temp_path / "fake_helper.py"
            _write_fake_helper(helper_script)
            backend = CosyVoiceTTSBackend(
                model_dir="fake-model",
                device="cpu",
                python_executable=Path(sys.executable),
                helper_script=helper_script,
                repo_dir=temp_path,
                helper_timeout_secs=5,
                temp_dir=temp_path,
            )
            try:
                result = backend.synthesize(
                    text="你好，OpenClaw。",
                    voice_id="preset:calm-narrator",
                    engine_voice_ref="cosyvoice/中文女",
                    response_format="wav",
                    speed=None,
                )
            finally:
                backend.close()

        self.assertEqual(result.backend, "cosyvoice")
        self.assertEqual(result.response_format, "wav")
        self.assertTrue(result.audio_bytes.startswith(b"RIFF"))
        self.assertEqual(result.metadata["speaker_id"], "中文女")
        self.assertEqual(result.metadata["cold_start"], True)
        self.assertEqual(result.metadata["model_load_ms"], 12.5)
        self.assertEqual(result.metadata["inference_ms"], 34.2)

    def test_audio_speech_route_can_use_helper_backed_cosyvoice(self) -> None:
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            temp_path = Path(temp_dir)
            helper_script = temp_path / "fake_helper.py"
            _write_fake_helper(helper_script)
            original_values = {
                "VOICE_SERVICE_TEMP_DIR": _set_env("VOICE_SERVICE_TEMP_DIR", str(temp_path)),
                "VOICE_SERVICE_TTS_BACKEND": _set_env("VOICE_SERVICE_TTS_BACKEND", "cosyvoice"),
                "COSYVOICE_HELPER_PYTHON": _set_env("COSYVOICE_HELPER_PYTHON", sys.executable),
                "COSYVOICE_HELPER_SCRIPT": _set_env("COSYVOICE_HELPER_SCRIPT", str(helper_script)),
                "COSYVOICE_REPO_DIR": _set_env("COSYVOICE_REPO_DIR", str(temp_path)),
                "COSYVOICE_MODEL_DIR": _set_env("COSYVOICE_MODEL_DIR", "fake-model"),
                "COSYVOICE_HELPER_TIMEOUT_SECS": _set_env("COSYVOICE_HELPER_TIMEOUT_SECS", "5"),
            }
            try:
                app = create_app()
            finally:
                for key, value in reversed(list(original_values.items())):
                    _restore_env(key, value)

            with TestClient(app) as client:
                response = client.post(
                    "/audio/speech",
                    headers={"Authorization": "Bearer dev-openclaw-audio-key"},
                    json={
                        "model": "cosyvoice-v3",
                        "input": "你好，这里是语音 smoke。",
                        "voice": "preset:calm-narrator",
                        "response_format": "wav",
                    },
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-TTS-Backend"], "cosyvoice")
        self.assertEqual(response.headers["X-Voice-Id"], "preset:calm-narrator")
        self.assertTrue(response.content.startswith(b"RIFF"))
