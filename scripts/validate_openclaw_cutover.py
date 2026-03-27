from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from typing import Any


DEFAULT_MATRIX_PATH = (
    Path(__file__).resolve().parent.parent / "config" / "openclaw-channel-smoke-matrix.sample.json"
)
MISSING = object()


@dataclass(frozen=True)
class ValidationIssue:
    path: str
    expected: Any
    actual: Any


def load_json_file(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a top-level JSON object")
    return data


def get_nested_value(payload: dict[str, Any], dotted_path: str) -> Any:
    current: Any = payload
    for segment in dotted_path.split("."):
        if not isinstance(current, dict) or segment not in current:
            return MISSING
        current = current[segment]
    return current


def _build_expected_entries(matrix: dict[str, Any]) -> list[tuple[str, Any]]:
    feishu = matrix["channels"]["feishu"]
    qqbot = matrix["channels"]["qqbot"]
    return [
        ("messages.tts.provider", matrix["messages"]["tts"]["provider"]),
        ("messages.tts.openai.baseUrl", matrix["messages"]["tts"]["openai"]["baseUrl"]),
        ("messages.tts.openai.model", matrix["messages"]["tts"]["openai"]["model"]),
        ("messages.tts.openai.voice", matrix["messages"]["tts"]["openai"]["voice"]),
        ("channels.feishu.stt.provider", feishu["stt"]["provider"]),
        ("channels.feishu.stt.model", feishu["stt"]["model"]),
        ("channels.feishu.tts.provider", feishu["tts"]["provider"]),
        ("channels.feishu.tts.model", feishu["tts"]["model"]),
        ("channels.feishu.tts.voice", feishu["tts"]["voice"]),
        ("channels.feishu.voicePolicy.replyMode", feishu["voicePolicy"]["replyMode"]),
        ("channels.feishu.voicePolicy.defaultVoice", feishu["voicePolicy"]["defaultVoice"]),
        (
            "channels.feishu.voicePolicy.allowVoiceByDefault",
            feishu["voicePolicy"]["allowVoiceByDefault"],
        ),
        ("channels.qqbot.stt.provider", qqbot["stt"]["provider"]),
        ("channels.qqbot.stt.model", qqbot["stt"]["model"]),
        ("channels.qqbot.tts.provider", qqbot["tts"]["provider"]),
        ("channels.qqbot.tts.model", qqbot["tts"]["model"]),
        ("channels.qqbot.tts.voice", qqbot["tts"]["voice"]),
        ("channels.qqbot.voicePolicy.replyMode", qqbot["voicePolicy"]["replyMode"]),
        ("channels.qqbot.voicePolicy.defaultVoice", qqbot["voicePolicy"]["defaultVoice"]),
        (
            "channels.qqbot.voicePolicy.allowVoiceByDefault",
            qqbot["voicePolicy"]["allowVoiceByDefault"],
        ),
        (
            "channels.qqbot.audioFormatPolicy.uploadDirectFormats",
            qqbot["audioFormatPolicy"]["uploadDirectFormats"],
        ),
    ]


def validate_openclaw_config(
    config_payload: dict[str, Any],
    matrix_payload: dict[str, Any],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for dotted_path, expected in _build_expected_entries(matrix_payload):
        actual = get_nested_value(config_payload, dotted_path)
        if actual is MISSING or actual != expected:
            issues.append(
                ValidationIssue(
                    path=dotted_path,
                    expected=expected,
                    actual=None if actual is MISSING else actual,
                )
            )
    return issues


def build_minimal_overlay(
    matrix_payload: dict[str, Any],
    *,
    api_key_env_var: str = "OPENCLAW_AUDIO_API_KEY",
) -> dict[str, Any]:
    tts_openai = dict(matrix_payload["messages"]["tts"]["openai"])
    tts_openai["apiKey"] = f"${{{api_key_env_var}}}"
    return {
        "messages": {
            "tts": {
                "provider": matrix_payload["messages"]["tts"]["provider"],
                "openai": tts_openai,
            }
        },
        "channels": {
            "feishu": {
                "stt": dict(matrix_payload["channels"]["feishu"]["stt"]),
                "tts": dict(matrix_payload["channels"]["feishu"]["tts"]),
                "voicePolicy": dict(matrix_payload["channels"]["feishu"]["voicePolicy"]),
            },
            "qqbot": {
                "stt": dict(matrix_payload["channels"]["qqbot"]["stt"]),
                "tts": dict(matrix_payload["channels"]["qqbot"]["tts"]),
                "voicePolicy": dict(matrix_payload["channels"]["qqbot"]["voicePolicy"]),
                "audioFormatPolicy": dict(matrix_payload["channels"]["qqbot"]["audioFormatPolicy"]),
            },
        },
    }


def _format_value(value: Any) -> str:
    if value is None:
        return "<missing>"
    return json.dumps(value, ensure_ascii=False)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a real OpenClaw config JSON against the host 19090 cutover contract."
    )
    parser.add_argument("config_path", type=Path, help="Path to the OpenClaw config JSON file to validate")
    parser.add_argument(
        "--matrix",
        type=Path,
        default=DEFAULT_MATRIX_PATH,
        help="Path to the cutover validation matrix JSON",
    )
    parser.add_argument(
        "--print-overlay",
        action="store_true",
        help="Print the minimal JSON overlay snippet that matches the cutover contract",
    )
    parser.add_argument(
        "--api-key-env",
        default="OPENCLAW_AUDIO_API_KEY",
        help="Environment variable placeholder to use when printing the overlay snippet",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    try:
        config_payload = load_json_file(args.config_path)
        matrix_payload = load_json_file(args.matrix)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error={exc}", file=sys.stderr)
        return 2

    issues = validate_openclaw_config(config_payload, matrix_payload)
    if issues:
        print("status=fail")
        for issue in issues:
            print(
                f"path={issue.path} expected={_format_value(issue.expected)} actual={_format_value(issue.actual)}"
            )
    else:
        print("status=ok")
        print("validated_paths=all")

    feishu_target = matrix_payload["channels"]["feishu"]["validationTarget"]["responseFormat"]
    qqbot_target = matrix_payload["channels"]["qqbot"]["validationTarget"]["responseFormat"]
    print(f"feishu_response_format={feishu_target}")
    print(f"qqbot_response_format={qqbot_target}")

    if args.print_overlay:
        overlay = build_minimal_overlay(matrix_payload, api_key_env_var=args.api_key_env)
        print("overlay_json=")
        print(json.dumps(overlay, ensure_ascii=False, indent=2))

    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
