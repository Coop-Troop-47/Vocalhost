"""Runtime discovery and Windows-friendly llama.cpp bootstrap helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def find_llama_server(configured: str = "") -> str | None:
    candidates = [configured, os.environ.get("LLAMA_SERVER", ""), "llama-server.exe", "llama-server"]
    for candidate in candidates:
        if not candidate:
            continue
        found = shutil.which(candidate) or (candidate if Path(candidate).is_file() else None)
        if found:
            return str(Path(found).resolve())
    return None


def check_runtime(runtime: str, executable: str = "") -> str:
    if runtime != "llama.cpp / GGUF":
        return "✅ This runtime is provided by its model server; use Test connection to verify it."
    binary = find_llama_server(executable)
    if not binary:
        return "❌ llama-server was not found. Install/build the correct speech fork below."
    try:
        result = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"❌ Found `{binary}`, but it could not run: {exc}"
    output = (result.stdout or result.stderr).strip().splitlines()
    detail = output[0][:180] if output else f"exit code {result.returncode}"
    return f"✅ Found `{binary}` — {detail}"


def install_llama(repo_url: str, install_dir: str) -> str:
    """Clone and build a user-selected speech fork; never silently install stock llama.cpp."""
    if os.name != "nt":
        return "❌ Automatic llama.cpp setup is Windows-only. Clone the speech fork and build it with CMake."
    if not repo_url.startswith("https://github.com/"):
        return "❌ Enter the HTTPS GitHub URL of the model's documented llama.cpp fork."
    missing = [tool for tool in ("git", "cmake") if not shutil.which(tool)]
    if missing:
        winget = shutil.which("winget")
        if not winget:
            return f"❌ Missing build dependencies: {', '.join(missing)}. Install them, reopen Vocalhost, and retry."
        package_ids = {"git": "Git.Git", "cmake": "Kitware.CMake"}
        try:
            for tool in missing:
                subprocess.run(
                    [winget, "install", "--id", package_ids[tool], "--exact", "--accept-package-agreements", "--accept-source-agreements"],
                    check=True,
                    timeout=900,
                )
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            return f"❌ Could not install {', '.join(missing)} with winget: {exc}"
        return f"✅ Installed {', '.join(missing)}. Restart Vocalhost so Windows refreshes PATH, then click Clone and build again."
    target = Path(install_dir).expanduser().resolve()
    cuda_toolkit = shutil.which("nvcc") or shutil.which("nvidia-smi")
    cuda_flag = "-DGGML_CUDA=ON" if cuda_toolkit else "-DGGML_CUDA=OFF"
    try:
        if not target.exists():
            subprocess.run(["git", "clone", "--depth", "1", repo_url, str(target)], check=True, timeout=600)
        subprocess.run(["cmake", "-S", str(target), "-B", str(target / "build"), cuda_flag], check=True, timeout=300)
        subprocess.run(["cmake", "--build", str(target / "build"), "--config", "Release", "-j"], check=True, timeout=1800)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        return f"❌ Build failed: {exc}. Review the fork's build instructions and CUDA requirements."
    matches = list((target / "build").rglob("llama-server.exe"))
    if not matches:
        return "⚠️ Build finished, but llama-server.exe was not found. Check the fork's documentation."
    gpu_note = "" if cuda_toolkit else " No CUDA toolkit was detected, so the build is CPU-only."
    return f"✅ Built llama.cpp.{gpu_note} Set the executable field to `{matches[0]}`."
