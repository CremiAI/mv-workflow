"""doctor.py items: system tools (ffmpeg, Git Bash, whisper, ImageMagick…), song-analysis models."""
import os
import shutil
from pathlib import Path

import _doctor_platform as M
from _doctor_items import OPTIONAL, REQUIRED, STEP1, VENV_PYTHON, download_whisper, item, system_package, torch_hub


def check_system():
    out = []
    if M.WIN:  # Claude Code on Windows runs Bash commands and the credit-cap hook through Git Bash
        git = shutil.which("git")
        cand = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH", ""),
                os.path.join(os.environ.get("ProgramFiles", ""), r"Git\bin\bash.exe")]
        if git:  # <Git>\cmd\git.exe or <Git>\mingw64\bin\git.exe => <Git>\bin\bash.exe (per-user and x86 installs too)
            g = Path(git).resolve().parent
            cand += [str(x / "bin" / "bash.exe") for x in (g.parent, g.parent.parent)]
        ok = bool(git) and any(p and Path(p).is_file() for p in cand)
        out.append(item(REQUIRED, "Git for Windows (Git Bash — Claude Code runs skill commands with it)", ok,
                        *system_package("Git for Windows", None, "Git.Git", "git")))
    for t in ("ffmpeg", "ffprobe"):
        out.append(item(REQUIRED, t, shutil.which(t), *system_package("ffmpeg", "ffmpeg", "Gyan.FFmpeg", "ffmpeg")))
    return out


def check_step1():
    """The model downloads run AFTER the pip step in the plan, so they are always listed (no torch yet => that step
    reports an error and is skipped)."""
    out = []
    w = shutil.which("whisper-cli")
    if M.WIN:
        h = ("Mac: brew install whisper-cpp · Windows: download whisper-bin-x64.zip from "
             "https://github.com/ggml-org/whisper.cpp/releases, unzip it, add the folder with whisper-cli.exe to PATH")
        out.append(item(STEP1, "whisper-cli", w, h))
    else:
        out.append(item(STEP1, "whisper-cli", w, *system_package("whisper-cli", "whisper-cpp")))
    hub = torch_hub()
    ok = (hub / "torchaudio/models/hdemucs_high_trained.pt").is_file() and \
         (hub / "checkpoints/wav2vec2_fairseq_base_ls960_asr_ls960.pth").is_file()
    fetch = [VENV_PYTHON, "-I", "-c", "import torchaudio as t; t.pipelines.HDEMUCS_HIGH_MUSDB_PLUS.get_model(); "
                                      "t.pipelines.WAV2VEC2_ASR_BASE_960H.get_model()"]
    out.append(item(STEP1, "HDemucs + wav2vec2 models (~1 GB)", ok, "doctor downloads them with the .venv python "
                    "(both systems)", [("download HDemucs + wav2vec2", fetch)]))
    ok = (hub / "checkpoints/beat_this-final0.ckpt").is_file()
    fetch = [VENV_PYTHON, "-I", "-c", "from beat_this.inference import load_checkpoint; load_checkpoint('final0')"]
    out.append(item(STEP1, "beat_this checkpoint (missing => librosa)", ok, "doctor downloads it with the .venv python",
                    [("download the beat_this checkpoint", fetch)]))
    d = Path.home() / ".cache" / "hyperframes" / "whisper" / "models"
    ok = d.is_dir() and any(d.glob("ggml-*.bin"))
    out.append(item(STEP1, "whisper large-v3 model (~3 GB)", ok, f"doctor downloads it to {d} — whisper-cli's shared "
                    "model folder (also used by HyperFrames), so a model already there is not downloaded twice",
                    [("download the whisper large-v3 model", download_whisper)]))
    return out


def check_optional():
    out = [item(OPTIONAL, "ImageMagick (cut sheet panels, approval montages)", shutil.which("magick"),
                *system_package("ImageMagick", "imagemagick", "ImageMagick.ImageMagick", "imagemagick")),
           item(OPTIONAL, "yt-dlp (download reference MVs for blind comparison)", shutil.which("yt-dlp"),
                *system_package("yt-dlp", "yt-dlp", "yt-dlp.yt-dlp", "yt-dlp")),
           item(OPTIONAL, "gh (only needed to clone from the command line)", shutil.which("gh"),
                *system_package("gh", "gh", "GitHub.cli", "gh"))]
    return out
