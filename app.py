from __future__ import annotations

import gradio as gr

from vocalhost.client import VocalhostError, _purge_stale_outputs, synthesize, test_server
from vocalhost.config import load_config, save_config
from vocalhost.models import PROFILES, profiles_for_family
from vocalhost.runtime import check_runtime, install_llama


def save_settings(
    family: str,
    profile: str,
    runtime: str,
    model: str,
    llama_executable: str,
    base_url: str,
    api_key: str,
    repo_url: str,
    install_dir: str,
    voice: str,
    speed: float,
    temperature: float,
    top_p: float,
    seed: int,
) -> str:
    return save_config(
        {
            "family": family,
            "profile": profile,
            "runtime": runtime,
            "model": model,
            "llama_executable": llama_executable,
            "base_url": base_url,
            "api_key": api_key,
            "repo_url": repo_url,
            "install_dir": install_dir,
            "voice": voice,
            "speed": speed,
            "temperature": temperature,
            "top_p": top_p,
            "seed": seed,
        }
    )


CSS = """
:root { --vh-ink:#eaf0ff; --vh-muted:#9aa8c7; --vh-card:#11182a; --vh-accent:#79e7c5; }
.gradio-container { max-width: 1180px !important; background: radial-gradient(circle at 80% 0,#202751 0,transparent 32%),#080c16; }
.hero { padding:28px; border:1px solid #293553; border-radius:22px; background:linear-gradient(135deg,#121a31dd,#0d1424dd); margin-bottom:16px; }
.hero h1 { font-size:2.5rem; margin:0; color:var(--vh-ink); letter-spacing:-.04em; }
.hero p { color:var(--vh-muted); font-size:1.05rem; max-width:750px; }
.eyebrow { color:var(--vh-accent); font-weight:700; letter-spacing:.13em; text-transform:uppercase; font-size:.75rem; }
.vh-note { border-left:3px solid var(--vh-accent); padding:12px 16px; background:#10192a; border-radius:8px; }
.primary { background:linear-gradient(90deg,#5adab4,#7da7ff) !important; color:#071016 !important; font-weight:800 !important; }
footer { display:none !important; }
"""

FAMILIES = {
    "Qwen voice / TTS": "Best when you want multilingual speech, reusable designed voices, or cloning. Qwen3-TTS has community GGUF pipelines that use llama.cpp for its transformer, but the audio codec and cloning path must also be present in that build.",
    "Fish Speech S2 Pro": "Strong expressive cloning. Use its native runtime: stock llama.cpp is not a drop-in Fish S2 Pro engine.",
    "MOSS speech models": "MOSS-TTS provides a dedicated OpenMOSS llama.cpp implementation. Use that fork/build—not an arbitrary stock llama.cpp binary—and match its documented GGUF files.",
}

RUNTIMES = {
    "llama.cpp / GGUF": "Use this for the dedicated OpenMOSS build or a Qwen3-TTS GGUF build that explicitly includes speech generation and cloning support.",
    "Native model server": "Use the model project's Python/PyTorch server. This remains the recommended Fish Speech S2 Pro path.",
    "OpenAI-compatible server": "Use a third-party speech server exposing POST /v1/audio/speech.",
}


def _sanitize_settings() -> dict[str, object]:
    """Load saved settings, falling back to defaults for any stale value."""
    settings = load_config()
    family = str(settings["family"])
    if family not in FAMILIES:
        family = next(iter(FAMILIES))
    choices = profiles_for_family(family)
    profile = str(settings["profile"])
    if profile not in PROFILES or PROFILES[profile].family != family:
        profile = choices[0]
    runtime = str(settings["runtime"])
    if runtime not in PROFILES[profile].runtimes:
        runtime = PROFILES[profile].runtimes[0]
    settings.update(family=family, profile=profile, runtime=runtime)
    return settings


SETTINGS = _sanitize_settings()


def family_help(name: str) -> str:
    return f"### What this choice means\n{FAMILIES[name]}"


def runtime_help(name: str) -> str:
    return f"### Runtime\n{RUNTIMES[name]}"


def change_family(name: str):
    choices = profiles_for_family(name)
    profile_name = choices[0]
    profile = PROFILES[profile_name]
    runtime_name = profile.runtimes[0]
    return (
        gr.update(choices=choices, value=profile_name),
        gr.update(choices=list(profile.runtimes), value=runtime_name),
        f"### Model capabilities\n{profile.note}",
        gr.update(visible=profile.cloning),
        family_help(name),
        runtime_help(runtime_name),
    )


def change_profile(name: str):
    profile = PROFILES[name]
    runtime_name = profile.runtimes[0]
    return (
        gr.update(choices=list(profile.runtimes), value=runtime_name),
        f"### Model capabilities\n{profile.note}",
        gr.update(visible=profile.cloning),
        runtime_help(runtime_name),
    )


def run(*args):
    try:
        return synthesize(*args)
    except VocalhostError as exc:
        raise gr.Error(str(exc)) from exc


with gr.Blocks(title="Vocalhost — local voice studio") as demo:
    gr.HTML("""<section class='hero'><div class='eyebrow'>Your voice models • your machine</div>
    <h1>Vocalhost</h1><p>A friendly local control room for voice cloning and text to speech.
    Keep model runtimes separate, then bring them together in one clean studio.</p></section>""")

    with gr.Tabs():
        with gr.Tab("1 · Setup"):
            gr.Markdown("## Connect a model\nVocalhost is the dashboard; your inference server does the heavy GPU work. This makes Windows upgrades and model-specific dependencies much safer.")
            with gr.Row():
                with gr.Column(scale=2):
                    family = gr.Dropdown(list(FAMILIES), value=SETTINGS["family"], label="Model family", info="Choose the family actually loaded by your server—not the voice you want to imitate.")
                    profile = gr.Dropdown(profiles_for_family(str(SETTINGS["family"])), value=str(SETTINGS["profile"]), label="Model type", info="This prevents choosing cloning or runtimes that the checkpoint type does not support.")
                    runtime = gr.Dropdown(list(PROFILES[str(SETTINGS["profile"])].runtimes), value=str(SETTINGS["runtime"]), label="Inference runtime", info="GGUF is a file format; it only works when the selected llama.cpp build implements this speech architecture and audio pipeline.")
                    model = gr.Textbox(value=str(SETTINGS["model"]), label="Model ID", placeholder="Example: the exact organization/checkpoint name", info="Copy this from the server startup output or model page. Similar names can require different code.")
                    llama_executable = gr.Textbox(value=str(SETTINGS["llama_executable"]), label="llama-server executable (GGUF only)", placeholder=r"C:\Vocalhost\llama.cpp\build\bin\Release\llama-server.exe")
                    base_url = gr.Textbox(value=str(SETTINGS["base_url"]), label="Inference server URL", info="The local address printed by the model server. 127.0.0.1 means only this PC can reach it.")
                    api_key = gr.Textbox(value=str(SETTINGS["api_key"]), label="API key (usually blank locally)", type="password")
                    connect = gr.Button("Test connection")
                    connection = gr.Markdown()
                    with gr.Accordion("Install or check llama.cpp", open=False):
                        repo_url = gr.Textbox(value=str(SETTINGS["repo_url"]), label="Documented speech-fork repository", info="Do not use an arbitrary fork. For Qwen, paste the URL documented by your chosen GGUF implementation.")
                        install_dir = gr.Textbox(value=str(SETTINGS["install_dir"]), label="Install folder")
                        with gr.Row():
                            check_button = gr.Button("Check runtime")
                            install_button = gr.Button("Clone and build")
                        runtime_status = gr.Markdown()
                    with gr.Row():
                        save_button = gr.Button("Save settings", variant="secondary")
                        saved_status = gr.Markdown()
                with gr.Column(scale=1):
                    family_note = gr.Markdown(family_help(str(SETTINGS["family"])), elem_classes="vh-note")
                    runtime_note = gr.Markdown(runtime_help(str(SETTINGS["runtime"])), elem_classes="vh-note")
                    profile_note = gr.Markdown(f"### Model capabilities\n{PROFILES[str(SETTINGS['profile'])].note}", elem_classes="vh-note")
                    gr.Markdown("""### Before downloading weights
**VRAM** is fast memory on the graphics card; **RAM** is normal system memory. A model must fit where its runtime loads it. Leave headroom for generation.

**Quantisation** stores weights with fewer bits. 8-bit generally saves memory with a small quality cost; 4-bit saves more but may reduce quality or be unsupported. Never select a quantisation merely because its filename is smaller—your serving runtime must support that exact format.

**Precision** (`bf16`, `fp16`, `fp32`) is not the same as quantisation. Modern NVIDIA cards commonly use bf16/fp16; CPU operation often needs fp32 and is much slower. Follow the model/runtime documentation over guesswork.""")
            runtime.change(runtime_help, runtime, runtime_note)
            connect.click(test_server, [base_url, api_key], connection)
            check_button.click(check_runtime, [runtime, llama_executable], runtime_status)
            install_button.click(install_llama, [repo_url, install_dir], runtime_status)

        with gr.Tab("2 · Studio"):
            with gr.Row():
                with gr.Column(scale=3):
                    text = gr.Textbox(lines=7, label="Text to speak", placeholder="Write naturally. Punctuation controls rhythm and pauses.", info="Start with one or two sentences while testing; long passages need more memory and are harder to retry.")
                    voice = gr.Textbox(value=str(SETTINGS["voice"]), label="Built-in voice / speaker name", info="Used for normal TTS. It must match a voice exposed by your selected model server.")
                    with gr.Accordion("Voice cloning (optional)", open=True) as reference_group:
                        gr.Markdown("Upload a clean sample only when you have permission. If blank, Vocalhost performs ordinary TTS.")
                        reference = gr.Audio(type="filepath", sources=["upload", "microphone"], label="Reference voice", format="wav")
                        reference_text = gr.Textbox(label="Exact reference transcript", info="Type every spoken word exactly. A mismatched transcript can harm pronunciation and voice similarity.")
                    generate = gr.Button("Generate locally", variant="primary", elem_classes="primary")
                with gr.Column(scale=2):
                    output = gr.Audio(label="Generated audio", type="filepath")
                    status = gr.Markdown("Ready.")
                    gr.Markdown("""### A good reference clip
- Use roughly **5–15 seconds** of one speaker.
- Prefer dry, clear speech without music, echo, or noise.
- Avoid overlapping speakers and very emotional delivery for the first test.
- A longer clip is not automatically better; irrelevant audio can confuse conditioning.

> **Consent matters.** Only clone your own voice or a voice whose owner explicitly agreed to this use. Generated audio can be mistaken for real speech—label and share it responsibly.""", elem_classes="vh-note")

        with gr.Tab("3 · Tuning guide"):
            gr.Markdown("""## Settings without the jargon
Change **one setting at a time**, listen, and keep notes. Model-specific defaults are usually the best starting point.

| Setting | Plain-language meaning | Good first move |
|---|---|---|
| Speed | Playback/speaking pace, where `1.0` is normal | Keep at `1.0`; extreme values often sound less natural |
| Temperature | How adventurous sampling is | Lower it if delivery is unstable; raise slightly if flat |
| Top-p | Limits choices to the most likely set of audio tokens | Keep around `0.9`; lower it for more conservative output |
| Seed | Repeats the random starting point | Reuse a seed to compare settings fairly |

Temperature and top-p interact. Raising both can increase variety **and** mistakes. They do not improve a bad recording or fix an incompatible checkpoint.""")
            with gr.Row():
                speed = gr.Slider(.5, 1.5, float(SETTINGS["speed"]), .05, label="Speed")
                temperature = gr.Slider(.1, 1.5, float(SETTINGS["temperature"]), .05, label="Temperature")
                top_p = gr.Slider(.1, 1.0, float(SETTINGS["top_p"]), .05, label="Top-p")
                seed = gr.Number(value=int(SETTINGS["seed"]), precision=0, label="Seed")
            gr.Markdown("""### A practical hardware checklist
1. Identify your GPU model and VRAM in **Task Manager → Performance → GPU**.
2. Read the checkpoint's model card and serving runtime instructions.
3. Match CUDA/PyTorch versions required by that runtime. Do not mix all three engines in one Python environment.
4. Start with the official/default precision. If weights do not fit, use an **officially supported** quantisation or CPU offload.
5. Generate a short sentence first. Watch VRAM use before attempting long text.

If generation is slow but memory is stable, the setup may simply be compute-limited. If it crashes with “out of memory,” shorten the text/reference, close GPU-heavy apps, or choose a supported smaller/quantised checkpoint.""")

    family.change(change_family, family, [profile, runtime, profile_note, reference_group, family_note, runtime_note])
    profile.change(change_profile, profile, [runtime, profile_note, reference_group, runtime_note])
    save_button.click(
        save_settings,
        [family, profile, runtime, model, llama_executable, base_url, api_key, repo_url, install_dir, voice, speed, temperature, top_p, seed],
        saved_status,
    )
    generate.click(
        run,
        [profile, runtime, llama_executable, base_url, api_key, model, text, voice, reference, reference_text, speed, temperature, top_p, seed],
        [output, status],
    )

_purge_stale_outputs()

if __name__ == "__main__":
    demo.launch(inbrowser=True, server_name="127.0.0.1", css=CSS)
