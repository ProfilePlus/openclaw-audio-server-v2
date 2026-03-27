from __future__ import annotations

import unittest

from scripts.channel_smoke_profiles import get_channel_smoke_profile


class ChannelSmokeProfileTests(unittest.TestCase):
    def test_feishu_profile_defaults_to_mp3(self) -> None:
        profile = get_channel_smoke_profile("feishu")
        self.assertEqual(profile.response_format, "mp3")
        self.assertTrue(profile.output_filename.endswith(".mp3"))

    def test_qqbot_profile_defaults_to_wav(self) -> None:
        profile = get_channel_smoke_profile("qqbot")
        self.assertEqual(profile.response_format, "wav")
        self.assertTrue(profile.output_filename.endswith(".wav"))

    def test_unknown_channel_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            get_channel_smoke_profile("discord")
