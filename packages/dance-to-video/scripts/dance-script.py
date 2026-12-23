"""Stage ③a — PREVIS SCRIPT: music → beat grid → sing/dance segments on eight-count boundaries → 4×8 blocks (≤ 15 s)
→ place the choreography on each block → camera plan per block (shot size, movement, cuts on bar lines). $0, standard
library only.

  python3 -I $S/dance-script.py mv/<slug> [--choreo mv/<slug>/dance/choreo.json | --self-filmed <video> --offset <s>] \
      [--sing verse,pre-chorus] [--skip intro,outro] [--from 0] [--to 60] [--long-take 3] [--energy 4] [--dancers 1]

Reads mv/<slug>/song.json (mv-song-analysis). Writes mv/<slug>/dance/blocks.json (read by previs.py, compose-ref.py,
cost-table.py) + dance/shot-plan.md (★ you review it). No choreography yet ⇒ prints the pick-choreo.py command with the
exact number of phrases needed. Exit 0 · 2 choreography missing / end pose needs fixing · 1 error.
"""
import argparse
import json
import os
import sys
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _dance_blocks as K  # noqa: E402
import _camera_plan as M  # noqa: E402
import _camera_path as Q  # noqa: E402
import _library as lib  # noqa: E402
import beat_grid  # noqa: E402

SCHEMA = "dance-blocks/1"


def _csv(x):
    return [s.strip() for s in (x or "").split(",") if s.strip()]


def check_end_pose(blocks, choreo, files_dir, period):
    """Last beat of a dance block: 'arms raised' pose in ≥ 60 % of frames ⇒ warning (taste rule: do not end on arms
    raised + a still camera). Only checkable for library choreography that has .pose.points.json."""
    warnings, cache = [], {}
    for k in blocks:
        if k["kind"] != "dance" or "choreo_t1" not in k:
            continue
        samples, hits = 0, 0
        for x in range(6):
            pos = K.clip_position(choreo, k["choreo_t1"] - period * (x + 0.5) / 6)
            p = pos and os.path.join(files_dir, f"{pos[0]}.pose.points.json")
            if not p or not os.path.exists(p):
                continue
            if p not in cache:
                with open(p, encoding="utf-8") as f:
                    cache[p] = json.load(f)
            d = cache[p]
            fps = float(Fraction(str(d["fps"])))
            i = min(len(d["frames"]) - 1, int(pos[1] * fps))
            samples += 1
            hits += K.arms_raised(d["frames"][i])
        k["ends_arms_up"] = bool(samples) and hits / samples >= 0.6
        if k["ends_arms_up"]:
            warnings.append(f"block {k['i']}: the last beat is an ARMS RAISED pose ({hits}/{samples} samples) — re-run "
                            "with --skip-phrases 1 (shift the choreography by one phrase), change the choreography "
                            "section, or cut to another angle before the last beat (taste: do not end on arms raised "
                            "+ a still camera)")
    return warnings


def write_md(script):
    L = [f"# Dance shot plan — {script['bpm']:g} BPM · {len(script['blocks'])} blocks", "",
         "★ Review: shot size / camera per shot, where sing ↔ dance switch. Cuts land exactly on the first beat of a bar "
         "(a multiple-of-4 beat within the block).",
         ""]
    for k in script["blocks"]:
        L.append(f"## Block {k['i']:02d} · {k['kind'].upper()} · {k['t0']:.2f}–{k['t1']:.2f} s · {k['n_beats']} beats "
                 f"({k['n_beats'] // 8}×8) · {k['length_s']:.2f} s · {'/'.join(k['labels'])}")
        if k["kind"] == "sing":
            L += ["", "SING scene (lip-sync): goes through the mv-video-prompt lane (H3). Switch into/out of dance exactly"
                  " on beat 1 of an eight-count; the next dance block opens with a full-body shot.", ""]
            continue
        if "choreo_t0" in k:
            L.append(f"choreography {k['choreo_t0']:.2f}–{k['choreo_t1']:.2f} s (speed ×{k['speed']:g}, beat drift "
                     f"≤ {k['offset_ms']} ms)" + (" · ⚠ ends with arms raised" if k.get("ends_arms_up") else ""))
        L += ["", "| shot | beats | seconds | size | angle | camera |", "|---|---|---|---|---|---|"]
        L += [f"| {s['shot']} | {s['first_beat'] + 1}–{s['first_beat'] + s['n_beats']} | {s['t0']:.2f}–{s['t1']:.2f} | "
              f"{M.SIZES[s['size']]['name']} | {s['angle']} | {M.MOVES[s['camera']]} |" for s in k["shots"]]
        L.append("")
    L += [f"- ⚠ {c}" for c in script["warnings"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--choreo", help="join plan from pick-choreo.py (default dance/choreo.json when present)")
    g.add_argument("--self-filmed", help="your own choreography video, ALREADY synced to the song (sync.py)")
    parser.add_argument("--offset", type=float, default=0.0, help="song second − own-video second (printed by sync.py)")
    parser.add_argument("--sing", default="", help="section labels that are sing scenes, e.g. verse,pre-chorus")
    parser.add_argument("--skip", default="", help="section labels to skip, e.g. intro,outro")
    parser.add_argument("--from", dest="start", type=float, default=0.0); parser.add_argument("--to", type=float)
    parser.add_argument("--long-take", default="", help="block numbers to shoot as a long take, e.g. 3,5")
    parser.add_argument("--skip-phrases", type=int, default=0,
                    help="skip the first N phrases of the choreography (changes which moves land on block boundaries, e.g. "
                         "when a block ends with arms raised)")
    parser.add_argument("--energy", type=int); parser.add_argument("--dancers", type=int)
    parser.add_argument("--block-beats", type=int, default=32); parser.add_argument("--cap", type=float, default=15.0)
    parser.add_argument("--fps", type=int, default=24); parser.add_argument("--library")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    with open(os.path.join(o.project, "song.json"), encoding="utf-8") as f:
        song = json.load(f)
    grid = beat_grid.read_grid(song)
    bpm = round(60.0 / grid.period, 2)
    roles = {**{x: "sing" for x in _csv(o.sing)}, **{x: "skip" for x in _csv(o.skip)}}
    segments = K.sing_dance_segments(grid, song.get("sections"), roles, o.start, o.to)
    blocks, warnings = K.split_blocks(grid, segments, o.block_beats, o.cap)
    dance_dir = os.path.join(o.project, "dance")
    os.makedirs(dance_dir, exist_ok=True)
    choreo_path = o.choreo or (os.path.join(dance_dir, "choreo.json") if os.path.exists(os.path.join(dance_dir, "choreo.json")) else None)
    choreo, meta_dir, files_dir, energy, dancers = None, *_paths.library(o.library), 3, 1
    if o.self_filmed:
        needed = K.place_choreo(grid, blocks, bpm, "song-synced", offset_s=o.offset)
        source = {"kind": "self-filmed", "video": o.self_filmed, "offset_s": o.offset}
    else:
        if choreo_path:
            with open(choreo_path, encoding="utf-8") as f:
                choreo = json.load(f)
            entry = {m["id"]: m for m in lib.read(meta_dir)}
            used = [entry[d["id"]] for d in choreo["segments"] if d["id"] in entry]
            if used:
                energy = round(sum(m["energy"] for m in used) / len(used))
                dancers = max(m["dancers"] for m in used)
        choreo_bpm = choreo["song_bpm"] if choreo else bpm
        needed = K.place_choreo(grid, blocks, choreo_bpm, choreo_start_s=o.skip_phrases * 8 * 60.0 / choreo_bpm)
        needed["choreo_phrases_needed"] += o.skip_phrases
        source = {"kind": "library", "plan": choreo_path, "video": choreo and choreo.get("video")}
    energy, dancers = o.energy or energy, o.dancers or dancers
    long_takes, prev = {int(x) for x in _csv(o.long_take)}, None
    for k in blocks:
        k["beats"] = [round(b, 4) for b in grid.beats[k["i0"]:k["i1"] + 1]]
        if k["kind"] != "dance":
            prev = None
            continue
        k["shots"] = M.plan(k, energy, dancers, k["i"] in long_takes, prev)
        k["cut_offset_ms"] = Q.cut_offset_ms(k, k["shots"], o.fps)
        prev = k["shots"][-1]
    missing = 0
    if choreo:
        have = choreo["n_phrases"]
        missing = max(0, needed["choreo_phrases_needed"] - have)
        if missing:
            warnings.append(f"the choreography has {have} phrases, the dance blocks need "
                            f"{needed['choreo_phrases_needed']} — re-run pick-choreo.py "
                        f"--phrases-needed {needed['choreo_phrases_needed']}")
        warnings += check_end_pose(blocks, choreo, files_dir, 60.0 / choreo["song_bpm"])
    elif not o.self_filmed:
        warnings.append(f"no choreography yet: python3 -I $S/pick-choreo.py --song {o.project}/song.json --phrases-needed "
                    f"{needed['choreo_phrases_needed']} --out {dance_dir}/choreo.json --render {dance_dir}/choreo.depth.mp4")
    script = {"schema": SCHEMA, "bpm": bpm, "fps": o.fps, "energy": energy, "dancers": dancers, "cap_s": o.cap,
          "choreo": source, **needed, "blocks": blocks, "warnings": warnings}
    with open(os.path.join(dance_dir, "blocks.json"), "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=1)
    with open(os.path.join(dance_dir, "shot-plan.md"), "w", encoding="utf-8") as f:
        f.write(write_md(script))
    for k in blocks:
        print(f"block {k['i']:02d} {k['kind']:5} {k['t0']:7.2f}–{k['t1']:7.2f}s {k['n_beats']:2d} beats {k['length_s']:5.2f}s"
              + (f"  {len(k['shots'])} shot" if k.get("shots") else ""))
    for c in warnings:
        print("  ⚠", c)
    print(f"→ {dance_dir}/blocks.json · {dance_dir}/shot-plan.md")
    return 2 if (missing or (not choreo and not o.self_filmed) or any(k.get("ends_arms_up") for k in blocks)) else 0


if __name__ == "__main__":
    sys.exit(main())
