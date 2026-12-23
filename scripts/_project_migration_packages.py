"""Pre-0.15.0 names used by the optional packages (dance-to-video, sketch-to-video) inside mv/<slug>/.

Data only; scripts/_project_migration.py merges these into its FILES / PATTERNS / JSON tables. Same spec format:
"keys" (rename at any depth), "values" ({new key: {old: new}}), "nested" ({key: {old: new}} inside that key's object or
list of objects), "str_subs" ([(regex, replacement)] on every string value).
"""

# old relative path -> new relative path; folders first, then files inside the (already renamed) folder
FILES = {
    "nhay": "dance",
    "dance/khoi.json": "dance/blocks.json",
    "dance/vu-dao.json": "dance/choreo.json",
    "dance/vu-dao.depth.mp4": "dance/choreo.depth.mp4",
    "dance/gen-kho.md": "dance/dry-run.md",
    "dance/ke-hoach-ab.md": "dance/ab-plan.md",
    "dance/bao-gia.json": "dance/quotes.json",
    "dance/bao-gia.md": "dance/cost-table.md",
    "dance/.giu-cho": "dance/.placeholders",
    "dance/qa/nhay.md": "dance/qa/dance.md",
    "dance/qa/chon.json": "dance/qa/picks.json",
    "dance/qa/mu": "dance/qa/blind",
    "dance/qa/blind/.khoa.json": "dance/qa/blind/.key.json",
    "reel/moc-cat.json": "reel/cut-plan.json",
    "reel/ke-hoach-cat.md": "reel/cut-plan.md",
    "reel/khuon.json": "reel/layout.json",
    "reel/to": "reel/sheets",
    "reel/sheets/.chu": "reel/sheets/.labels",
    "reel/khung": "reel/frames",
    "reel/prompts/lenh-anh.sh": "reel/prompts/image-commands.sh",
    "qa/cat-phach.json": "qa/beat-cuts.json",
    "qa/cat-phach.md": "qa/beat-cuts.md",
    "audio/NGUON.txt": "audio/SOURCE.txt",  # the user's note on where the song came from (dance Suno guide)
}

_LAYOUT = {"canh-nhau": "side-by-side", "chong-depth": "overlay-depth", "chong": "overlay", "nhac": "music"}
_REF = (r"khoi-(\d+)\.(canh-nhau|chong-depth|chong|nhac)\.", lambda m: f"block-{m[1]}.{_LAYOUT[m[2]]}.")

# (folder, regex on the file name, replacement) for numbered / per-setup files
PATTERNS = [
    ("dance/ref", *_REF),
    ("dance/previs", r"^khoi-(\d+)\.previs\.sach\.mp4$", r"block-\1.previs.clean.mp4"),
    ("dance/previs", r"^khoi-(\d+)\.previs\.mp4$", r"block-\1.previs.mp4"),
    ("dance", r"^tu-quay", "self-filmed"),
    ("dance", r"\.dong-bo\.mp4$", ".synced.mp4"),
    ("clips", r"^khoi-(\d+)\.mp4$", r"block-\1.mp4"),
    ("reel/sheets", r"^(.+)-khung\.png$", r"\1-framed.png"),
    ("reel/prompts", r"^to-(.+)\.txt$", r"sheet-\1.txt"),
]

_PROVENANCE = {"goi": "package", "goi_version": "package_version"}
_BLOCK_VALUES = {
    "kind": {"nhay": "dance", "hat": "sing", "bo": "skip", "tu-quay": "self-filmed"},
    "size": {"toan": "full", "trung": "medium", "can": "close", "rong": "wide"},
    "angle": {"ngang": "eye-level", "cao": "high", "thap": "low"},
    "camera": {"tinh": "static", "day-vao": "push-in", "keo-ra": "pull-out", "xoay-phai": "orbit-right",
               "xoay-trai": "orbit-left", "cau-len": "crane-up", "lia-ngang": "truck", "cam-tay": "handheld"},
}
_PATH_SUBS = [(r"nhay/ref/" + _REF[0], lambda m: f"dance/ref/" + _REF[1](m)),
              (r"^nhay/", "dance/"), (r"^clips/khoi-(\d+)\.mp4$", r"clips/block-\1.mp4"), (r"^khoi-(\d+)$", r"block-\1")]

JSON = {
    "dance/blocks.json": {
        "keys": {**_PROVENANCE, "khoi": "blocks", "vu_dao": "choreo", "ke_hoach": "plan", "loai": "kind",
                 "lech_s": "offset_s", "so_nguoi": "dancers", "nang_luong": "energy", "bpm_bai": "song_bpm",
                 "phach_vu_dao_can": "choreo_beats_needed", "cau_vu_dao_can": "choreo_phrases_needed",
                 "tran_s": "cap_s", "canh_bao": "warnings", "phach": "n_beats", "dai_s": "length_s",
                 "vd_t0": "choreo_t0", "vd_t1": "choreo_t1", "toc": "speed", "lech_ms": "offset_ms",
                 "lech_cat_ms": "cut_offset_ms", "ket_tay_cao": "ends_arms_up", "nhan": "labels", "co": "size",
                 "goc": "angle", "may": "camera", "phach_dau": "first_beat", "mo_ta": "description", "quay": "turn"},
        "values": _BLOCK_VALUES, "str_subs": _PATH_SUBS,
    },
    "dance/choreo.json": {
        "keys": {**_PROVENANCE, "doan": "segments", "can_cau": "phrases_needed", "bpm_bai": "song_bpm",
                 "ung_vien": "candidates", "loai": "kind", "so_cau": "n_phrases", "thieu": "missing",
                 "dai_s": "length_s", "canh_bao": "warnings", "he_so": "factor", "toc_do": "speed", "ra_t0": "out_t0",
                 "ra_t1": "out_t1", "clip_dai_s": "clip_length_s", "bat_dau_s": "start_s",
                 "bpm_quy_doi": "bpm_converted", "cat_t0": "cut_t0", "cat_t1": "cut_t1", "dem_8": "eight_count",
                 "do_dai_s": "duration_s", "lech_pt": "offset_pct", "muc_kho": "difficulty", "nang_luong": "energy",
                 "noi": "joins", "phong_cach": "styles", "rui_ro": "risk", "so_nguoi": "dancers",
                 "trang_thai": "status", "ten": "name", "nguon": "source", "tac_gia": "author", "goc": "original"},
        "values": {}, "str_subs": _PATH_SUBS,
    },
    "dance/jobs.jsonl": {"keys": {"khoi": "block", "bo_cuc": "layout", "lan": "takes"},
                         "values": {"layout": {k: v for k, v in _LAYOUT.items() if k != "nhac"}},
                         "str_subs": _PATH_SUBS},
    # merged into the main workflow's edit/edl.json spec (join-blocks.py writes it for dance projects)
    "edit/edl.json": {"keys": {"nguon": "source", "loai": "kind", "src_du_kien": "planned_src"},
                      "values": {"kind": {"nhay": "dance", "hat": "sing"},
                                 "source": {"dance-to-video/noi-khoi": "dance-to-video/join-blocks"}},
                      "str_subs": _PATH_SUBS},
    "assets/assets.json": {"keys": {"nguon": "source", "trang_phuc": "outfit", "trang_diem": "makeup"}, "values": {}},
    # user-written: without it plan-cuts.py would read every shot as 1 beat
    "reel/shot-list.json": {
        "keys": {"y": "idea", "boi_canh": "setting", "khuon_final": "final_aspect", "phong_cach_to": "sheet_style",
                 "cua_so": "window", "tu_s": "from_s", "ten": "name", "may": "camera", "ong_kinh": "lens",
                 "do_cao": "height", "chuyen_dong": "movement", "hanh_dong": "action", "ghi_chu": "note",
                 "so_do": "diagram", "giay": "seconds", "phach": "n_beats", "giu": "hold", "thong_so": "settings"},
        "values": {},
    },
    "reel/cut-plan.json": {
        "keys": {**_PROVENANCE, "phach": "n_beats", "phach_dau": "first_beat", "dai": "length", "giu": "hold",
                 "canh_bao": "warnings", "chu_ky_s": "period_s", "shot_toi_da_s": "max_shot_s",
                 "bo_dau_s": "head_trim_s", "so_lan": "uses", "giay_dung": "seconds_used", "giay_clip": "clip_seconds",
                 "cua_so": "window", "tu_s": "from_s", "giay": "seconds", "ten": "name"},
        "values": {},
    },
    "reel/layout.json": {"keys": {"nhan": "labels", "o": "panels"},
                         "nested": {"panels": {"labels": "label", "panels": "panel"}}},
}
