"""Persistent UI settings stored as plain JSON next to the app."""

from __future__ import annotations

import json
from pathlib import Path

CONFIG_FILE = Path(__file__).resolve().parent.parent / "vocalhost.json"

DEFAULTS: dict[str, object] = {
    "family": "Qwen voice / TTS",
    "profile": "Qwen3-TTS Base",
    "runtime": "llama.cpp / GGUF",
    "model": "",
    "llama_executable": r"C:\Vocalhost\runtimes\llama.cpp\build\bin\Release\llama-server.exe",
    "base_url": "http://127.0.0.1:8000",
    "api_key": "",
    "repo_url": "https://github.com/OpenMOSS/llama.cpp",
    "install_dir": r"C:\Vocalhost\runtimes\llama.cpp",
    "voice": "default",
    "speed": 1.0,
    "temperature": 0.7,
    "top_p": 0.9,
    "seed": 0,
}


def load_config() -> dict[str, object]:
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULTS)
    merged = dict(DEFAULTS)
    merged.update({key: value for key, value in data.items() if key in DEFAULTS})
    return merged


def save_config(values: dict[str, object]) -> str:
    cleaned = {key: values[key] for key in DEFAULTS if key in values}
    try:
        CONFIG_FILE.write_text(
            json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        return f"❌ Could not write `{CONFIG_FILE}`: {exc}"
    return f"✅ Saved settings to `{CONFIG_FILE}`."
