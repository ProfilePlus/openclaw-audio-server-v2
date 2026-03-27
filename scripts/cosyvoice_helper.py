from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
from pathlib import Path


def _configure_paths(repo_dir: Path) -> None:
    sys.path.insert(0, str(repo_dir))
    matcha_dir = repo_dir / "third_party" / "Matcha-TTS"
    if matcha_dir.exists():
        sys.path.insert(0, str(matcha_dir))


def _emit(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Persistent CosyVoice helper for the OpenClaw host audio service."
    )
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--repo-dir", required=True)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    repo_dir = Path(args.repo_dir).resolve()
    _configure_paths(repo_dir)

    try:
        import torch
        import torchaudio
        from cosyvoice.cli.cosyvoice import AutoModel
    except Exception as exc:
        _emit(
            {
                "type": "ready",
                "ok": False,
                "error": f"Failed to import CosyVoice runtime: {exc}",
            }
        )
        return 1

    try:
        load_started_at = time.perf_counter()
        with contextlib.redirect_stdout(sys.stderr):
            model = AutoModel(model_dir=args.model_dir)
        model_load_ms = round((time.perf_counter() - load_started_at) * 1000, 2)
        _emit(
            {
                "type": "ready",
                "ok": True,
                "backend": "cosyvoice",
                "model_dir": args.model_dir,
                "model_load_ms": model_load_ms,
                "sample_rate": getattr(model, "sample_rate", 24000),
                "available_speakers": list(model.list_available_spks()),
            }
        )
    except Exception as exc:
        _emit(
            {
                "type": "ready",
                "ok": False,
                "error": f"Failed to initialize CosyVoice model: {exc}",
            }
        )
        return 1

    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            request = json.loads(raw)
        except json.JSONDecodeError as exc:
            _emit({"ok": False, "error": f"Invalid request JSON: {exc}"})
            continue

        action = request.get("action")
        if action == "shutdown":
            _emit({"ok": True, "action": "shutdown"})
            return 0
        if action != "synthesize":
            _emit({"ok": False, "error": f"Unsupported action: {action}"})
            continue

        output_path = Path(str(request.get("output_path", "")).strip())
        speaker_id = str(request.get("speaker_id", "")).strip()
        text = str(request.get("text", "")).strip()
        speed = request.get("speed")
        try:
            inference_started_at = time.perf_counter()
            chunks = []
            with contextlib.redirect_stdout(sys.stderr):
                generator = model.inference_sft(
                    text,
                    speaker_id,
                    stream=False,
                    speed=1.0 if speed is None else float(speed),
                )
                for item in generator:
                    speech = item.get("tts_speech")
                    if speech is not None:
                        chunks.append(speech)
            if not chunks:
                raise RuntimeError("CosyVoice returned no audio frames")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            merged = chunks[0] if len(chunks) == 1 else torch.cat(chunks, dim=1)
            torchaudio.save(
                str(output_path),
                merged,
                int(getattr(model, "sample_rate", 24000)),
                encoding="PCM_S",
                bits_per_sample=16,
            )
            inference_ms = round((time.perf_counter() - inference_started_at) * 1000, 2)
            _emit(
                {
                    "ok": True,
                    "action": "synthesize",
                    "output_path": str(output_path),
                    "speaker_id": speaker_id,
                    "sample_rate": int(getattr(model, "sample_rate", 24000)),
                    "inference_ms": inference_ms,
                }
            )
        except Exception as exc:
            _emit({"ok": False, "error": f"CosyVoice synthesize failed: {exc}"})

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
