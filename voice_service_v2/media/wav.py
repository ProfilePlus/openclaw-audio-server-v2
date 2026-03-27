from __future__ import annotations

from pathlib import Path
import io
import math
import struct
import wave


def build_wav_tone(duration_seconds: float = 0.35, sample_rate: int = 24000) -> bytes:
    frame_count = int(duration_seconds * sample_rate)
    amplitude = 12000
    frequency = 660.0
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_handle:
        wav_handle.setnchannels(1)
        wav_handle.setsampwidth(2)
        wav_handle.setframerate(sample_rate)
        for index in range(frame_count):
            sample = int(amplitude * math.sin(2 * math.pi * frequency * (index / sample_rate)))
            wav_handle.writeframesraw(struct.pack("<h", sample))
    return buffer.getvalue()


def save_torchaudio_wav(*, tensor, sample_rate: int, output_path: Path) -> bytes:
    import torchaudio

    torchaudio.save(str(output_path), tensor, sample_rate)
    return output_path.read_bytes()
