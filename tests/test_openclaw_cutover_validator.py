from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from scripts.validate_openclaw_cutover import (
    build_minimal_overlay,
    load_json_file,
    main,
    validate_openclaw_config,
)


FIXTURE_DIR = Path(__file__).resolve().parent
MATRIX_PATH = FIXTURE_DIR.parent / "config" / "openclaw-channel-smoke-matrix.sample.json"


class OpenClawCutoverValidatorTests(unittest.TestCase):
    def test_validate_openclaw_config_accepts_matching_overlay(self) -> None:
        matrix_payload = load_json_file(MATRIX_PATH)
        config_payload = build_minimal_overlay(matrix_payload)

        issues = validate_openclaw_config(config_payload, matrix_payload)

        self.assertEqual(issues, [])

    def test_validate_openclaw_config_reports_mismatches(self) -> None:
        matrix_payload = load_json_file(MATRIX_PATH)
        config_payload = build_minimal_overlay(matrix_payload)
        config_payload["channels"]["feishu"]["tts"]["voice"] = "preset:soft-care"
        del config_payload["channels"]["qqbot"]["audioFormatPolicy"]

        issues = validate_openclaw_config(config_payload, matrix_payload)
        issue_paths = {issue.path for issue in issues}

        self.assertIn("channels.feishu.tts.voice", issue_paths)
        self.assertIn("channels.qqbot.audioFormatPolicy.uploadDirectFormats", issue_paths)

    def test_build_minimal_overlay_keeps_audio_api_key_env_placeholder(self) -> None:
        matrix_payload = load_json_file(MATRIX_PATH)

        overlay = build_minimal_overlay(matrix_payload, api_key_env_var="TEST_AUDIO_KEY")

        self.assertEqual(overlay["messages"]["tts"]["openai"]["apiKey"], "${TEST_AUDIO_KEY}")
        self.assertEqual(
            overlay["channels"]["qqbot"]["audioFormatPolicy"]["uploadDirectFormats"],
            [".silk"],
        )

    def test_cli_returns_zero_for_matching_config(self) -> None:
        matrix_payload = load_json_file(MATRIX_PATH)
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            config_path = Path(temp_dir) / "openclaw.config.json"
            config_path.write_text(
                json.dumps(build_minimal_overlay(matrix_payload), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            result = main([str(config_path)])

        self.assertEqual(result, 0)

    def test_cli_returns_one_for_drifted_config(self) -> None:
        matrix_payload = load_json_file(MATRIX_PATH)
        drifted_payload = build_minimal_overlay(matrix_payload)
        drifted_payload["messages"]["tts"]["openai"]["baseUrl"] = "http://127.0.0.1:19090"
        with tempfile.TemporaryDirectory(dir=FIXTURE_DIR) as temp_dir:
            config_path = Path(temp_dir) / "openclaw.config.json"
            config_path.write_text(
                json.dumps(drifted_payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            result = main([str(config_path)])

        self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
