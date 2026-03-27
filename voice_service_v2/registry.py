from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json


@dataclass(frozen=True)
class ModelEntry:
    id: str
    kind: str
    owned_by: str
    label: str = ""


@dataclass(frozen=True)
class VoiceEntry:
    id: str
    type: str
    engine: str
    engine_voice_ref: str
    language: str
    enabled: bool
    fallback_voice_id: str | None = None


class RegistryError(RuntimeError):
    """Raised when a registry file is missing or invalid."""


def _load_json(path: Path) -> list[dict]:
    if not path.exists():
        raise RegistryError(f"Registry file not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise RegistryError(f"Registry file must contain a JSON array: {path}")
    return data


def load_model_registry(path: Path) -> list[ModelEntry]:
    items = _load_json(path)
    return [
        ModelEntry(
            id=str(item["id"]),
            kind=str(item["kind"]),
            owned_by=str(item.get("owned_by", "openclaw-audio-server")),
            label=str(item.get("label", "")),
        )
        for item in items
    ]


def load_voice_registry(path: Path) -> list[VoiceEntry]:
    items = _load_json(path)
    return [
        VoiceEntry(
            id=str(item["id"]),
            type=str(item["type"]),
            engine=str(item["engine"]),
            engine_voice_ref=str(item["engine_voice_ref"]),
            language=str(item.get("language", "zh")),
            enabled=bool(item.get("enabled", True)),
            fallback_voice_id=(
                str(item["fallback_voice_id"]) if item.get("fallback_voice_id") else None
            ),
        )
        for item in items
    ]
