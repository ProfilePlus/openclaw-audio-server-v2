from __future__ import annotations

import argparse
import os
from pathlib import Path
import wave

from fastapi.testclient import TestClient


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an in-process speech smoke test against the local voice service."
    )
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
        default="你好，这里是 OpenClaw 语音服务。",
        help="Text to synthesize",
    )
    parser.add_argument(
        "--response-format",
        default="wav",
        help="Requested output format: mp3, wav, or ogg",
    )
    parser.add_argument("--speed", type=float, default=None, help="Optional synthesis speed")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".runtime") / "smoke" / "speech-smoke.wav",
        help="Output wav path",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    os.environ["VOICE_SERVICE_TTS_BACKEND"] = args.backend

    from voice_service_v2.main import create_app

    app = create_app()
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "model": args.model,
        "input": args.text,
        "voice": args.voice,
        "response_format": args.response_format,
    }
    if args.speed is not None:
        payload["speed"] = args.speed

    with TestClient(app) as client:
        response = client.post(
            "/audio/speech",
            headers={"Authorization": f"Bearer {app.state.config.api_key}"},
            json=payload,
        )

    if response.status_code != 200:
        print(f"Speech smoke failed: HTTP {response.status_code}")
        print(response.text)
        return 1

    output_path.write_bytes(response.content)
    final_format = response.headers.get("X-Response-Format", args.response_format).lower()

    print(f"Speech smoke passed: {output_path}")
    print(f"voice={response.headers.get('X-Voice-Id')} backend={response.headers.get('X-TTS-Backend')} format={final_format}")
    if final_format == "wav":
        with wave.open(str(output_path), "rb") as wav_handle:
            duration_seconds = wav_handle.getnframes() / float(wav_handle.getframerate())
            sample_rate = wav_handle.getframerate()
            channels = wav_handle.getnchannels()
        print(f"bytes={len(response.content)} duration_s={duration_seconds:.2f} sample_rate={sample_rate} channels={channels}")
    else:
        print(f"bytes={len(response.content)} media_type={response.headers.get('content-type')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
