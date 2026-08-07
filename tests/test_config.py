import json
import tempfile
import unittest
from pathlib import Path

from vocalhost import config
from vocalhost.config import DEFAULTS, load_config, save_config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self._original = config.CONFIG_FILE
        config.CONFIG_FILE = Path(tempfile.gettempdir()) / "vocalhost-test-config.json"
        config.CONFIG_FILE.unlink(missing_ok=True)

    def tearDown(self):
        config.CONFIG_FILE.unlink(missing_ok=True)
        config.CONFIG_FILE = self._original

    def test_round_trip(self):
        save_config({"base_url": "http://127.0.0.1:9000", "model": "X/Y"})
        self.assertEqual(load_config()["base_url"], "http://127.0.0.1:9000")
        self.assertEqual(load_config()["model"], "X/Y")

    def test_unknown_keys_dropped(self):
        config.CONFIG_FILE.write_text(json.dumps({"bogus": 1, "model": "A/B"}))
        loaded = load_config()
        self.assertNotIn("bogus", loaded)
        self.assertEqual(loaded["model"], "A/B")

    def test_missing_file_returns_defaults(self):
        self.assertEqual(load_config(), DEFAULTS)

    def test_corrupt_file_returns_defaults(self):
        config.CONFIG_FILE.write_text("{not json")
        self.assertEqual(load_config(), DEFAULTS)


class AppSanitizeTests(unittest.TestCase):
    def tearDown(self):
        config.CONFIG_FILE.unlink(missing_ok=True)
        config.CONFIG_FILE = self._original if hasattr(self, "_original") else config.CONFIG_FILE

    def test_stale_profile_falls_back_to_family_default(self):
        self._original = config.CONFIG_FILE
        config.CONFIG_FILE = Path(tempfile.gettempdir()) / "vocalhost-test-app-config.json"
        config.CONFIG_FILE.write_text(
            json.dumps({"family": "MOSS speech models", "profile": "Qwen3-TTS Base", "runtime": "OpenAI-compatible server"})
        )
        import app as app_module

        self.assertEqual(app_module.SETTINGS["profile"], "MOSS-TTS")
        self.assertEqual(app_module.SETTINGS["runtime"], "llama.cpp / GGUF")


if __name__ == "__main__":
    unittest.main()
