from __future__ import annotations

from pathlib import Path
import json
import os
import queue
import subprocess
import threading

from ..media.formats import MediaFormatError, normalize_response_format
from ..media.tempfiles import temporary_output_file
from .base import (
    SynthesisResult,
    TTSBackendError,
    TTSBackendUnavailableError,
    TTSBackendUnsupportedFormatError,
)


class CosyVoiceTTSBackend:
    backend_name = "cosyvoice"

    def __init__(
        self,
        *,
        model_dir: str,
        device: str,
        python_executable: Path,
        helper_script: Path,
        repo_dir: Path,
        helper_timeout_secs: float,
        temp_dir: Path,
    ) -> None:
        self._model_dir = model_dir
        self._device = device
        self._python_executable = Path(python_executable)
        self._helper_script = Path(helper_script)
        self._repo_dir = Path(repo_dir)
        self._helper_timeout_secs = helper_timeout_secs
        self._temp_dir = temp_dir
        self._worker: subprocess.Popen[str] | None = None
        self._worker_lock = threading.Lock()
        self._worker_stdout_queue: queue.Queue[str] | None = None
        self._worker_stdout_thread: threading.Thread | None = None
        self._worker_stderr_handle = None
        self._helper_ready = False
        self._warmed = False
        self._sample_rate: int | None = None
        self._available_speakers: list[str] = []
        self._helper_model_load_ms: float | None = None
        self._stderr_log_path = self._temp_dir / "cosyvoice-helper.log"

    def is_ready(self) -> bool:
        return (
            self._python_executable.exists()
            and self._helper_script.exists()
            and self._repo_dir.exists()
        )

    def runtime_status(self) -> dict[str, object]:
        worker_started = self._worker is not None and self._worker.poll() is None
        return {
            "backend": self.backend_name,
            "ready": self.is_ready(),
            "warmed": self._warmed,
            "device": self._device,
            "helper_python": str(self._python_executable),
            "helper_script": str(self._helper_script),
            "helper_started": worker_started,
            "helper_ready": self._helper_ready,
            "model_dir": self._model_dir,
            "model_load_ms": self._helper_model_load_ms,
            "sample_rate": self._sample_rate,
            "available_speakers": self._available_speakers,
            "stderr_log_path": str(self._stderr_log_path),
        }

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
        if not self.is_ready():
            raise TTSBackendUnavailableError(
                "CosyVoice helper runtime is not ready; verify py310 helper paths and vendored repo"
            )

        speaker_id = engine_voice_ref.rsplit("/", 1)[-1]
        with self._worker_lock:
            cold_start = self._worker is None or self._worker.poll() is not None
            response = self._run_synthesis_locked(
                text=text,
                speaker_id=speaker_id,
                speed=speed,
            )
            audio_bytes = response["audio_bytes"]

        return SynthesisResult(
            audio_bytes=audio_bytes,
            media_type="audio/wav",
            backend=self.backend_name,
            response_format="wav",
            metadata={
                "voice_id": voice_id,
                "speaker_id": speaker_id,
                "cold_start": cold_start,
                "model_load_ms": self._helper_model_load_ms if cold_start else None,
                "inference_ms": response.get("inference_ms"),
                "audio_bytes": len(audio_bytes),
            },
        )

    def warmup(self) -> dict[str, object]:
        if not self.is_ready():
            raise TTSBackendUnavailableError(
                "CosyVoice helper runtime is not ready; verify py310 helper paths and vendored repo"
            )
        with self._worker_lock:
            self._ensure_worker_locked()
            self._warmed = True
            return self.runtime_status()

    def close(self) -> None:
        with self._worker_lock:
            self._shutdown_worker_locked()

    def _run_synthesis_locked(
        self,
        *,
        text: str,
        speaker_id: str,
        speed: float | None,
    ) -> dict[str, object]:
        self._ensure_worker_locked()
        payload = {
            "action": "synthesize",
            "text": text,
            "speaker_id": speaker_id,
            "speed": speed,
        }
        try:
            response = self._send_request_locked(payload)
        except Exception:
            self._restart_worker_locked()
            response = self._send_request_locked(payload)
        return response

    def _ensure_worker_locked(self) -> None:
        if self._worker is not None and self._worker.poll() is None and self._helper_ready:
            return
        self._start_worker_locked()

    def _restart_worker_locked(self) -> None:
        self._shutdown_worker_locked()
        self._start_worker_locked()

    def _start_worker_locked(self) -> None:
        self._shutdown_worker_locked()
        self._temp_dir.mkdir(parents=True, exist_ok=True)
        self._stderr_log_path.parent.mkdir(parents=True, exist_ok=True)
        self._worker_stderr_handle = self._stderr_log_path.open("a", encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        self._worker = subprocess.Popen(
            [
                str(self._python_executable),
                str(self._helper_script),
                "--model-dir",
                self._model_dir,
                "--repo-dir",
                str(self._repo_dir),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._worker_stderr_handle,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env=env,
            cwd=str(self._repo_dir),
        )
        self._worker_stdout_queue = queue.Queue()
        self._worker_stdout_thread = threading.Thread(
            target=_read_stdout_lines,
            args=(self._worker.stdout, self._worker_stdout_queue),
            daemon=True,
        )
        self._worker_stdout_thread.start()
        ready = self._read_response_locked()
        if ready.get("type") != "ready" or not ready.get("ok"):
            raise TTSBackendUnavailableError(
                f"CosyVoice helper failed to start: {ready.get('error', 'unknown error')}"
            )
        self._helper_ready = True
        self._warmed = True
        self._sample_rate = int(ready.get("sample_rate", 24000))
        self._available_speakers = list(ready.get("available_speakers", []))
        self._helper_model_load_ms = _coerce_float(ready.get("model_load_ms"))

    def _send_request_locked(self, payload: dict[str, object]) -> dict[str, object]:
        if self._worker is None or self._worker.stdin is None:
            raise TTSBackendUnavailableError("CosyVoice helper stdin is not available")
        with temporary_output_file(suffix=".wav", temp_dir=self._temp_dir) as temp_path:
            payload["output_path"] = str(temp_path)
            self._worker.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._worker.stdin.flush()
            response = self._read_response_locked()
            if not response.get("ok"):
                raise TTSBackendError(
                    f"{response.get('error', 'CosyVoice helper request failed')}. {self._tail_stderr()}"
                )
            if not temp_path.exists():
                raise TTSBackendError(
                    "CosyVoice helper reported success but produced no wav output"
                )
            response["audio_bytes"] = temp_path.read_bytes()
            return response

    def _read_response_locked(self) -> dict[str, object]:
        if self._worker_stdout_queue is None:
            raise TTSBackendUnavailableError("CosyVoice helper stdout is not available")
        try:
            line = self._worker_stdout_queue.get(timeout=self._helper_timeout_secs)
        except queue.Empty as exc:
            raise TTSBackendUnavailableError(
                f"CosyVoice helper timed out after {self._helper_timeout_secs}s. {self._tail_stderr()}"
            ) from exc
        if not line:
            raise TTSBackendUnavailableError(
                f"CosyVoice helper exited unexpectedly. {self._tail_stderr()}"
            )
        try:
            return json.loads(line)
        except json.JSONDecodeError as exc:
            raise TTSBackendError(
                f"CosyVoice helper returned invalid JSON: {line!r}"
            ) from exc

    def _shutdown_worker_locked(self) -> None:
        self._helper_ready = False
        self._warmed = False
        self._available_speakers = []
        self._sample_rate = None
        self._helper_model_load_ms = None
        worker = self._worker
        if worker is not None and worker.poll() is None and worker.stdin is not None:
            try:
                worker.stdin.write(json.dumps({"action": "shutdown"}) + "\n")
                worker.stdin.flush()
            except Exception:
                pass
            try:
                worker.wait(timeout=5)
            except subprocess.TimeoutExpired:
                worker.terminate()
                try:
                    worker.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait(timeout=5)
        if worker is not None:
            if worker.stdout is not None:
                worker.stdout.close()
            if worker.stdin is not None:
                worker.stdin.close()
        if self._worker_stderr_handle is not None:
            self._worker_stderr_handle.close()
        self._worker = None
        self._worker_stdout_queue = None
        self._worker_stdout_thread = None
        self._worker_stderr_handle = None

    def _tail_stderr(self, max_lines: int = 8) -> str:
        if not self._stderr_log_path.exists():
            return "No helper stderr log available."
        try:
            lines = self._stderr_log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return "Unable to read helper stderr log."
        tail = lines[-max_lines:]
        if not tail:
            return "Helper stderr log is empty."
        return "Helper stderr tail: " + " | ".join(tail)


def _read_stdout_lines(stream, output_queue: queue.Queue[str]) -> None:
    try:
        for line in stream:
            output_queue.put(line.strip())
    finally:
        output_queue.put("")


def _coerce_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
