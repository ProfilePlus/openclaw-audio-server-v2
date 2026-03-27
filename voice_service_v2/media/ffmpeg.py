from __future__ import annotations

from pathlib import Path
import shutil
import subprocess


class FFmpegError(RuntimeError):
    """Raised when ffmpeg cannot complete a media operation."""


class FFmpegUnavailableError(FFmpegError):
    """Raised when the ffmpeg binary is not available."""


class FFmpegRunner:
    def __init__(self, *, binary: str, timeout_seconds: float = 30.0) -> None:
        self._binary = binary
        self._timeout_seconds = timeout_seconds

    def is_ready(self) -> bool:
        return self._resolve_binary() is not None

    def run(self, *, args: list[str]) -> subprocess.CompletedProcess[bytes]:
        command = [self._resolve_binary_or_raise(), *args]
        try:
            completed = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=self._timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise FFmpegUnavailableError(
                f"ffmpeg binary is not available: {self._binary}"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise FFmpegError(
                f"ffmpeg timed out after {self._timeout_seconds:.0f}s"
            ) from exc
        except OSError as exc:
            raise FFmpegUnavailableError(
                f"ffmpeg binary could not be executed: {self._binary}"
            ) from exc

        if completed.returncode != 0:
            detail = self._summarize_stderr(completed.stderr)
            raise FFmpegError(f"ffmpeg failed to process audio: {detail}")
        return completed

    def _resolve_binary_or_raise(self) -> str:
        binary = self._resolve_binary()
        if binary is None:
            raise FFmpegUnavailableError(
                f"ffmpeg binary is not available: {self._binary}"
            )
        return binary

    def _resolve_binary(self) -> str | None:
        discovered = shutil.which(self._binary)
        if discovered:
            return discovered
        candidate = Path(self._binary)
        if candidate.exists():
            return str(candidate)
        return None

    def _summarize_stderr(self, stderr: bytes) -> str:
        text = stderr.decode("utf-8", errors="ignore").strip()
        if not text:
            return "unknown ffmpeg error"
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not lines:
            return "unknown ffmpeg error"
        return lines[-1]
