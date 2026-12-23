"""Upgrade an MV project folder (mv/<slug>/) made before 0.15.0 to the English file names and JSON keys.

Before 0.15.0 the project files had Vietnamese names and keys (du-an.json, so-chi.jsonl, tran_credit, ...). This
module renames them in place, once. It is idempotent: a project that is already English is left alone.

    from _project_migration import migrate_if_needed
    migrate_if_needed("mv/my-song")          # prints one notice line when it changed something

CLI wrapper: scripts/migrate-project.py. Standard library only; $0, touches only files inside the project folder.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _project_migration_packages as _PKG  # noqa: E402  (dance-to-video / sketch-to-video names)

# old relative path -> new relative path (files and folders inside the project)
FILES = {
    "du-an.json": "project.json",
    "so-chi.jsonl": "spend-log.jsonl",
    "concept/soat.md": "concept/review.md",
    "clips/audio/lat.json": "clips/audio/slices.json",
    "frames/noi": "frames/chain",
    "edit/ghep.mp4": "edit/assembled.mp4",
    "qa/to": "qa/sheets",
    "qa/duyet.md": "qa/approvals.md",
    "qa/lam-lai.txt": "qa/redo.txt",
    "qa/cong-dang.md": "qa/publish-gate.md",
    "qa/do-mau.json": "qa/color.json",
    "qa/do-cat.json": "qa/cuts.json",
    "qa/so-mu": "qa/blind-compare",
    "lyrics/vi-tri.json": "lyrics/positions.json",
    # mv-short-studio projects
    "phong-thu.json": "studio.json",
    "clips/audio/doan.wav": "clips/audio/section.wav",
    "frames/nhan-vat.png": "frames/character.png",
    "frames/phong-thu.png": "frames/studio.png",
    "prompts/image/nhan-vat.txt": "prompts/image/character.txt",
    "prompts/image/phong-thu.txt": "prompts/image/studio.txt",
    "bao-gia.md": "quote.md",
    "qa/blind-compare/phieu.md": "qa/blind-compare/ballot.md",
    "qa/blind-compare/.khoa.json": "qa/blind-compare/.key.json",
}

# path fragments inside JSON / scripts after the folder renames above (and the packages' ones)
PATH_SUBS = [(r"\bframes/noi/", "frames/chain/"), (r"\bedit/ghep\.mp4", "edit/assembled.mp4"),
             (r"\breel/khung/", "reel/frames/"), (r"\breel/to/([^\s\"']*?)-khung\.png", r"reel/sheets/\1-framed.png"),
             (r"\breel/to/", "reel/sheets/"), (r"\breel/prompts/to-", "reel/prompts/sheet-"),
             (r"\bframes/nhan-vat\.png", "frames/character.png"), (r"\bframes/phong-thu\.png", "frames/studio.png")]

# per-file JSON changes: "keys" renames dict keys at any depth, "values" maps enum values of the named (new) key
JSON = {
    "project.json": {
        "keys": {"khuon": "template", "tran_credit": "credit_cap", "tran_lich_su": "cap_history", "tao": "created_at",
                 "luc": "at", "buoc": "step", "cu": "old", "moi": "new", "ghi_chu": "note"},
        "values": {"step": {"tao": "create", "tran": "cap", "xem": "status", "xuat": "export", "mv-edit xuat": "mv-edit export"}},
    },
    "spend-log.jsonl": {
        "keys": {"loai": "kind", "lenh": "command", "uoc": "estimate", "nguon": "source"},
        "values": {"kind": {"nop": "charge", "hoan": "refund", "image": "charge"}, "source": {"chi-cremi": "cremi-spend"}},
    },
    "manifest.jsonl": {
        "keys": {"lech_nhep": "lipsync_offset"}, "values": {"status": {"mat": "lost"}},
        "nested": {"lipsync_offset": {
            "bu_ms": "comp_ms", "nguong_ms": "threshold_ms", "cau_ms": "phrase_ms", "cau_r": "phrase_r",
            "cau_mep": "phrase_edge", "cau_p": "phrase_p", "cau_p_n": "phrase_p_n", "am_ms": "syll_ms", "am_r": "syll_r",
            "am_mep": "syll_edge", "tieng_clip_lech_bai_ms": "clip_audio_vs_song_ms", "tieng_clip_r": "clip_audio_r",
            "khung": "frames", "mat_thay": "face_seen", "so_nguon_giong": "n_vocal_sources", "mat_cao": "face_h",
            "mieng_sd": "mouth_sd", "giong": "voiced", "cua_so_s": "window_s", "ca_clip_s": "whole_clip_s",
            "ca_clip_ms": "whole_clip_ms", "ca_clip_r": "whole_clip_r", "doc_duoc": "readable", "ly_do": "reason",
            "giong_tach": "vocals_file", "thuoc": "method", "lat_start_ms": "slice_start_ms"}},
    },
    "edit/edl.json": {
        "keys": {"lat": "slice", "vi": "why", "xuat": "export", "luc": "at"},
        "scale": {"bu_nhep": ("lipsync_comp_ms", 1000)},  # was seconds, now whole milliseconds
        "str_subs": PATH_SUBS,
    },
    "qa/blind-compare/.key.json": {"any_values": {"cua-minh": "ours", "tham-chieu": "reference"}},
    "clips/audio/slices.json": {
        "keys": {"giong_vao_ms": "vocal_start_ms", "canh_ms": "scene_ms", "giu_s": "hold_s", "lang_giua": "mid_silence",
                 "nguon": "source", "cat_luc": "cut_at"},
        "values": {},
    },
    "studio.json": {
        "keys": {"bai": "song", "tu": "from_s", "den": "to_s", "ten": "name", "nhan_vat": "character", "phong": "room",
                 "lat": "slices", "mau": "samples"},
        "values": {"preset": {"phong-thu": "studio"}}, "str_subs": PATH_SUBS,
    },
    "prompts/upload-cache.json": {"keys": {}, "values": {}, "str_subs": PATH_SUBS, "key_subs": True},
    "storyboard.json": {"keys": {"khuon": "template"}, "values": {}},
    "prompts/video/jobs.jsonl": {"keys": {"kieu_noi": "chain_mode", "credit_uoc": "credit_estimate",
                                          "lat_start_ms": "slice_start_ms"}, "values": {}, "str_subs": PATH_SUBS},
    "prompts/image/jobs.jsonl": {"keys": {"credit_uoc": "credit_estimate"}, "values": {}, "str_subs": PATH_SUBS},
    "song.json": {
        "keys": {"noi-suy": "interpolated"},
        "values": {"label_source": {"doan-tu-dong": "auto", "nguoi-chot": "human"},
                   "lyrics_source": {"nguoi-dua": "user"},
                   "line_src": {"noi-suy": "interpolated"}, "src": {"noi-suy": "interpolated", "tai": "ear"}},
    },
}


FILES.update(_PKG.FILES)
PATTERNS = _PKG.PATTERNS
for _rel, _spec in _PKG.JSON.items():
    if _rel in JSON:  # merge with the main workflow's spec for the same file
        _base = JSON[_rel]
        for _part, _val in _spec.items():
            if isinstance(_val, list):
                _base[_part] = _base.get(_part, []) + _val
            elif _part == "values":
                _base.setdefault("values", {}).update({k: {**_base["values"].get(k, {}), **v} for k, v in _val.items()})
            else:
                _base.setdefault(_part, {}).update(_val)
    else:
        JSON[_rel] = _spec


# markdown files whose line-start labels are parsed by scripts (check-concept.py reads brief.md)
TEXT = {
    "brief.md": [
        (r"^(\s*[-*]?\s*)Loại MV:", r"\1MV type:"),
        (r"^(\s*[-*]?\s*)Kịch bản khách:\s*có\b", r"\1Client script: yes"),
        (r"^(\s*[-*]?\s*)Kịch bản khách:\s*không\b", r"\1Client script: no"),
        (r"^(\s*[-*]?\s*)Kịch bản khách:", r"\1Client script:"),
        (r"^(\s*[-*]?\s*)Thế giới:\s*(khoá|khóa)\b", r"\1World: locked"),
        (r"^(\s*[-*]?\s*)Thế giới:\s*mở\b", r"\1World: open"),
        (r"^(\s*[-*]?\s*)Thế giới:", r"\1World:"),
        (r"^(\s*[-*]?\s*)Tên nhân vật:", r"\1Character names:"),
        (r"^(\s*[-*]?\s*)Gốc gác:", r"\1Origin:"),
        (r"^##\s*Ý tưởng \(EN\)", "## Idea (English)"),
        (r"^##\s*Yêu cầu cứng", "## Hard requirements"),
        (r"^##\s*Cấm\b", "## Banned"),
        (r"— từ khoá:", "— keywords:"),
    ],
    # clip decisions table (filter-clips.py reads the Decision column; unknown words count as undecided)
    # written by build-reel-prompts.py (sketch-to-video): image commands pointing at the renamed sheet files
    "reel/prompts/image-commands.sh": PATH_SUBS,
    "qa/approvals.md": [
        (r"\|\s*giu\s*\|", "| keep |"), (r"\|\s*loai\s*\|", "| reject |"), (r"\|\s*lam-lai\s*\|", "| redo |"),
        (r"\bmodel-sai\b", "model-error"), (r"\bsai-danh-tinh\b", "identity-drift"),
        (r"\btrang-phuc-truot\b", "wardrobe-drift"), (r"\bkhac-khung\b", "frame-mismatch"),
    ],
}


def _rewrite_text(path, rules):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    new = text
    for pat, rep in rules:
        new = re.sub(pat, rep, new, flags=re.M | re.I)
    if new == text:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    return True


def _convert(obj, spec):
    """Rename keys / enum values per spec: keys, values {key: {old: new}}, any_values {old: new},
    nested {key: {old: new}} (renames only inside that key's object or list of objects), scale {old_key: (new_key,
    factor)}, str_subs [(regex, replacement)] applied to every string value."""
    keys, values = spec.get("keys", {}), spec.get("values", {})
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in spec.get("scale", {}) and isinstance(v, (int, float)):
                nk, factor = spec["scale"][k]
                out[nk] = int(round(v * factor))
                continue
            nk = keys.get(k, k)
            if spec.get("key_subs"):
                nk = _subs(nk, spec)
            v = _convert(v, spec)
            if nk in spec.get("nested", {}):
                ren = spec["nested"][nk]
                if isinstance(v, dict):
                    v = {ren.get(a, a): b for a, b in v.items()}
                elif isinstance(v, list):
                    v = [{ren.get(a, a): b for a, b in x.items()} if isinstance(x, dict) else x for x in v]
            if isinstance(v, str):
                v = _subs(values.get(nk, {}).get(v, spec.get("any_values", {}).get(v, v)), spec)
            out[nk] = v
        return out
    if isinstance(obj, list):
        return [_convert(x, spec) for x in obj]
    if isinstance(obj, str):
        return _subs(spec.get("any_values", {}).get(obj, obj), spec)
    return obj


def _subs(text, spec):
    for pat, rep in spec.get("str_subs", ()):
        text = re.sub(pat, rep, text)
    return text


def _rewrite_json(path, spec):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.endswith(".jsonl"):
        rows = [json.loads(line) for line in text.split("\n") if line.strip()]  # not splitlines(): U+2028 in a prompt
        conv = [_convert(r, spec) for r in rows]
        if conv == rows:
            return False
        new = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in conv)
    else:
        new = json.dumps(_convert(json.loads(text), spec), ensure_ascii=False, indent=1) + "\n"
        if json.loads(new) == json.loads(text):
            return False
    if new == text:
        return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    return True


MERGE_LEDGERS = {"spend-log.jsonl"}  # both old and new exist ⇒ append, or the cap gate would undercount the spend


def _merge_ledger(src, dst, rel):
    with open(src, encoding="utf-8") as f:
        old_rows = [_convert(json.loads(x), JSON.get(rel, {})) for x in f.read().split("\n") if x.strip()]
    with open(dst, encoding="utf-8") as f:
        new_text = f.read()
    with open(dst, "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in old_rows) + new_text)
    os.remove(src)


def _move(project_dir, old, new, changes):
    src, dst = os.path.join(project_dir, old), os.path.join(project_dir, new)
    if not os.path.exists(src):
        return
    try:
        if not os.path.exists(dst):
            os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
            os.replace(src, dst)
            changes.append(f"{old} -> {new}")
        elif os.path.basename(new) in MERGE_LEDGERS and os.path.isfile(src):
            _merge_ledger(src, dst, new)
            changes.append(f"{old} merged into {new}")
        else:
            changes.append(f"{old} NOT moved: {new} exists too — merge them by hand")
    except (OSError, ValueError) as e:  # a locked file (Windows) must not stop the money gate
        changes.append(f"{old} -> {new} failed ({e})")


def migrate(project_dir):
    """Rename old files and keys. Returns a list of human-readable changes (empty when already English)."""
    changes = []
    for old, new in FILES.items():
        _move(project_dir, old, new, changes)
    for folder, pat, rep in PATTERNS:
        d = os.path.join(project_dir, folder)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            new = re.sub(pat, rep, name)
            if new != name:
                _move(project_dir, f"{folder}/{name}", f"{folder}/{new}", changes)
    for rel, spec in JSON.items():
        p = os.path.join(project_dir, rel)
        try:
            if os.path.isfile(p) and _rewrite_json(p, spec):
                changes.append(f"{rel}: English keys")
        except (OSError, ValueError) as e:
            changes.append(f"{rel}: not migrated ({e})")
    for rel, rules in TEXT.items():
        p = os.path.join(project_dir, rel)
        try:
            if os.path.isfile(p) and _rewrite_text(p, rules):
                changes.append(f"{rel}: English labels")
        except OSError as e:
            changes.append(f"{rel}: not migrated ({e})")
    return changes


def migrate_if_needed(project_dir, stream=None):
    """Migrate a pre-0.15 project (no-op when already English); print one notice line when something changed."""
    if not project_dir or not os.path.isdir(project_dir):
        return []
    changes = migrate(project_dir)
    if changes:
        print(f"notice: upgraded pre-0.15 project {project_dir} to English names: {'; '.join(changes)}",
              file=stream or sys.stderr)
    return changes
