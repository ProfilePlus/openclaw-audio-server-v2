from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ffmpeg import FFmpegError, FFmpegRunner, FFmpegUnavailableError
from .formats import (
    MediaFormatError,
    file_suffix_for_response_format,
    media_type_for_response_format,
    normalize_response_format,
)
from .tempfiles import temporary_audio_file, temporary_output_file


class AudioEncodeError(RuntimeError):
    """Raised when audio encoding cannot complete."""


class AudioEncodeUnavailableError(AudioEncodeError):
    """Raised when the runtime for audio encoding is unavailable."""


class AudioEncodeUnsupportedFormatError(AudioEncodeError):
    """Raised when the requested audio format is unsupported."""


@dataclass(frozen=True)
class EncodedAudio:
    audio_bytes: bytes
    media_type: str
    response_format: str


class TTSAudioFormatter:
    def __init__(
        self,
        *,
        ffmpeg_binary: str,
        temp_dir: Path,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._ffmpeg = FFmpegRunner(binary=ffmpeg_binary, timeout_seconds=timeout_seconds)
        self._temp_dir = temp_dir

    def is_ready(self) -> bool:
        return self._ffmpeg.is_ready()

    def format_from_wav(self, *, audio_bytes: bytes, response_format: str) -> EncodedAudio:
        try:
            normalized = normalize_response_format(response_format)
        except MediaFormatError as exc:
            raise AudioEncodeUnsupportedFormatError(str(exc)) from exc

        if normalized == "wav":
            return EncodedAudio(
                audio_bytes=audio_bytes,
                media_type=media_type_for_response_format(normalized),
                response_format=normalized,
            )

        if not self._ffmpeg.is_ready():
            raise AudioEncodeUnavailableError(
                "ffmpeg is required for non-wav speech output formatting"
            )

        with temporary_audio_file(audio_bytes=audio_bytes, suffix=".wav", temp_dir=self._temp_dir) as input_path:
            with temporary_output_file(
                suffix=file_suffix_for_response_format(normalized),
                temp_dir=self._temp_dir,
            ) as output_path:
                self._ffmpeg.run(args=self._build_ffmpeg_args(input_path=input_path, output_path=output_path, response_format=normalized))
                return EncodedAudio(
                    audio_bytes=output_path.read_bytes(),
                    media_type=media_type_for_response_format(normalized),
                    response_format=normalized,
                )

    def _build_ffmpeg_args(
        self,
        *,
        input_path: Path,
        output_path: Path,
        response_format: str,
    ) -> list[str]:
        if response_format == "mp3":
            codec_args = ["-codec:a", "libmp3lame", "-q:a", "2"]
        elif response_format == "ogg":
            codec_args = ["-codec:a", "libopus", "-b:a", "48k"]
        else:
            raise AudioEncodeUnsupportedFormatError(
                f"Unsupported formatter target: {response_format}"
            )

        return [
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(input_path),
            *codec_args,
            str(output_path),
        ]

    def format_error_from_exception(self, exc: Exception) -> AudioEncodeError:
        if isinstance(exc, AudioEncodeError):
            return exc
        if isinstance(exc, FFmpegUnavailableError):
            return AudioEncodeUnavailableError(str(exc))
        if isinstance(exc, FFmpegError):
            return AudioEncodeError(str(exc))
        return AudioEncodeError(str(exc))
