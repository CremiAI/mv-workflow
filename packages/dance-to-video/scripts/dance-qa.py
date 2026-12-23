"""Stage ⑥ — DANCE QA: score the output clips of each dance block. $0, local.

  python3 -I $S/dance-qa.py mv/<slug> [--blocks 2,3] [--blind]                  # downloaded clips (dance/jobs.jsonl + manifest)
  python3 -I $S/dance-qa.py mv/<slug> --blocks 2 --clip a.mp4,b.mp4 [--note "…"]   # any clips (testing / manual comparison)

Each clip: pose (pose.py, package venv) → movement match against the original choreography per eight-count (joint
angles, _dance_qa) · energy · bounce on the beat · taste flags (ends with arms raised + static camera, phrases with
little movement / standing still) · shot size + cuts vs the shot plan · cuts off the beat (cut detection:
packages/_shared/beat_cut_qa). Writes dance/qa/<id>.json, dance/qa/dance.md, dance/qa/picks.json (★ per block — read
by join-blocks.py). --blind: blind copies dance/qa/blind/X1.mp4… + .key.json for human eyes. Exit 0 · 2 some clip
failed · 1 error.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _dance_project as proj  # noqa: E402
import _paths  # noqa: E402
import _join_blocks as N  # noqa: E402
import _block_qa as block_qa  # noqa: E402
import _dance_qa as Q  # noqa: E402
import _video  # noqa: E402
import beat_cut_qa as cut_qa  # noqa: E402

POSE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pose.py")


def pose_points(clip, qa_dir, name, dancers):
    out = os.path.join(qa_dir, "pose", f"{name}.pose.mp4")
    p = os.path.splitext(out)[0] + ".points.json"
    if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(clip):
        py = _paths.venv_python()
        if not os.path.exists(py):
            raise SystemExit(f"package venv missing ({py}) — python3 -I {os.path.dirname(POSE)}/setup-env.py")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        r = subprocess.run([py, POSE, clip, "--out", out, "--dancers", str(dancers)], capture_output=True, text=True)
        if r.returncode or not os.path.exists(p):
            raise SystemExit(f"pose.py failed on {clip}: {(r.stderr or r.stdout)[-400:]}")
    return N.read(p, None)


def ref_source(script, library):
    """(join plan, function id → pose.points.json) as in compose-ref.py: library (choreo.json) or your own footage."""
    choreo, cache = script.get("choreo") or {}, {}
    if choreo.get("kind") == "self-filmed":
        v = choreo["video"]
        base = v[:-len(".depth.mp4")] if v.endswith(".depth.mp4") else os.path.splitext(v)[0]
        plan = {"segments": [{"id": os.path.basename(base), "t0": 0.0, "out_t0": 0.0, "out_t1": 1e9, "speed": 1.0}]}
        files = os.path.dirname(base)
    else:
        plan, files = N.read(choreo.get("plan") or "", None), _paths.library(library)[1]
        if not plan:
            raise SystemExit("blocks.json does not point to a choreography plan (choreo.json) — re-run dance-script.py")

    def load_points(i):
        if i not in cache:
            cache[i] = N.read(os.path.join(files, f"{i}.pose.points.json"), None)
        return cache[i]
    return plan, load_points


def edge_motion(clip):
    """Mean change score of the left + right edge strips (12 % of the width) per frame — tells a still camera from a
    moving one."""
    pr = _video.probe(clip)
    w = max(16, int(pr["w"] * 0.12) // 2 * 2)
    _, a = cut_qa.frame_signature(clip, (0, 0, w, pr["h"]))
    _, b = cut_qa.frame_signature(clip, (pr["w"] - w, 0, w, pr["h"]))
    return [(x + y) / 2 for x, y in zip(a, b)]


def list_clips(o, project, blocks):
    if o.clip:
        if len(blocks) != 1:
            raise SystemExit("--clip needs exactly one --blocks")
        return [(os.path.splitext(os.path.basename(c))[0], blocks[0]["i"], c) for c in o.clip.split(",")]
    manifest_map, out = N.manifest(project), []
    wanted = {k["i"] for k in blocks}
    for j in N.read_jsonl(os.path.join(project, "dance", "jobs.jsonl")):
        r = manifest_map.get(j["id"]) or {}
        if j.get("block") in wanted and r.get("status") == "downloaded" and r.get("file"):
            out.append((j["id"], j["block"], os.path.join(project, r["file"])))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--blocks", default=""); parser.add_argument("--clip")
    parser.add_argument("--blind", action="store_true"); parser.add_argument("--note", default="")
    parser.add_argument("--library")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    script = proj.read_script(o.project)
    blocks = proj.pick_blocks(script, o.blocks)
    clips = list_clips(o, o.project, blocks)
    if not clips:
        print("no downloaded clips for these blocks yet — cremi-submit.py poll … --jobs dance/jobs.jsonl --wait",
              file=sys.stderr)
        return 1
    qa_dir = proj.folder(o.project, "qa")
    plan, load_points = ref_source(script, o.library)
    by_index = {k["i"]: k for k in blocks}
    rows = []
    for name, i, clip in clips:
        k = by_index[i]
        d = pose_points(clip, qa_dir, name, script.get("dancers", 1))
        cuts = cut_qa.measure_video_cuts(clip)
        result = block_qa.score(k, block_qa.ref_samples(k, plan, load_points, Q.sample_times(k["beats"], k["t0"])), d, cuts, edge_motion(clip),
                     cut_qa.frame_signature(clip)[1])
        result.update(id=name, file=os.path.relpath(clip, o.project))
        with open(os.path.join(qa_dir, f"{name}.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=1)
        rows.append(result)
        print(f"{name} (block {i}): match {result['mean_score']} · phrases {result['phrases_passed']}/{result['n_phrases']} · "
              f"detected {result['detected']:.0%} · size {result['size_ok']} · "
              f"cuts {result['cuts']['matched']}/{result['cuts']['plan']} · {'PASS' if result['passed'] else 'FAIL'}")
    md = block_qa.write_md(rows, o.note)
    with open(os.path.join(qa_dir, "dance.md"), "w", encoding="utf-8") as f:
        f.write(md)
    if not o.clip:
        with open(os.path.join(qa_dir, "picks.json"), "w", encoding="utf-8") as f:
            json.dump(block_qa.pick_best(rows), f, ensure_ascii=False, indent=1)
    if o.blind:
        blind = proj.folder(o.project, "qa", "blind")
        order = random.sample(rows, len(rows))
        key = {f"X{n}": r["id"] for n, r in enumerate(order, 1)}
        for x, r in zip(key, order):
            shutil.copyfile(os.path.join(o.project, r["file"]), os.path.join(blind, f"{x}.mp4"))
        with open(os.path.join(blind, ".key.json"), "w", encoding="utf-8") as f:
            json.dump(key, f, ensure_ascii=False, indent=1)
        print(f"blind copies: {blind}/X1…X{len(key)}.mp4 — score 1–5 (choreography kept · character · camera · looks) "
              "BEFORE opening .key.json")
    print(f"→ {qa_dir}/dance.md")
    return 0 if all(r["passed"] for r in rows) else 2


if __name__ == "__main__":
    sys.exit(main())
