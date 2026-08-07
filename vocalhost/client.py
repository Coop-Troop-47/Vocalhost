"""Small, dependency-light client for local TTS inference servers."""

from __future__ import annotations

import base64
import json
import mimetypes
import tempfile
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

from vocalhost.models import validate_selection
from vocalhost.runtime import find_llama_server


class VocalhostError(RuntimeError):
    """A user-facing inference error."""


def _headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"} if api_key.strip() else {}


def test_server(base_url: str, api_key: str) -> str:
    if not base_url.strip():
        return "❌ Enter the URL of your model server first."
    errors: list[str] = []
    for path in ("/health", "/v1/models", "/docs"):
        try:
            response = requests.get(
                urljoin(base_url.rstrip("/") + "/", path.lstrip("/")),
                headers=_headers(api_key),
                timeout=8,
            )
            if response.status_code < 400:
                return f"✅ Server answered at `{path}` ({response.status_code})."
            errors.append(f"{path}: HTTP {response.status_code}")
        except requests.RequestException as exc:
            errors.append(f"{path}: {exc.__class__.__name__}")
    return "❌ Could not verify the server. " + "; ".join(errors)


def _parse_content_type(response: requests.Response) -> str:
    return response.headers.get("content-type", "").lower().split(";")[0].strip()


def _write_audio(data: bytes, suffix: str = ".wav") -> str:
    target = tempfile.NamedTemporaryFile(delete=False, prefix="vocalhost-", suffix=suffix)
    target.write(data)
    target.close()
    return target.name


def _audio_result(response: requests.Response) -> str:
    content_type = _parse_content_type(response)
    suffix = ".mp3" if content_type == "audio/mpeg" else ".wav"
    body = response.content.lstrip()
    if content_type.startswith("audio/") or content_type == "application/octet-stream":
        return _write_audio(response.content, suffix)
    if body[:1] in (b"{", b"["):
        try:
            parsed = response.json()
        except (requests.JSONDecodeError, json.JSONDecodeError) as exc:
            raise VocalhostError("The server did not return audio or valid JSON.") from exc
        if not isinstance(parsed, dict):
            raise VocalhostError("The server returned JSON that is not an object.")
        if parsed.get("audio"):
            try:
                data = base64.b64decode(parsed["audio"])
            except Exception as exc:
                raise VocalhostError("The server returned invalid base64 audio.") from exc
            return _write_audio(data)
        if parsed.get("audio_url"):
            try:
                audio_url = urljoin(response.url, str(parsed["audio_url"]))
                audio_response = requests.get(audio_url, timeout=120)
                audio_response.raise_for_status()
                suffix = mimetypes.guess_extension(_parse_content_type(audio_response)) or suffix
                return _write_audio(audio_response.content, suffix)
            except requests.RequestException as exc:
                raise VocalhostError(f"Could not download returned audio: {exc}") from exc
        raise VocalhostError("The JSON response contains neither `audio` nor `audio_url`.")
    if content_type.startswith("text/"):
        raise VocalhostError("The server did not return audio or valid JSON.")
    return _write_audio(response.content, suffix)


def _purge_stale_outputs(max_age_seconds: int = 24 * 60 * 60) -> None:
    """Remove old Vocalhost temp files left behind by interrupted sessions."""
    try:
        directory = Path(tempfile.gettempdir())
    except OSError:
        return
    cutoff = time.time() - max_age_seconds
    for entry in directory.glob("vocalhost-*"):
        try:
            if entry.is_file() and entry.stat().st_mtime < cutoff:
                entry.unlink()
        except OSError:
            pass


def synthesize(
    profile: str,
    runtime: str,
    llama_executable: str,
    base_url: str,
    api_key: str,
    model: str,
    text: str,
    voice: str,
    reference_audio: str | None,
    reference_text: str,
    speed: float,
    temperature: float,
    top_p: float,
    seed: int,
) -> tuple[str, str]:
    try:
        validate_selection(profile, runtime, bool(reference_audio))
    except ValueError as exc:
        raise VocalhostError(str(exc)) from exc
    if runtime == "llama.cpp / GGUF" and not find_llama_server(llama_executable):
        raise VocalhostError("llama-server was not found. Return to Setup and check or build the required speech fork.")
    if not base_url.strip():
        raise VocalhostError("Enter a model server URL in Setup.")
    if not model.strip():
        raise VocalhostError("Enter the exact model ID loaded by your server.")
    if not text.strip():
        raise VocalhostError("Write something to speak.")
    payload: dict[str, object] = {
        "model": model.strip(),
        "input": text.strip(),
        "text": text.strip(),
        "voice": voice.strip() or "default",
        "response_format": "wav",
        "speed": speed,
        "temperature": temperature,
        "top_p": top_p,
        "seed": int(seed),
    }
    if reference_audio:
        path = Path(reference_audio)
        if not path.exists():
            raise VocalhostError("The reference audio file no longer exists.")
        payload["reference_audio"] = base64.b64encode(path.read_bytes()).decode("ascii")
        payload["reference_audio_filename"] = path.name
        payload["reference_text"] = reference_text.strip()

    endpoints = {
        "llama.cpp / GGUF": ("/v1/audio/speech", "/tts"),
        "Native model server": ("/tts", "/v1/audio/speech"),
        "OpenAI-compatible server": ("/v1/audio/speech",),
    }.get(runtime)
    if not endpoints:
        raise VocalhostError(f"Unknown runtime: {runtime}")

    # llama.cpp speech forks commonly accept the OpenAI field name `input`,
    # while native speech servers often use `text`. Sending both is intentional.
    payload["backend"] = runtime
    failures: list[str] = []
    for endpoint in endpoints:
        try:
            response = requests.post(
                urljoin(base_url.rstrip("/") + "/", endpoint.lstrip("/")),
                json=payload,
                headers=_headers(api_key),
                timeout=600,
            )
            if response.status_code < 400:
                audio = _audio_result(response)
                mode = "voice clone" if reference_audio else "text to speech"
                return audio, f"✅ Finished {mode} with `{model}` via `{endpoint}`."
            detail = response.text[:300].replace("\n", " ")
            failures.append(f"{endpoint}: HTTP {response.status_code} — {detail}")
        except requests.RequestException as exc:
            failures.append(f"{endpoint}: {exc}")
    raise VocalhostError("Inference failed. " + " | ".join(failures))
