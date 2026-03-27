from __future__ import annotations


class MediaFormatError(RuntimeError):
    """Raised when the requested media format is not supported."""


def normalize_response_format(response_format: str) -> str:
    value = response_format.lower().strip()
    if value in {"wav", "wave"}:
        return "wav"
    if value in {"mp3", "mpeg"}:
        return "mp3"
    if value in {"ogg", "opus", "oga"}:
        return "ogg"
    raise MediaFormatError(
        "Supported response formats are mp3, wav, and ogg"
    )


def media_type_for_response_format(response_format: str) -> str:
    normalized = normalize_response_format(response_format)
    if normalized == "wav":
        return "audio/wav"
    if normalized == "mp3":
        return "audio/mpeg"
    return "audio/ogg"


def file_suffix_for_response_format(response_format: str) -> str:
    normalized = normalize_response_format(response_format)
    if normalized == "wav":
        return ".wav"
    if normalized == "mp3":
        return ".mp3"
    return ".ogg"
