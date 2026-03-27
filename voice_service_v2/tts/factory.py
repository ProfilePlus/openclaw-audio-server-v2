from __future__ import annotations

from .cosyvoice_backend import CosyVoiceTTSBackend
from .stub_backend import StubTTSBackend


def build_tts_backend(config):
    backend_name = config.tts_backend.lower().strip()
    if backend_name == "cosyvoice":
        return CosyVoiceTTSBackend(
            model_dir=config.cosyvoice_model_dir,
            device=config.cosyvoice_device,
            python_executable=config.cosyvoice_helper_python,
            helper_script=config.cosyvoice_helper_script,
            repo_dir=config.cosyvoice_repo_dir,
            helper_timeout_secs=config.cosyvoice_helper_timeout_secs,
            temp_dir=config.temp_dir,
        )
    return StubTTSBackend()
