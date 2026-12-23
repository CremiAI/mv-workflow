"""Choreography library: schema `dance-lib/1`, source rules (free licenses ONLY), risk levels, validation, JSONL
read/write, BPM filter (including half/double tempo) and search. Standard library, $0, no network. Field format:
references/library-schema.md.

Rule (2026-11-30): only take choreography with no copyright strings attached — free-license stock (Mixkit Free,
Pexels, Pixabay), Wikimedia Commons CC0 / CC BY / public domain (with credit), or self-filmed. NO creator TikTok,
Instagram or YouTube.
"""
import contextlib
import hashlib
import json
import os
import re
import tempfile
import time
import urllib.parse

SCHEMA = "dance-lib/1"
SOURCE_KINDS = ("stock", "wikimedia", "self-filmed")
RISK_LEVELS = ("low", "medium", "high")
TEMPO_SOURCES = ("motion", "audio", "manual", "from-bpm")
STATUSES = ("pending-download", "pending-processing", "ready")   # metadata added → downloaded (approved) → depth/pose done, original deleted
TEMPO_FACTORS = (1.0, 0.5, 2.0)   # a 128 BPM song matches a 64 entry (×2) or a 256 one (×0.5) — half-time / double-time dancing
# Creator platforms: banned as a source (page link, file link and credit — e.g. a YouTube video imported into Commons)
BANNED_HOSTS = ("tiktok.com", "instagram.com", "youtube.com", "youtu.be", "facebook.com", "fb.watch", "x.com",
            "twitter.com", "douyin.com", "bilibili.com", "kuaishou.com", "snapchat.com", "threads.net")
# CHOREOGRAPHY rights are separate from the VIDEO license: the Commons uploader owns the video, not the performer's
# dance ⇒ from Commons only folk / traditional dance is accepted (public-domain choreography). Stock: the agency holds
# model releases.
CHOREO_RIGHTS = {"stock": ("stock-released",), "wikimedia": ("folk",), "self-filmed": ("own-choreo", "licensed")}
STOCK_LICENSES = ("Mixkit Stock Video Free License", "Pexels License", "Pixabay Content License")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")


def banned_host(text):
    """Name of a banned platform found in a url/credit string, or None."""
    for m in re.finditer(r"https?://[^\s\"'<>]+", text or ""):
        h = (urllib.parse.urlparse(m.group(0)).hostname or "").lower()
        for d in BANNED_HOSTS:
            if h == d or h.endswith("." + d):
                return d
    return None


def license_ok(kind, license):
    """(valid?, needs credit?) for the source kind."""
    g = (license or "").strip()
    G = g.upper()
    if kind == "stock":
        return g in STOCK_LICENSES, False
    if kind == "wikimedia":
        if G.startswith("CC0") or G.startswith("PUBLIC DOMAIN") or G.startswith("PD"):
            return True, False
        if re.match(r"^CC BY \d(\.\d)?$", G):          # CC BY 2.0/3.0/4.0 — NOT SA, NC, ND
            return True, True
        return False, False
    return g == "self-filmed", False


def risk_floor(entry):
    """(floor level, reason). The user may only RAISE it, never lower it."""
    n = entry["source"]
    if n["kind"] == "self-filmed":
        return ("low", "self-filmed, the dancer gave written consent") if n.get("dancer_consent") is True else \
            ("medium", "self-filmed but the dancer's written consent is not recorded")
    if license_ok(n["kind"], n.get("license"))[1]:
        return "medium", "CC BY: credit the author when publishing; the person in the video is real — use depth/pose only"
    return "low", f"{n.get('license')}: commercial use, no attribution needed; keep depth/pose only, not the original video"


def check(entry):
    """List of errors (empty = valid)."""
    errors = []
    if entry.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    if not _SLUG.match(str(entry.get("id", ""))):
        errors.append("id: lowercase letters, digits, hyphens, ≤ 48 characters")
    n = entry.get("source") or {}
    if n.get("kind") not in SOURCE_KINDS:
        errors.append(f"source.kind ∈ {SOURCE_KINDS} (free-license stock · wikimedia CC0/CC BY/PD · self-filmed)")
    else:
        ok, needs_credit = license_ok(n["kind"], n.get("license"))
        if not ok:
            errors.append(f"source.license '{n.get('license')}' is not accepted for source {n['kind']} "
                       f"(stock: {', '.join(STOCK_LICENSES)} · wikimedia: CC0, CC BY x.y, public domain — "
                       f"no SA/NC/ND · self-filmed: 'self-filmed')")
        if n.get("choreo") not in CHOREO_RIGHTS[n["kind"]]:
            errors.append(f"source.choreo ∈ {CHOREO_RIGHTS[n['kind']]} for source {n['kind']} (rights to the dance, separate "
                       f"from the video license — Commons accepts folk/traditional dance only)")
        if needs_credit and not str(n.get("credit") or "").strip():
            errors.append("CC BY needs source.credit (the author attribution line)")
        if n["kind"] != "self-filmed" and not (n.get("url") and n.get("license_url") and n.get("retrieved")):
            errors.append("an external source needs source.url (video page), source.license_url (the license page you "
                       "read), source.retrieved")
    banned = banned_host(" ".join(str(n.get(k) or "") for k in ("url", "file_url", "credit")))
    if banned:
        errors.append(f"source from {banned} — BANNED (creator video from social media, including copies re-imported into Commons)")
    if not str(entry.get("author") or "").strip():
        errors.append("author: required (write 'unknown' if you do not know)")
    status = entry.get("status", "ready")
    if status not in STATUSES:
        errors.append(f"status ∈ {STATUSES}")
    bpm = entry.get("bpm")
    if (status == "ready" or bpm is not None) and (not isinstance(bpm, (int, float)) or not 40 <= bpm <= 250):
        errors.append("bpm: a number in 40–250")
    if status == "ready" and entry.get("bpm_source") not in TEMPO_SOURCES:
        errors.append(f"bpm_source ∈ {TEMPO_SOURCES}")
    if not isinstance(entry.get("duration_s"), (int, float)) or entry["duration_s"] <= 0:
        errors.append("duration_s: a number > 0")
    if not isinstance(entry.get("dancers"), int) or entry["dancers"] < 1:
        errors.append("dancers: an integer ≥ 1")
    for k in ("energy", "difficulty"):
        if entry.get(k) not in (1, 2, 3, 4, 5):
            errors.append(f"{k}: an integer 1–5")
    styles = entry.get("styles")
    if not styles or not isinstance(styles, list) or not all(isinstance(x, str) and _SLUG.match(x) for x in styles):
        errors.append("styles: a list of ≥ 1 slug (e.g. ['hiphop','kpop'])")
    ec = entry.get("eight_count") or {}
    if status == "ready" and (not isinstance(ec.get("start_s"), (int, float)) or ec["start_s"] < 0 or
                             not isinstance(ec.get("n_phrases"), int) or ec["n_phrases"] < 0):
        errors.append("eight_count: {start_s ≥ 0, n_phrases ≥ 0}")
    if entry.get("risk") not in RISK_LEVELS:
        errors.append(f"risk ∈ {RISK_LEVELS}")
    elif not errors and RISK_LEVELS.index(entry["risk"]) < RISK_LEVELS.index(risk_floor(entry)[0]):
        errors.append(f"risk '{entry['risk']}' is below the floor '{risk_floor(entry)[0]}' ({risk_floor(entry)[1]})")
    return errors


def eight_count_from_bpm(bpm, duration_s, start_s=0.0):
    """Number of whole eight-counts when only the BPM is known (beats not measured yet)."""
    return max(0, int((duration_s - start_s) // (8 * 60.0 / bpm)))


def make_entry(id, source, author, duration_s, dancers, styles, energy, difficulty, bpm=None, name=None,
            bpm_source="manual", eight_count=None, risk=None, note=""):
    """Build a valid entry. `source` = {kind, platform, license, url, file_url, license_url, credit, retrieved,
    license_quote, bytes, file, dancer_consent}. No bpm yet ⇒ status 'pending-download' (ingest-library.py measures it
    later). risk None ⇒ the floor. Raises ValueError with every error."""
    entry = {"schema": SCHEMA, "id": id, "name": name or id, "status": "ready" if bpm else "pending-download",
           "source": {k: v for k, v in source.items() if v is not None}, "author": author,
           "bpm": round(float(bpm), 2) if bpm else None, "bpm_source": bpm_source if bpm else None,
           "duration_s": round(float(duration_s), 3), "dancers": dancers, "styles": sorted(set(styles)),
           "energy": energy, "difficulty": difficulty,
           "eight_count": eight_count or ({"start_s": 0.0, "n_phrases": eight_count_from_bpm(bpm, duration_s), "source": "from-bpm"}
                              if bpm else None),
           "note": note, "added_at": time.strftime("%Y-%m-%dT%H:%M")}
    if entry["source"].get("kind") not in SOURCE_KINDS:
        raise ValueError("; ".join(check({**entry, "risk": "high"})))
    floor, reasons = risk_floor(entry)
    entry["risk"], entry["risk_reason"] = risk or floor, reasons
    errors = check(entry)
    if errors:
        raise ValueError("; ".join(errors))
    return entry


# ---------- JSONL ----------

def jsonl_path(meta_dir):
    return os.path.join(meta_dir, "library.jsonl")


def read(meta_dir):
    p = jsonl_path(meta_dir)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write(meta_dir, entries):
    """Atomic write (temp file, then replace), sorted by id ⇒ tidy git diffs."""
    os.makedirs(meta_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=meta_dir, prefix=".library.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for m in sorted(entries, key=lambda m: m["id"]):
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, jsonl_path(meta_dir))


@contextlib.contextmanager
def lock(folder):
    """Exclusive read-modify-write lock (two ingest processes running in parallel). The lock file lives in the system
    temp folder, not in the repo. Windows has no fcntl ⇒ no lock (one person, one process)."""
    p = os.path.join(tempfile.gettempdir(), "dance-lib-" + hashlib.sha1(os.path.abspath(folder).encode()).hexdigest()[:12])
    with open(p, "a+") as f:
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        except ImportError:
            pass
        yield


def add(meta_dir, entry):
    with lock(meta_dir):
        entries = read(meta_dir)
        if any(m["id"] == entry["id"] for m in entries):
            raise ValueError(f"id '{entry['id']}' is already in the library")
        write(meta_dir, entries + [entry])


def update(meta_dir, entry):
    with lock(meta_dir):
        entries = read(meta_dir)
        if not any(m["id"] == entry["id"] for m in entries):
            raise ValueError(f"no id '{entry['id']}'")
        write(meta_dir, [entry if m["id"] == entry["id"] else m for m in entries])
