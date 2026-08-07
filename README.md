# Vocalhost

Vocalhost is a Windows-friendly Gradio control room for local voice models. It
provides one consistent interface for **MOSS**, **Qwen voice/TTS**, and **Fish
Speech S2 Pro** servers, without pretending that their runtimes and model files
are interchangeable.

## Quick start (Windows)

1. Install Python 3.11 and Git.
2. Double-click `start_vocalhost.bat`. It creates a private environment, installs
   the interface, and opens the app. After the first setup, use the same file to
   launch it again.

Or, to install manually, open PowerShell in this folder:

1. Create an environment: `py -3.11 -m venv .venv`
2. Activate it: `.\.venv\Scripts\Activate.ps1`
3. Install the UI: `pip install -r requirements.txt`
4. Start Vocalhost: `python app.py`

Vocalhost opens at `http://127.0.0.1:7860`. The model itself runs in its own
server/environment. This deliberate separation prevents the incompatible CUDA,
PyTorch and attention-library requirements of the three model families from
breaking the UI. Choose the family and runtime, enter that server's URL and model ID, then
use **Test connection**.

## Saved settings

Your server URL, model ID, voice, tuning values and llama.cpp paths are stored in
`vocalhost.json` next to `app.py`. Click **Save settings** in Setup to persist the
current form; the next launch restores it. The file stays local to your machine
and contains only the values you typed (including your API key, if you use one);
it is already listed in `.gitignore`. If you edit it by hand, a missing or
invalid value silently falls back to its default.

## Running on macOS or Linux

The interface itself is cross-platform: create a virtual environment, install
`requirements.txt`, and run `python app.py`. Only the automatic llama.cpp setup
(Clone and build) is Windows-specific; elsewhere, build the documented speech fork
yourself with CMake and paste the resulting `llama-server` path into Setup.

## Running the tests

```
python -m unittest discover -s tests
```

Tests cover the compatibility rules, the response-parsing contract (raw audio,
base64 JSON, `audio_url`), preflight validation, and settings persistence.

## llama.cpp and GGUF support

Vocalhost uses llama.cpp where a complete speech implementation exists:

- **MOSS-TTS:** select **llama.cpp / GGUF** when running the dedicated
  `OpenMOSS/llama.cpp` implementation. A stock or unrelated llama.cpp build is
  not equivalent.
- **Qwen3-TTS:** select **llama.cpp / GGUF** for a compatible GGUF speech build.
  Supporting the transformer alone is insufficient: the build must also support
  the required audio codec, waveform generation, and reference-audio cloning
  path.
- **Fish Speech S2 Pro:** select **Native model server** unless a Fish release
  explicitly documents a compatible llama.cpp path.

Python/Gradio remains the lightweight interface and coordinator; synthesis is
performed by the selected external runtime. This avoids duplicating optimized
inference code while still allowing native runtimes when llama.cpp is not the
right engine.

Vocalhost filters model types and runtimes so incompatible combinations cannot
be selected. It also hides reference-audio controls for checkpoint types that do
not clone voices and validates the same rules again before every generation.

For GGUF models, open **Install or check llama.cpp** in Setup. **Check runtime**
locates `llama-server` and runs its version check. **Clone and build** verifies
Git and CMake, offers to install either missing tool through Windows Package
Manager (`winget`), clones the documented speech fork, and performs a Windows CMake
build. MOSS defaults to the OpenMOSS fork; replace the repository URL only with
the fork documented by the Qwen GGUF implementation you intend to use. Vocalhost
will refuse to generate through GGUF if the configured executable cannot be
found.

## Server contract

Vocalhost supports the common JSON-over-HTTP contract below. A llama.cpp or
OpenAI-compatible selection tries `POST /v1/audio/speech`; a native server tries
`POST /tts` first. A server may return audio bytes,
`{"audio": "<base64>"}`, or `{"audio_url": "..."}`.

```json
{
  "model": "model-id",
  "input": "Text to speak",
  "voice": "default",
  "response_format": "wav",
  "speed": 1.0,
  "temperature": 0.7,
  "top_p": 0.9,
  "seed": 0,
  "reference_audio": "<base64 wav, cloning only>",
  "reference_text": "Exact transcript of the reference"
}
```

Model weights and generated voices may have licenses or consent restrictions.
Only clone a voice you own or have explicit permission to use.
