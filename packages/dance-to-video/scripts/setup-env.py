"""Check / install the dance-to-video package's OWN environment. Standard library. Does not touch the repo's .venv,
the system or ~/.claude.

  python3 -I packages/dance-to-video/scripts/setup-env.py            # check (no network): what is missing, disk use
  python3 -I packages/dance-to-video/scripts/setup-env.py install    # install what is missing (network: PyPI, GitHub, HF, Google)

Installs into (gitignored):
  .packages-venv/dance-to-video   Python 3.13 venv (uv if present, otherwise python3.13/3.12/3.11 -m venv) + the
                                  package's requirements.txt — ~1.2 GB
  .packages-cache/dance-to-video  Video-Depth-Anything (GitHub, Apache-2.0) pinned to a commit — 16 MB
                                  hf/ Video-Depth-Anything-Small weights (Hugging Face) — 116 MB
                                  models/ pose_landmarker_{lite,full,heavy}.task (Google, Apache-2.0) — 46 MB, sha256 checked
Exit: 0 complete · 3 something missing (run `install`) · 1 install error.
"""
import os
import shutil
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths as D  # noqa: E402

VDA_GIT = "https://github.com/DepthAnything/Video-Depth-Anything"
VDA_COMMIT = "4f5ae23172ba60fd7bc11ef671cca678842c7072"
HF_REPO, HF_FILE = "depth-anything/Video-Depth-Anything-Small", "video_depth_anything_vits.pth"
POSE_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_{0}/float16/latest/" \
           "pose_landmarker_{0}.task"
POSE_SHA = {"lite": "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
            "full": "4eaa5eb7a98365221087693fcc286334cf0858e2eb6e15b506aa4a7ecdcec4ad",
            "heavy": "64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b"}
REQ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "requirements.txt")
IMPORTS = "import torch, torchvision, cv2, numpy, mediapipe, librosa, einops, easydict, huggingface_hub, beat_this"


def _sha(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def _weights_path():
    for root, _, files in os.walk(D.HF_HOME):
        if HF_FILE in files and "Video-Depth-Anything-Small" in root:
            return os.path.join(root, HF_FILE)
    return None


def check():
    py = D.venv_python()
    status = {"venv": os.path.exists(py) and _run([py, "-c", IMPORTS]).returncode == 0}
    g = _run(["git", "-C", D.VDA_CODE, "rev-parse", "HEAD"]) if os.path.isdir(D.VDA_CODE) else None
    status["vda_code"] = bool(g and g.stdout.strip() == VDA_COMMIT)
    status["vda_weights"] = _weights_path() is not None
    for m, sha in POSE_SHA.items():
        p = os.path.join(D.POSE_MODELS, f"pose_landmarker_{m}.task")
        status[f"pose_{m}"] = os.path.exists(p) and _sha(p) == sha
    return status


def install():
    py = D.venv_python()
    if not os.path.exists(py):
        if shutil.which("uv"):
            subprocess.run(["uv", "venv", "--python", "3.13", D.VENV], check=True)
        else:
            base = next((shutil.which(x) for x in ("python3.13", "python3.12", "python3.11") if shutil.which(x)), None)
            if not base:
                sys.exit("needs Python 3.11–3.13 (torch has no build for newer Python yet) or uv")
            subprocess.run([base, "-m", "venv", D.VENV], check=True)
    if _run([py, "-c", IMPORTS]).returncode:
        cmd = ["uv", "pip", "install", "--python", py, "-r", REQ] if shutil.which("uv") else \
            [py, "-m", "pip", "install", "-r", REQ]
        subprocess.run(cmd, check=True)
    if not os.path.isdir(os.path.join(D.VDA_CODE, ".git")):
        os.makedirs(D.CACHE, exist_ok=True)
        subprocess.run(["git", "clone", "--filter=blob:none", VDA_GIT, D.VDA_CODE], check=True)
    subprocess.run(["git", "-C", D.VDA_CODE, "checkout", "-q", VDA_COMMIT], check=True)
    if not _weights_path():
        subprocess.run([py, "-c", f"from huggingface_hub import hf_hub_download as h; h('{HF_REPO}', '{HF_FILE}')"],
                       check=True, env={**os.environ, "HF_HOME": D.HF_HOME})
    os.makedirs(D.POSE_MODELS, exist_ok=True)
    for m, sha in POSE_SHA.items():
        p = os.path.join(D.POSE_MODELS, f"pose_landmarker_{m}.task")
        if os.path.exists(p) and _sha(p) == sha:
            continue
        urllib.request.urlretrieve(POSE_URL.format(m), p + ".part")  # noqa: S310
        if _sha(p + ".part") != sha:
            os.remove(p + ".part")
            sys.exit(f"pose_landmarker_{m}.task has the wrong sha256 — did Google change the model? Update POSE_SHA after checking.")
        os.replace(p + ".part", p)


def _disk_usage(p):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs
               if not os.path.islink(os.path.join(r, f))) if os.path.isdir(p) else 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["install"]:
        try:
            install()
        except subprocess.CalledProcessError as e:
            print(f"ERROR while installing: {e}", file=sys.stderr)
            return 1
    status = check()
    for k, v in status.items():
        print(f"  {'✓' if v else '✗'} {k}")
    print(f"disk use: venv {_disk_usage(D.VENV) / 1e9:.2f} GB · cache {_disk_usage(D.CACHE) / 1e6:.0f} MB "
          f"({os.path.relpath(D.VENV, D.ROOT)}, {os.path.relpath(D.CACHE, D.ROOT)})")
    if all(status.values()):
        print(f"complete. PY={os.path.relpath(D.venv_python(), D.ROOT)}")
        return 0
    print("something missing ⇒ python3 -I packages/dance-to-video/scripts/setup-env.py install")
    return 3


if __name__ == "__main__":
    sys.exit(main())
