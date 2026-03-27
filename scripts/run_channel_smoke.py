from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from channel_smoke_profiles import get_channel_smoke_profile


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a channel-shaped speech smoke test against the local voice service."
    )
    parser.add_argument("channel", choices=["feishu", "qqbot"], help="Target channel profile")
    parser.add_argument(
        "--backend",
        default=os.getenv("VOICE_SERVICE_TTS_BACKEND", "cosyvoice"),
        help="TTS backend name",
    )
    parser.add_argument("--model", default="cosyvoice-v3", help="Logical TTS model id")
    parser.add_argument(
        "--voice",
        default=os.getenv("VOICE_SERVICE_DEFAULT_VOICE_ID", "preset:calm-narrator"),
        help="Logical voice id",
    )
    parser.add_argument(
        "--text",
        default="你好，这里是 OpenClaw 渠道级语音 smoke。",
        help="Text to synthesize",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(".runtime") / "smoke",
        help="Directory to write smoke artifacts into",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    profile = get_channel_smoke_profile(args.channel)
    output_path = (args.output_dir / profile.output_filename).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"channel={profile.channel}")
    print(f"response_format={profile.response_format}")
    print(f"rationale={profile.rationale}")

    from run_speech_smoke import main as run_speech_smoke_main

    original_argv = sys.argv[:]
    try:
        sys.argv = [
            "run_speech_smoke.py",
            "--backend",
            args.backend,
            "--model",
            args.model,
            "--voice",
            args.voice,
            "--text",
            args.text,
            "--response-format",
            profile.response_format,
            "--output",
            str(output_path),
        ]
        return run_speech_smoke_main()
    finally:
        sys.argv = original_argv


if __name__ == "__main__":
    raise SystemExit(main())
