#!/usr/bin/env python3
"""Check the skill's setup, with a 1-second smoke test. Installs nothing, spends nothing.

  python3 scripts/setup.py doctor        (or: python3 scripts/doctor.py)

Required: the skill's env (Python 3.11-3.13), numpy, Pillow, imageio-ffmpeg (its ffmpeg with xfade / ass / gblur),
faster-whisper with a PyAV it can use (a 1 s tone is decoded the way Whisper decodes a song), torch + torchaudio
with the MMS_FA aligner (a tiny alignment runs). Optional: librosa (beat snap), Demucs (voice separation), Codex.
Then the cremi CLI: where it is, and the account balance (get_account is read-only and free).
Exit 0 when every required part works.
"""
import importlib, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402

FAIL = []


def line(ok, what, detail="", required=True):
    mark = "ok  " if ok else ("FAIL" if required else "--  ")
    print(f"  {mark} {what}{': ' + detail if detail else ''}", flush=True)
    if required and not ok:
        FAIL.append(what)


def version(mod):
    try:
        m = importlib.import_module(mod)
        return True, getattr(m, "__version__", "?")
    except Exception as e:  # an import can fail with more than ImportError (broken wheels)
        return False, f"{type(e).__name__}: {str(e)[:90]}"


def smoke():
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    filt = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    need = [f for f in ("xfade", "ass", "gblur", "alphamerge", "tpad") if f" {f} " not in filt]
    line(not need, "ffmpeg filters for the edit", "missing " + ", ".join(need) if need else ff)
    with tempfile.TemporaryDirectory() as d:
        wav, mp4 = os.path.join(d, "tone.wav"), os.path.join(d, "x.mp4")
        t = time.time()
        subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-ar", "16000", wav],
                       check=True)
        try:
            from faster_whisper import decode_audio
            n = len(decode_audio(wav))
            line(15000 < n < 17000, "faster-whisper reads audio (1 s tone)", f"{n} samples")
        except Exception as e:
            line(False, "faster-whisper reads audio (1 s tone)", f"{type(e).__name__}: {str(e)[:120]} - re-run setup.py")
        r = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x36:d=1", "-f", "lavfi", "-i",
                            "color=blue:s=64x36:d=1", "-filter_complex", "xfade=transition=fade:duration=0.5:offset=0.4",
                            "-pix_fmt", "yuv420p", mp4], capture_output=True, text=True)
        line(r.returncode == 0, "ffmpeg crossfade render", r.stderr.strip()[:120] or f"{time.time() - t:.1f} s")


def aligner():
    import ctc_align
    ok, why = ctc_align.available()
    if not ok:
        intel = sys.platform == "darwin" and os.uname().machine == "x86_64"
        line(False, "lyric aligner (torch + torchaudio MMS_FA)", why + (" (Intel Mac: not available; Whisper timing "
                                                                         "is used and every line is flagged)" if intel else ""),
             required=not intel)
        return
    import torch
    lp = [[-0.1, -5, -5, 0.0], [-5, -0.1, -5, 0.0], [-0.1, -5, -5, 0.0], [-5, -5, -0.1, 0.0], [-0.1, -5, -5, 0.0]]
    r = ctc_align.line_result(lp, [1, 2], 3, 0.02, 0.0)
    line(bool(r) and r["start"] == 0.02, "lyric aligner (torch + torchaudio MMS_FA)", f"torch {torch.__version__}")
    ckpt = os.path.join(torch.hub.get_dir(), "checkpoints", "model.pt")
    big = os.path.exists(ckpt) and os.path.getsize(ckpt) > 1e9
    line(big, "MMS_FA model weights", "cached" if big else "not downloaded yet: 1.2 GB, once, the first time lyric "
                                                           "timing runs", required=False)


def main():
    _env.ensure()
    print(f"lyric-music-video doctor - Python {sys.version.split()[0]} at {sys.executable}")
    line(_env.inside(), "the skill's env", _env.env_dir() if _env.inside() else
         f"not set up: run  python3 {os.path.join(HERE, 'setup.py')}")
    line(sys.version_info[:2] in ((3, 11), (3, 12), (3, 13)), "Python 3.11-3.13", sys.version.split()[0])
    for mod, req in (("numpy", 1), ("PIL", 1), ("imageio_ffmpeg", 1), ("faster_whisper", 1), ("av", 1),
                     ("librosa", 0), ("demucs", 0)):
        ok, v = version(mod)
        bad_av = mod == "av" and ok and v.split(".")[0].isdigit() and int(v.split(".")[0]) >= 19
        line(ok and not bad_av, mod, (v + " (needs <19 for faster-whisper 1.2.1)") if bad_av else v, bool(req))
    if not FAIL:
        smoke()
        aligner()
    import cremi_cli
    exe = cremi_cli.find()
    if exe:
        b = cremi_cli.balance()
        line(b is not None, "cremi CLI signed in", f"{exe[-1]}, balance {b:g} credits" if b is not None
             else f"{exe[-1]}; not signed in or offline: run  cremi login", required=False)
    else:
        line(False, "cremi CLI", "not found: install it from cremi.ai (AI Agents), then  cremi login", required=False)
    try:
        import codex_bridge
        ok, why = codex_bridge.status()[:2]
        line(ok, "Codex (ChatGPT) for the creative steps", why if not ok else "signed in", required=False)
    except Exception as e:  # optional part: never block the doctor
        line(False, "Codex (ChatGPT) for the creative steps", type(e).__name__, required=False)
    print("all required parts work" if not FAIL else f"NOT ready: {', '.join(FAIL)} - run  python3 "
          f"{os.path.join(HERE, 'setup.py')}  (it is safe to run again)")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
