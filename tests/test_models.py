import unittest

from vocalhost.models import profiles_for_family, validate_selection
from vocalhost.runtime import check_runtime


class CompatibilityTests(unittest.TestCase):
    def test_fish_only_offers_native_runtime(self):
        with self.assertRaisesRegex(ValueError, "cannot use"):
            validate_selection("Fish Speech S2 Pro", "llama.cpp / GGUF", False)

    def test_custom_voice_rejects_reference_audio(self):
        with self.assertRaisesRegex(ValueError, "does not support"):
            validate_selection("Qwen3-TTS CustomVoice", "Native model server", True)

    def test_family_filters_profiles(self):
        self.assertEqual(profiles_for_family("MOSS speech models"), ["MOSS-TTS"])

    def test_native_runtime_uses_server_preflight(self):
        self.assertTrue(check_runtime("Native model server").startswith("✅"))

    def test_missing_llama_is_reported(self):
        result = check_runtime("llama.cpp / GGUF", "definitely-not-a-real-llama-server")
        self.assertIn("was not found", result)


if __name__ == "__main__":
    unittest.main()
