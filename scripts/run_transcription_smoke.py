from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an in-process transcription smoke test against the local voice service."
    )
    parser.add_argument("audio_file", type=Path, help="Path to an input audio file")
    parser.add_argument("--model", default="sensevoice-small", help="Logical STT model id")
    parser.add_argument("--language", default="zh", help="Language hint for the STT backend")
    parser.add_argument(
        "--backend",
        default=os.getenv("VOICE_SERVICE_STT_BACKEND", "sensevoice"),
        help="Configured STT backend name",
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("VOICE_SERVICE_API_KEY", "dev-openclaw-audio-key"),
        help="Bearer token used by the local app",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    audio_path = args.audio_file.resolve()
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    os.environ["VOICE_SERVICE_STT_BACKEND"] = args.backend
    os.environ["VOICE_SERVICE_API_KEY"] = args.api_key

    from voice_service_v2.main import app as module_app

    app = module_app

    with TestClient(app) as client:
        response = client.post(
            "/audio/transcriptions",
            headers={"Authorization": f"Bearer {args.api_key}"},
            files={"file": (audio_path.name, audio_path.read_bytes(), "audio/mpeg")},
            data={
                "model": args.model,
                "language": args.language,
            },
        )

    print(json.dumps({"status_code": response.status_code, "body": response.json()}, ensure_ascii=False, indent=2))
    return 0 if response.is_success else 1


if __name__ == "__main__":
    raise SystemExit(main())
