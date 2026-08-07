"""Model profiles and compatibility rules shown by the UI and enforced at runtime."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelProfile:
    family: str
    runtimes: tuple[str, ...]
    cloning: bool
    designed_voice: bool
    note: str


PROFILES: dict[str, ModelProfile] = {
    "MOSS-TTS": ModelProfile(
        "MOSS speech models", ("llama.cpp / GGUF", "Native model server"), True, False,
        "Speech generation and cloning through the dedicated OpenMOSS build or its native server.",
    ),
    "Qwen3-TTS Base": ModelProfile(
        "Qwen voice / TTS", ("llama.cpp / GGUF", "Native model server"), True, False,
        "Base checkpoints accept reference audio for voice cloning.",
    ),
    "Qwen3-TTS CustomVoice": ModelProfile(
        "Qwen voice / TTS", ("Native model server",), False, True,
        "Uses the checkpoint's named speakers; reference-audio cloning is unavailable.",
    ),
    "Qwen3-TTS VoiceDesign": ModelProfile(
        "Qwen voice / TTS", ("Native model server",), False, True,
        "Creates a voice from a description; it is not a reference-audio cloning checkpoint.",
    ),
    "Fish Speech S2 Pro": ModelProfile(
        "Fish Speech S2 Pro", ("Native model server",), True, False,
        "Use Fish's native server and a clean reference clip for cloning.",
    ),
}


def profiles_for_family(family: str) -> list[str]:
    return [name for name, profile in PROFILES.items() if profile.family == family]


def validate_selection(profile_name: str, runtime: str, has_reference: bool) -> None:
    profile = PROFILES.get(profile_name)
    if profile is None:
        raise ValueError("Choose a supported model type.")
    if runtime not in profile.runtimes:
        raise ValueError(f"{profile_name} cannot use {runtime}. Choose: {', '.join(profile.runtimes)}.")
    if has_reference and not profile.cloning:
        raise ValueError(f"{profile_name} does not support reference-audio cloning.")

