from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
import logging

from .config import load_config
from .media.decode import STTAudioNormalizer
from .media.encode import TTSAudioFormatter
from .registry import load_model_registry, load_voice_registry
from .request_context import request_context_middleware
from .routes_health import router as health_router
from .routes_models import router as models_router
from .routes_speech import router as speech_router
from .routes_transcriptions import router as transcriptions_router
from .stt.factory import build_stt_backend
from .tts.factory import build_tts_backend


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

logger = logging.getLogger("voice_service_v2")


def _close_backends(app: FastAPI) -> None:
    for backend_name in ("stt_backend", "tts_backend"):
        backend = getattr(app.state, backend_name, None)
        close = getattr(backend, "close", None)
        if callable(close):
            close()


def create_app() -> FastAPI:
    config = load_config()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            _close_backends(app)

    app = FastAPI(
        title=config.service_name,
        version=config.service_version,
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.model_registry = load_model_registry(config.model_registry_path)
    app.state.voice_registry = load_voice_registry(config.voice_registry_path)
    app.state.stt_audio_normalizer = STTAudioNormalizer(
        ffmpeg_binary=config.ffmpeg_binary,
        temp_dir=config.temp_dir,
        sample_rate=config.stt_target_sample_rate,
        channels=config.stt_target_channels,
    )
    app.state.tts_audio_formatter = TTSAudioFormatter(
        ffmpeg_binary=config.ffmpeg_binary,
        temp_dir=config.temp_dir,
    )
    app.state.stt_backend = build_stt_backend(config)
    if config.stt_warmup_on_startup:
        try:
            warmup_status = app.state.stt_backend.warmup()
            logger.info("STT warmup completed backend=%s status=%s", config.stt_backend, warmup_status)
        except Exception as exc:
            logger.warning("STT warmup failed backend=%s error=%s", config.stt_backend, exc)
    app.state.tts_backend = build_tts_backend(config)
    if config.tts_warmup_on_startup:
        try:
            warmup_status = app.state.tts_backend.warmup()
            logger.info("TTS warmup completed backend=%s status=%s", config.tts_backend, warmup_status)
        except Exception as exc:
            logger.warning("TTS warmup failed backend=%s error=%s", config.tts_backend, exc)
    app.middleware("http")(request_context_middleware)
    app.include_router(health_router)
    app.include_router(models_router)
    app.include_router(transcriptions_router)
    app.include_router(speech_router)

    return app


app = create_app()
