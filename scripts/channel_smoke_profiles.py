from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChannelSmokeProfile:
    channel: str
    response_format: str
    output_filename: str
    rationale: str


CHANNEL_SMOKE_PROFILES: dict[str, ChannelSmokeProfile] = {
    "feishu": ChannelSmokeProfile(
        channel="feishu",
        response_format="mp3",
        output_filename="feishu-speech-smoke.mp3",
        rationale="Feishu-facing smoke should validate the public default compressed voice payload.",
    ),
    "qqbot": ChannelSmokeProfile(
        channel="qqbot",
        response_format="wav",
        output_filename="qqbot-speech-smoke.wav",
        rationale="QQ-facing smoke should validate the pre-silk working payload that OpenClaw can convert downstream.",
    ),
}


def get_channel_smoke_profile(channel: str) -> ChannelSmokeProfile:
    normalized = channel.strip().lower()
    if normalized not in CHANNEL_SMOKE_PROFILES:
        supported = ", ".join(sorted(CHANNEL_SMOKE_PROFILES))
        raise ValueError(f"Unsupported channel {channel!r}. Supported values: {supported}")
    return CHANNEL_SMOKE_PROFILES[normalized]
