#!/usr/bin/env python3
"""Generate the 16:9 keyframes of a project through the cremi CLI, with the same money rule as make_clips.py.

  python3 make_keyframes.py <project_dir> --dry         # which shots, the estimate and the balance; spends nothing
  python3 make_keyframes.py <project_dir>               # every shot with a "prompt" and no "image_url" yet
  python3 make_keyframes.py <project_dir> --only 1,3    # these shots, even if they have an image (a redo)

Settings come from project.json "image" (all optional): {"model": "gpt-image-2.6-sunburst", "quality": "high",
"resolution": "2K", "aspect_ratio": "16:9", "refs": [character sheet URL(s)], "credits_per_image": 12}; a shot can add
its own "refs". Up to 3 images run at once. Each finished image is written back to its shot ("image_url",
"keyframe_file" = build/keyframes/NN_name[_vK].png) and its credits to credits.jsonl.

A submit with no clear answer (a timeout) is never sent again: the batch's balance before/after says whether it was
charged, the shot goes into build/keyframes/unknown.json, and the image will appear in the user's Cremi Assets.
--only N on that shot is the explicit "pay for a new try".

Credit cap (v2.2): nothing is submitted unless project.json has a `credit_cap` and the whole batch fits under it
(credit_cap.py; exit 3 = no cap, exit 4 = over the cap).
"""
import json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402
import cremi_cli as C  # noqa: E402
import credit_cap as CAP  # noqa: E402
import library  # noqa: E402

UNKNOWN = "build/keyframes/unknown.json"
LOCK = threading.Lock()


def out_path(s):
    v = s.get("version", 1)
    return f"build/keyframes/{s['n']:02d}_{s['name']}{'_v%d' % v if v > 1 else ''}.png"


def settings(P):
    i = P.get("image", {})
    return {"model": i.get("model", "gpt-image-2.6-sunburst"), "quality": i.get("quality", "high"),
            "resolution": i.get("resolution", "2K"), "aspect_ratio": i.get("aspect_ratio", "16:9"),
            "refs": list(i.get("refs", [])), "cost": i.get("credits_per_image", 12)}


def command(s, cfg):
    a = ["image", s["prompt"], "--model", cfg["model"], "--aspect-ratio", cfg["aspect_ratio"],
         "--resolution", cfg["resolution"], "--quality", cfg["quality"], "-o", out_path(s), "--timeout", "300"]
    refs = cfg["refs"] + list(s.get("refs", []))
    return a + (["--reference", *refs] if refs else [])


def record(n, url, path):
    """Write the new keyframe onto its shot in project.json (re-read first: other jobs write too)."""
    with LOCK:
        P = json.load(open("project.json", encoding="utf-8"))
        for s in P["shots"]:
            if s["n"] == n:
                s["image_url"], s["keyframe_file"] = url, path
        with open("project.json", "w", encoding="utf-8") as f:
            json.dump(P, f, indent=1, ensure_ascii=False)


def one(s, cfg):
    kind, info = C.classify(C.call(command(s, cfg), 380), "image")
    if kind == C.OK and info["url"]:
        record(s["n"], info["url"], out_path(s))
        library.spend(".", info["charged"] or cfg["cost"], f"keyframe #{s['n']} {s['name']} ({cfg['model']} "
                      f"{cfg['quality']} {cfg['resolution']})", info["task"])
        return s["n"], "ok", info
    if kind == C.OK:                                   # the CLI stopped waiting: a task id but no image yet
        kind, info = C.UNKNOWN, dict(info, why=f"still rendering, task {info['task']}")
    return s["n"], kind, info


def main(argv):
    _env.ensure()
    shown = argv[0]
    os.chdir(os.path.abspath(argv[0]))
    a = argv[1:]
    only = {int(x) for x in a[a.index("--only") + 1].split(",")} if "--only" in a else None
    P = json.load(open("project.json", encoding="utf-8"))
    cfg = settings(P)
    os.makedirs("build/keyframes", exist_ok=True)
    unknown = json.load(open(UNKNOWN, encoding="utf-8")) if os.path.exists(UNKNOWN) else {}
    todo = [s for s in P["shots"] if s.get("prompt") and (s["n"] in only if only else not s.get("image_url"))]
    stuck = [s for s in todo if str(s["n"]) in unknown and not only]
    todo = [s for s in todo if s not in stuck]
    for s in todo:                                    # --only N on a stuck shot = the user's explicit new try
        unknown.pop(str(s["n"]), None)
    for s in stuck:
        print(f"#{s['n']} {s['name']}: an earlier submit got no clear answer; look in your Cremi Assets first "
              f"(to pay for a new try: --only {s['n']})")
    print(f"{len(todo)} keyframe(s) with {cfg['model']} {cfg['quality']} {cfg['resolution']} -> about "
          f"{len(todo) * cfg['cost']} credits")
    before = C.balance()
    if "--dry" in a or not todo:
        print(f"balance now: {before:g} credits" if before is not None else "balance: could not read it")
        print(CAP.status("."))
        for s in todo:
            print(f"  #{s['n']:02d} {s['name']:<24} {s['prompt'][:100]}")
        return 0
    CAP.check(".", len(todo) * cfg["cost"], f"{len(todo)} keyframe(s)")
    with ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(lambda s: one(s, cfg), todo))
    bad = [(n, k, i) for n, k, i in results if k != "ok"]
    for n, k, i in results:
        print(f"#{n} {'done' if k == 'ok' else k}: {i.get('url') or i.get('why', '')[:160]}")
    unclear = [n for n, k, _ in bad if k == C.UNKNOWN]
    if unclear:
        after = C.balance()
        paid = sum(i["charged"] or cfg["cost"] for _, k, i in results if k == "ok")
        extra = None if before is None or after is None else round(before - after - paid, 2)
        for n in unclear:
            unknown[str(n)] = {"why": dict((x, z) for x, _, z in bad)[n]["why"], "before": before, "after": after}
        if extra and extra > 0:
            library.spend(".", extra, f"keyframes {unclear}: submit got no answer; charged, image not returned")
        print(f"\nNo clear answer for keyframe(s) {unclear}. NOT submitting them again (that could pay twice).\n"
              + (f"The balance dropped {extra:g} credits more than the finished images cost, so Cremi most likely "
                 "accepted them; logged in credits.jsonl.\n" if extra and extra > 0 else
                 "The balance shows no extra charge.\n" if extra is not None else "Could not read the balance.\n")
              + "Finished images appear in your Cremi Assets on cremi.ai: put the image URL on the shot's image_url "
              f"by hand, or pay for a new try: python3 make_keyframes.py {shown} --only {','.join(map(str, unclear))}")
    with open(UNKNOWN, "w", encoding="utf-8") as f:
        json.dump(unknown, f, indent=1)
    return 0 if not bad else (3 if unclear else 1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
