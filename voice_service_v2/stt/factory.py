from __future__ import annotations

from .sensevoice_backend import SenseVoiceSTTBackend
from .stub_backend import StubSTTBackend


def build_stt_backend(config):
    backend_name = config.stt_backend.lower().strip()
    if backend_name == "sensevoice":
        return SenseVoiceSTTBackend(
            model_name=config.sensevoice_model_name,
            vad_model_name=config.sensevoice_vad_model_name,
            device=config.sensevoice_device,
            max_single_segment_time_ms=config.sensevoice_max_single_segment_time_ms,
            disable_update=config.sensevoice_disable_update,
            temp_dir=config.temp_dir,
        )
    return StubSTTBackend()
