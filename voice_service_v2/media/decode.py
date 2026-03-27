from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from .ffmpeg import FFmpegError, FFmpegRunner, FFmpegUnavailableError
from .tempfiles import temporary_audio_file, temporary_output_file


class AudioDecodeError(RuntimeError):
    """Raised when uploaded audio cannot be decoded into the working format."""


class AudioDecodeUnavailableError(AudioDecodeError):
    """Raised when the audio decode dependency is unavailable."""


@dataclass(frozen=True)
class NormalizedAudio:
    audio_bytes: bytes
    filename: str
    content_type: str
    sample_rate: int
    channels: int


class STTAudioNormalizer:
    def __init__(
        self,
        *,
        ffmpeg_binary: str,
        temp_dir: Path,
        sample_rate: int,
        channels: int,
    ) -> None:
        self._ffmpeg = FFmpegRunner(binary=ffmpeg_binary)
        self._temp_dir = temp_dir
        self._sample_rate = sample_rate
        self._channels = channels

    def is_ready(self) -> bool:
        return self._ffmpeg.is_ready()

    def normalize(
        self,
        *,
        audio_bytes: bytes,
        filename: str | None,
    ) -> NormalizedAudio:
        if not audio_bytes:
            raise AudioDecodeError("Uploaded audio file is empty")

        input_suffix = _guess_input_suffix(filename)
        normalized_filename = _build_normalized_filename(filename)

        try:
            with temporary_audio_file(
                audio_bytes=audio_bytes,
                suffix=input_suffix,
                temp_dir=self._temp_dir,
            ) as input_path:
                with temporary_output_file(
                    suffix=".wav",
                    temp_dir=self._temp_dir,
                ) as output_path:
                    self._ffmpeg.run(
                        args=[
                            "-hide_banner",
                            "-loglevel",
                            "error",
                            "-y",
                            "-i",
                            str(input_path),
                            "-vn",
                            "-sn",
                            "-dn",
                            "-ac",
                            str(self._channels),
                            "-ar",
                            str(self._sample_rate),
                            "-c:a",
                            "pcm_s16le",
                            "-f",
                            "wav",
                            str(output_path),
                        ]
                    )
                    normalized_bytes = output_path.read_bytes()
        except FFmpegUnavailableError as exc:
            raise AudioDecodeUnavailableError(str(exc)) from exc
        except FFmpegError as exc:
            raise AudioDecodeError(str(exc)) from exc

        if not normalized_bytes:
            raise AudioDecodeError("ffmpeg returned an empty normalized audio file")

        return NormalizedAudio(
            audio_bytes=normalized_bytes,
            filename=normalized_filename,
            content_type="audio/wav",
            sample_rate=self._sample_rate,
            channels=self._channels,
        )


def _guess_input_suffix(filename: str | None) -> str:
    suffix = Path(filename or "").suffix.strip().lower()
    if not suffix or not re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
        return ".bin"
    return suffix


def _build_normalized_filename(filename: str | None) -> str:
    stem = Path(filename or "audio").stem.strip()
    cleaned_stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-.")
    if not cleaned_stem:
        cleaned_stem = "audio"
    return f"{cleaned_stem}.wav"
