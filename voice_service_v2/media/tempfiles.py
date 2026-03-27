from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import os
import tempfile


@contextmanager
def temporary_audio_file(*, audio_bytes: bytes, suffix: str, temp_dir: Path | None):
    directory = None if temp_dir is None else str(temp_dir)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=directory) as handle:
        handle.write(audio_bytes)
        temp_path = Path(handle.name)
    try:
        yield temp_path
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass


@contextmanager
def temporary_output_file(*, suffix: str, temp_dir: Path | None):
    directory = None if temp_dir is None else str(temp_dir)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=directory) as handle:
        temp_path = Path(handle.name)
    try:
        yield temp_path
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass
