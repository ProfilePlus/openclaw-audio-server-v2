from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


class ConfigError(RuntimeError):
    """Raised when the service configuration is invalid."""


@dataclass(frozen=True)
class ServiceConfig:
    bind_host: str
    bind_port: int
    api_key: str
    default_voice_id: str
    temp_dir: Path
    ffmpeg_binary: str
    stt_target_sample_rate: int
    stt_target_channels: int
    model_registry_path: Path
    voice_registry_path: Path
    stt_backend: str
    stt_warmup_on_startup: bool
    sensevoice_model_name: str
    sensevoice_vad_model_name: str | None
    sensevoice_device: str
    sensevoice_max_single_segment_time_ms: int
    sensevoice_disable_update: bool
    tts_backend: str
    tts_warmup_on_startup: bool
    cosyvoice_model_dir: str
    cosyvoice_device: str
    cosyvoice_helper_python: Path
    cosyvoice_helper_script: Path
    cosyvoice_repo_dir: Path
    cosyvoice_helper_timeout_secs: float
    service_name: str = "openclaw-audio-server-v2"
    service_version: str = "0.1.0-prototype"


def _parse_bind(value: str) -> tuple[str, int]:
    host, sep, port_text = value.rpartition(":")
    if not sep or not host or not port_text:
        raise ConfigError(f"Invalid VOICE_SERVICE_BIND value: {value!r}")
    try:
        port = int(port_text)
    except ValueError as exc:
        raise ConfigError(f"Invalid port in VOICE_SERVICE_BIND: {value!r}") from exc
    if port <= 0 or port > 65535:
        raise ConfigError(f"Port out of range in VOICE_SERVICE_BIND: {value!r}")
    return host, port


def _parse_positive_int(*, value: str, env_name: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigError(f"{env_name} must be an integer") from exc
    if parsed <= 0:
        raise ConfigError(f"{env_name} must be greater than zero")
    return parsed


def _parse_bool(*, value: str, env_name: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{env_name} must be a boolean value")


def load_config() -> ServiceConfig:
    base_dir = Path(__file__).resolve().parent.parent
    bind_host, bind_port = _parse_bind(os.getenv("VOICE_SERVICE_BIND", "0.0.0.0:19090"))
    api_key = os.getenv("VOICE_SERVICE_API_KEY", "dev-openclaw-audio-key").strip()
    if not api_key:
        raise ConfigError("VOICE_SERVICE_API_KEY must not be empty")

    default_voice_id = os.getenv("VOICE_SERVICE_DEFAULT_VOICE_ID", "preset:calm-narrator").strip()
    temp_dir = Path(
        os.getenv(
            "VOICE_SERVICE_TEMP_DIR",
            str(base_dir / ".runtime" / "tmp"),
        )
    )
    ffmpeg_binary = os.getenv("VOICE_SERVICE_FFMPEG_BIN", "ffmpeg").strip() or "ffmpeg"
    stt_target_sample_rate = _parse_positive_int(
        value=os.getenv("VOICE_SERVICE_STT_SAMPLE_RATE", "16000"),
        env_name="VOICE_SERVICE_STT_SAMPLE_RATE",
    )
    stt_target_channels = _parse_positive_int(
        value=os.getenv("VOICE_SERVICE_STT_CHANNELS", "1"),
        env_name="VOICE_SERVICE_STT_CHANNELS",
    )
    stt_backend = os.getenv("VOICE_SERVICE_STT_BACKEND", "stub").strip() or "stub"
    stt_warmup_on_startup = _parse_bool(
        value=os.getenv("VOICE_SERVICE_STT_WARMUP_ON_STARTUP", "0"),
        env_name="VOICE_SERVICE_STT_WARMUP_ON_STARTUP",
    )
    sensevoice_model_name = os.getenv("SENSEVOICE_MODEL_NAME", "iic/SenseVoiceSmall").strip()
    sensevoice_vad_model_name = os.getenv("SENSEVOICE_VAD_MODEL_NAME", "fsmn-vad").strip() or None
    sensevoice_device = os.getenv("SENSEVOICE_DEVICE", "cpu").strip() or "cpu"
    sensevoice_max_single_segment_time_ms = int(
        os.getenv("SENSEVOICE_MAX_SINGLE_SEGMENT_TIME_MS", "30000")
    )
    sensevoice_disable_update = _parse_bool(
        value=os.getenv("SENSEVOICE_DISABLE_UPDATE", "1"),
        env_name="SENSEVOICE_DISABLE_UPDATE",
    )
    tts_backend = os.getenv("VOICE_SERVICE_TTS_BACKEND", "stub").strip() or "stub"
    tts_warmup_on_startup = _parse_bool(
        value=os.getenv("VOICE_SERVICE_TTS_WARMUP_ON_STARTUP", "0"),
        env_name="VOICE_SERVICE_TTS_WARMUP_ON_STARTUP",
    )
    cosyvoice_model_dir = os.getenv("COSYVOICE_MODEL_DIR", "iic/CosyVoice-300M-SFT").strip()
    cosyvoice_device = os.getenv("COSYVOICE_DEVICE", "cpu").strip() or "cpu"
    cosyvoice_helper_python = Path(
        os.getenv(
            "COSYVOICE_HELPER_PYTHON",
            str(base_dir / ".runtime" / "cosyvoice-py310" / "Scripts" / "python.exe"),
        )
    )
    cosyvoice_helper_script = Path(
        os.getenv(
            "COSYVOICE_HELPER_SCRIPT",
            str(base_dir / "scripts" / "cosyvoice_helper.py"),
        )
    )
    cosyvoice_repo_dir = Path(
        os.getenv(
            "COSYVOICE_REPO_DIR",
            str(base_dir / ".runtime" / "vendor" / "CosyVoice"),
        )
    )
    cosyvoice_helper_timeout_secs = float(
        os.getenv("COSYVOICE_HELPER_TIMEOUT_SECS", "600")
    )
    model_registry_path = Path(
        os.getenv(
            "VOICE_SERVICE_MODEL_REGISTRY_PATH",
            str(base_dir / "config" / "models.sample.json"),
        )
    )
    voice_registry_path = Path(
        os.getenv(
            "VOICE_SERVICE_VOICE_REGISTRY_PATH",
            str(base_dir / "config" / "voices.sample.json"),
        )
    )
    temp_dir.mkdir(parents=True, exist_ok=True)

    return ServiceConfig(
        bind_host=bind_host,
        bind_port=bind_port,
        api_key=api_key,
        default_voice_id=default_voice_id,
        temp_dir=temp_dir,
        ffmpeg_binary=ffmpeg_binary,
        stt_target_sample_rate=stt_target_sample_rate,
        stt_target_channels=stt_target_channels,
        model_registry_path=model_registry_path,
        voice_registry_path=voice_registry_path,
        stt_backend=stt_backend,
        stt_warmup_on_startup=stt_warmup_on_startup,
        sensevoice_model_name=sensevoice_model_name,
        sensevoice_vad_model_name=sensevoice_vad_model_name,
        sensevoice_device=sensevoice_device,
        sensevoice_max_single_segment_time_ms=sensevoice_max_single_segment_time_ms,
        sensevoice_disable_update=sensevoice_disable_update,
        tts_backend=tts_backend,
        tts_warmup_on_startup=tts_warmup_on_startup,
        cosyvoice_model_dir=cosyvoice_model_dir,
        cosyvoice_device=cosyvoice_device,
        cosyvoice_helper_python=cosyvoice_helper_python,
        cosyvoice_helper_script=cosyvoice_helper_script,
        cosyvoice_repo_dir=cosyvoice_repo_dir,
        cosyvoice_helper_timeout_secs=cosyvoice_helper_timeout_secs,
    )
