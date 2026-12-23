"""Download an original choreography video ONLY when the user approves EACH download. Standard library only.

Two steps, one id at a time (there is no batch download command / flag):
  1. request_approval()  → prints source, license, risk, estimated size; creates a single-use approval code, valid for
                    15 minutes, tied to the id + source + estimated size. The command exits 3 (AWAITING APPROVAL) and
                    downloads nothing.
  2. use_code()    → correct code, not expired, source unchanged ⇒ consume the code (delete it), then download.
The agent runs step 2 only after the user says "yes" for EXACTLY that id in the chat. When a person types in a
terminal (TTY), the command asks on the spot: type the code back to download. Only direct links to a FILE (http/https)
or a local file copy — platform pages (TikTok, Instagram, YouTube…) are blocked right at the schema. The original video is
temporary: ingest-library.py deletes it once depth/pose exist.
"""
import hashlib
import json
import os
import secrets
import shutil
import time
import urllib.parse
import urllib.request

from _library import lock

EXPIRY_S = 15 * 60
EST_MBPS = 8.0          # 1080p H.264 ~8 Mbit/s; used when the real size is unknown
CAP_FACTOR = 3.0        # download over 3× the estimate + 20 MB ⇒ abort mid-way (link is not a video, or a big misestimate)
UA = "cremi-mv-workflow-dance-lib/0.1"
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".ogv")


def _pending_path(files_dir):
    return os.path.join(files_dir, ".pending-approvals.json")


def _read_pending(files_dir):
    try:
        with open(_pending_path(files_dir), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write_pending(files_dir, d):
    os.makedirs(files_dir, exist_ok=True)
    with open(_pending_path(files_dir), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def local_path(source):
    """Local file path of the source (file= or a file:// file_url), or None."""
    if source.get("file"):
        return source["file"]
    u = source.get("file_url") or ""
    return urllib.parse.unquote(urllib.parse.urlparse(u).path) if u.startswith("file://") else None


def download_method(source):
    """'copy' (local file) · 'http' (direct link to a file) · None (nothing to download)."""
    if local_path(source):
        return "copy"
    return "http" if urllib.parse.urlparse(source.get("file_url") or "").scheme in ("http", "https") else None


def estimate_size(entry):
    """(bytes, estimate method). Local file or size reported by the source (source.bytes) ⇒ real size; otherwise ⇒
    duration × 8 Mbit/s."""
    p = local_path(entry["source"])
    if p and os.path.isfile(p):
        return os.path.getsize(p), "actual file size"
    if entry["source"].get("bytes"):
        return int(entry["source"]["bytes"]), "size reported by the source"
    return int(entry["duration_s"] * EST_MBPS * 1e6 / 8), f"estimated {entry['duration_s']:.0f} s × {EST_MBPS:g} Mbit/s"


def byte_cap(est_bytes):
    return int(est_bytes * CAP_FACTOR + 20e6)


def _source_fingerprint(entry, size):
    return hashlib.sha256(f"{entry['id']}|{json.dumps(entry['source'], sort_keys=True)}|{size}".encode()).hexdigest()[:16]


def request_approval(files_dir, entry, now=None):
    """Create an approval code for ONE entry; returns the info to print. Replaces an older code for the same id and
    clears expired codes."""
    now = time.time() if now is None else now
    size, estimate_method = estimate_size(entry)
    code = secrets.token_hex(3)
    with lock(files_dir):
        pending = {k: v for k, v in _read_pending(files_dir).items() if v.get("expires", 0) > now}
        pending[entry["id"]] = {"code": code, "expires": now + EXPIRY_S, "fingerprint": _source_fingerprint(entry, size)}
        _write_pending(files_dir, pending)
    return {"id": entry["id"], "code": code, "expires": now + EXPIRY_S, "bytes": size, "estimate_method": estimate_method,
            "download_method": download_method(entry["source"]), "byte_cap": byte_cap(size)}


def use_code(files_dir, entry, code, now=None):
    """Check + CONSUME the code (single use). Raises ValueError when invalid — then nothing may be downloaded."""
    now = time.time() if now is None else now
    with lock(files_dir):
        _use_code(files_dir, entry, code, now)


def _use_code(files_dir, entry, code, now):
    pending = _read_pending(files_dir)
    v = pending.get(entry["id"])
    if not v:
        raise ValueError(f"no approval requested for '{entry['id']}' — run `download {entry['id']}` (without a code) first")
    if v["expires"] <= now:
        pending.pop(entry["id"])
        _write_pending(files_dir, pending)
        raise ValueError("the code has expired (15 minutes) — request approval again")
    if not secrets.compare_digest(str(code), v["code"]):
        raise ValueError("wrong code for this id")
    if v["fingerprint"] != _source_fingerprint(entry, estimate_size(entry)[0]):
        raise ValueError("the source or size has changed since approval was requested — request approval again")
    pending.pop(entry["id"])
    _write_pending(files_dir, pending)


def dest_path(files_dir, entry):
    p = local_path(entry["source"]) or urllib.parse.urlparse(entry["source"].get("file_url", "")).path
    ext = os.path.splitext(p)[1].lower()
    return os.path.join(files_dir, "originals", entry["id"] + (ext if ext in VIDEO_EXTS else ".mp4"))


def download(entry, dest, method, cap_bytes):
    """Download / copy to `dest`. Returns the bytes written. The only place that touches the network."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    if method == "copy":
        shutil.copyfile(local_path(entry["source"]), tmp)
    elif method == "http":
        req = urllib.request.Request(entry["source"]["file_url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:  # noqa: S310
            n = 0
            while chunk := r.read(1 << 20):
                n += len(chunk)
                if n > cap_bytes:
                    f.close()
                    os.remove(tmp)
                    raise ValueError(f"over the {cap_bytes / 1e6:.0f} MB cap — stopped, file not kept")
                f.write(chunk)
    else:
        raise ValueError("the source has no file to download (needs an http(s) source.file_url or a local source.file)")
    os.replace(tmp, dest)
    return os.path.getsize(dest)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
