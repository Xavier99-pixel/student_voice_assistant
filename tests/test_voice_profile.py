from pathlib import Path
import errno
import tempfile
import unittest
from unittest.mock import patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from os_adapter import normalize_name, resolve_macos_app
from voice_profile import (
    VoiceProfile,
    delete_voice_profile,
    load_voice_profile,
    profile_exists,
    save_voice_profile,
)


class OsAdapterTests(unittest.TestCase):
    def test_normalize_name_removes_polite_noise(self):
        self.assertEqual(normalize_name("Please open my Chrome app"), "open chrome")

    def test_chrome_alias_resolves_to_google_chrome(self):
        self.assertEqual(resolve_macos_app("chrome"), "Google Chrome")


class VoiceProfileStorageTests(unittest.TestCase):
    def test_save_load_and_delete_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {"voice_profile_path": "voice_profile.json"}
            profile = VoiceProfile(
                version=1,
                created_at="2026-07-13T10:00:00",
                updated_at="2026-07-13T10:00:00",
                student_name="Student",
                microphone_index=None,
                energy_threshold=350.0,
                dynamic_energy_threshold=True,
                pause_threshold=0.8,
                timeout=8,
                phrase_time_limit=10,
                training_phrases=["hello"],
                successful_samples=1,
                system_profile={"system": "Darwin"},
            )

            save_voice_profile(tmp, config, profile)

            self.assertTrue(profile_exists(tmp, config))
            loaded = load_voice_profile(tmp, config)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.energy_threshold, 350.0)
            self.assertTrue(delete_voice_profile(tmp, config))
            self.assertFalse(profile_exists(tmp, config))

    def test_save_profile_reports_full_disk_cleanly(self):
        profile = VoiceProfile(
            version=1,
            created_at="2026-07-13T10:00:00",
            updated_at="2026-07-13T10:00:00",
            student_name="Student",
            microphone_index=None,
            energy_threshold=350.0,
            dynamic_energy_threshold=True,
            pause_threshold=0.8,
            timeout=8,
            phrase_time_limit=10,
            training_phrases=["hello"],
            successful_samples=1,
            system_profile={"system": "Darwin"},
        )

        error = OSError(errno.ENOSPC, "No space left on device")
        with tempfile.TemporaryDirectory() as tmp, patch("pathlib.Path.write_text", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "out of storage"):
                save_voice_profile(tmp, {"voice_profile_path": "voice_profile.json"}, profile)


if __name__ == "__main__":
    unittest.main()
