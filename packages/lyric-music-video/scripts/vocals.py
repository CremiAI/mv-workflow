#!/usr/bin/env python3
"""Separate the singing voice from the music (free, local). Optional: Demucs (`python3 scripts/setup.py --with demucs`).

  python3 vocals.py <project_dir>      # whole song -> build/stems/vocals.wav (cached), prints where it is

v2.1: align_lyrics.py no longer separates the whole song by default (the test of 2026-12-08: 100 s and a 1.3 GB install
for no gain on a clean Suno vocal). It calls vocal_window() only for the few lines whose alignment looks poor, so the
cost is a few seconds per flagged line. Engine: Demucs htdemucs (model weights ~80 MB, downloaded once, no account).
If Demucs is not installed or fails, both functions return (None, reason) and the caller keeps the full-mix result.
"""
import json
import os
import subprocess
import sys
import wave

MODEL = "htdemucs"


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


def _decode(path, sr):
    """Song -> float32 numpy array (2, n) at `sr`, through ffmpeg (no torchaudio needed)."""
    import numpy as np
    raw = subprocess.run([_ffmpeg(), "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy()


def _write_wav16(path, mono, sr):
    import numpy as np
    pcm = (np.clip(mono, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def _key(song):
    st = os.stat(song)
    return json.dumps({"song": os.path.abspath(song), "size": st.st_size, "mtime": int(st.st_mtime), "model": MODEL})


_MODEL = {}


def _load():
    """(torch, apply_model, model) loaded once per process; raises ImportError when Demucs is missing."""
    if not _MODEL:
        import torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
        m = get_model(MODEL); m.eval()
        _MODEL.update(torch=torch, apply=apply_model, model=m)
    return _MODEL["torch"], _MODEL["apply"], _MODEL["model"]


def _separate(mix):
    """float32 (2, n) at the model rate -> mono vocals (n,) as numpy."""
    torch, apply_model, model = _load()
    mix = torch.from_numpy(mix)
    ref = mix.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    with torch.no_grad():
        src = apply_model(model, ((mix - mean) / std)[None], device=dev, split=True, overlap=0.25, progress=False)[0]
    return (src[model.sources.index("vocals")] * std + mean).mean(0).cpu().numpy()


def vocal_window(song, t0, t1):
    """(mono float32 vocals at 16 kHz for song[t0:t1], note) or (None, reason). Pads 1 s each side for context."""
    try:
        _, _, model = _load()
    except ImportError:
        return None, "Demucs is not installed (python3 scripts/setup.py --with demucs)"
    try:
        import numpy as np
        sr, a = model.samplerate, max(0.0, t0 - 1.0)
        raw = subprocess.run([_ffmpeg(), "-v", "error", "-ss", f"{a:.3f}", "-t", f"{t1 + 1.0 - a:.3f}", "-i", song,
                              "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
        voc = _separate(np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy())
        k = int(round(len(voc) * 16000 / sr))          # to 16 kHz by linear interpolation (speech band is kept)
        v16 = np.interp(np.linspace(0, len(voc) - 1, k), np.arange(len(voc)), voc).astype(np.float32)
        lo = int((t0 - a) * 16000)
        return v16[lo:lo + int((t1 - t0) * 16000)], "vocals separated for this line"
    except Exception as e:  # any failure: the caller keeps the full-mix result
        return None, f"Demucs failed ({type(e).__name__}: {str(e)[:120]})"


def vocal_stem(song, out_dir="build/stems"):
    """(path to the vocals wav, note) or (None, reason). Cached by song size + mtime.
    Mono wav at the model rate (44.1 kHz); Whisper resamples it itself."""
    out, keyf = os.path.join(out_dir, "vocals.wav"), os.path.join(out_dir, "vocals.key")
    key = _key(song)
    if os.path.exists(out) and os.path.exists(keyf) and open(keyf, encoding="utf-8").read() == key:
        return out, "vocals from cache (build/stems/vocals.wav)"
    try:
        _, _, model = _load()
    except ImportError:
        return None, "Demucs is not installed (python3 scripts/setup.py --with demucs)"
    try:
        voc = _separate(_decode(song, model.samplerate))
        os.makedirs(out_dir, exist_ok=True)
        _write_wav16(out, voc, model.samplerate)
        open(keyf, "w", encoding="utf-8").write(key)
        return out, f"vocals separated with Demucs {MODEL} -> {out}"
    except Exception as e:  # any failure: the caller falls back to the full mix
        return None, f"Demucs failed ({type(e).__name__}: {str(e)[:160]})"


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env
    _env.ensure()
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    os.chdir(os.path.abspath(sys.argv[1]))
    P = json.load(open("project.json", encoding="utf-8"))
    path, note = vocal_stem(P.get("song", "song.mp3"))
    print(note)
    sys.exit(0 if path else 2)
