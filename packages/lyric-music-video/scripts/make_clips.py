#!/usr/bin/env python3
"""Render image-to-video clips for every shot in <project>/project.json, ONE AT A TIME, via the cremi CLI.

  python3 make_clips.py <project_dir>               # all shots whose clip file is missing
  python3 make_clips.py <project_dir> --only 4,10   # just these shot numbers (if their clip is missing)
  python3 make_clips.py <project_dir> --dry         # what would be submitted, the estimate and the balance; submits nothing
  python3 make_clips.py <project_dir> --task 5=<task id>        # fetch a clip whose task id you have (never pays again)
  python3 make_clips.py <project_dir> --only 5 --resubmit       # pay for a NEW try of a shot whose submit got no answer

Each shot needs "image_url" (the approved keyframe, a public https URL) and "motion" (the motion prompt).
Output: clips/NN_name.mp4 (or NN_name_vK.mp4 when the shot has "version": K). Resumable: existing clips are skipped,
every task id is logged to clips/log.txt and polled again on restart (clips/pending.json).

Money rule (v2.1): a submit is sent again only when the server clearly refused it ("Too many generations") or the CLI
never reached the server ("Could not connect"). Any other unclear answer, a timeout above all, may already have been
charged while Cremi keeps rendering: the script stops, compares the balance before and after (get_account, free),
logs the credits in credits.jsonl when they were taken, records the shot in clips/unknown.json and says how to finish
it. That shot is never submitted again unless --resubmit is given for it. Every paid clip goes into credits.jsonl.

Credit cap (v2.2): nothing is submitted unless project.json has a `credit_cap` and the clips fit under it (credit_cap.py;
exit 3 = no cap, exit 4 = over the cap). The cap is checked for the whole batch first, then again before each clip.
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402
import cremi_cli as C  # noqa: E402
import credit_cap as CAP  # noqa: E402
import library  # noqa: E402

PENDING, UNKNOWN = "clips/pending.json", "clips/unknown.json"


def clip_path(s):
    if s.get("clip"):
        return s["clip"]
    v = s.get("version", 1)
    return f"clips/{s['n']:02d}_{s['name']}{'_v%d' % v if v > 1 else ''}.mp4"


def log(m):
    line = time.strftime("%H:%M:%S ") + m
    print(line, flush=True)
    with open("clips/log.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load(p):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def dump(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)


def unknown_message(s, e, out, proj):
    n, how = s["n"], []
    if e["verdict"] == "charged":
        how.append(f"Balance {e['before']:g} -> {e['after']:g}: {e['taken']:g} credits were taken, so Cremi most likely "
                   "accepted it and is rendering it (on a shared account other people's spending shows here too).")
    elif e["verdict"] == "not_charged":
        how.append(f"Balance unchanged ({e['after']:g}): nothing seems to have been charged.")
    else:
        how.append("Could not read the balance, so it is unknown whether it was charged: check cremi.ai.")
    how += ["NOT submitting it again: that could pay twice for one clip.",
            "Cremi saves every finished clip in your Assets on cremi.ai, usually within 2-6 minutes. To finish this shot:",
            f"  - download it from Assets and save it as {out}, then run make_clips again (it skips existing clips), or",
            f"  - with its task id: python3 make_clips.py {proj} --task {n}=<task id>",
            f"Failed jobs are refunded by Cremi. To pay for a new try anyway: python3 make_clips.py {proj} --only {n} --resubmit"]
    return "\n  ".join([f"#{n} {s['name']}: the submit got no clear answer ({e['why'][:120]})."] + how)


def poll(task, s):
    """Video URL when ready; None when the render failed (Cremi refunds it). Polling is free, so blips just retry."""
    while True:
        time.sleep(20)
        r = C.run_tool("get_video_task_status", {"task_id": task}, 120)
        m = C.MEDIA_RE["video"].search(r["text"])
        if m:
            return m.group(0)
        if r["json"] is None:
            continue
        if not r["json"].get("ok") or "failed" in r["text"].lower():
            log(f"#{s['n']} render failed: {r['text'][:300] or r['json'].get('error')}")
            return None


def submit(s, params, cost, what, unknown, proj):
    """(task, url) after one accepted submit; exits on a refusal or an unclear answer (never resubmits those)."""
    before, tries = C.balance(), 0
    while True:
        kind, info = C.classify(C.run_tool("generate_video", params, 360), "video")
        if kind == C.OK:
            library.spend(".", info["charged"] or cost, what, info["task"])
            return info["task"], info["url"]
        if kind == C.RETRY and tries < 20:
            tries += 1
            log(f"#{s['n']} waiting, nothing was sent or charged ({info['why'][:80]})")
            time.sleep(30)
            continue
        if kind != C.UNKNOWN:
            log(f"#{s['n']} submit refused: {info['why']}")
            sys.exit(1)
        after, taken, verdict = C.after_unknown(before, cost)
        e = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "why": info["why"], "before": before, "after": after,
             "taken": taken, "verdict": verdict, "spend_logged": verdict == "charged"}
        if verdict == "charged":
            library.spend(".", taken, what + " - submit got no answer; charged, task id not returned")
        unknown[str(s["n"])] = e
        dump(UNKNOWN, unknown)
        log(unknown_message(s, e, clip_path(s), proj))
        sys.exit(3)


def main(argv):
    _env.ensure()
    shown, proj = argv[0], os.path.abspath(argv[0]); os.chdir(proj)
    a = argv[1:]
    only = {int(x) for x in a[a.index("--only") + 1].split(",")} if "--only" in a else None
    P = json.load(open("project.json", encoding="utf-8"))
    V = P.get("video", {})
    model, secs, ar = V.get("model", "kling-2.5-turbo-pro"), V.get("duration", 5), V.get("aspect_ratio", "16:9")
    keep = V.get("prompt_suffix", " Slow, subtle, natural movement only. Cinematic 35mm film look. "
                                  "Her face, expression and outfit stay consistent.")
    cost = V.get("credits_per_clip", 35)
    os.makedirs("clips", exist_ok=True)
    pending, unknown = load(PENDING), load(UNKNOWN)
    if "--task" in a:
        k, _, tid = a[a.index("--task") + 1].partition("=")
        pending[k] = tid.strip(); dump(PENDING, pending)
        e = unknown.pop(k, None); dump(UNKNOWN, unknown)
        if e and not e.get("spend_logged"):
            s = next(x for x in P["shots"] if str(x["n"]) == k)
            library.spend(".", cost, f"clip #{k} {s['name']} ({model} {secs}s), recovered by task id", tid.strip())
        only = {int(k)}
    if "--resubmit" in a:
        if only is None:
            sys.exit("--resubmit needs --only N: name the shots to pay for again")
        for n in only:
            unknown.pop(str(n), None)
        dump(UNKNOWN, unknown)
    todo = [s for s in P["shots"] if (only is None or s["n"] in only) and not os.path.exists(clip_path(s))]
    stuck = [s for s in todo if str(s["n"]) in unknown and str(s["n"]) not in pending]
    todo = [s for s in todo if s not in stuck]
    for s in stuck:
        log(unknown_message(s, unknown[str(s["n"])], clip_path(s), shown))
    print(f"{len(todo)} clip(s) to render with {model} {secs}s -> about {len(todo) * cost} credits")
    if "--dry" in a:
        b = C.balance()
        print(f"balance now: {b:g} credits" if b is not None else "balance: could not read it (cremi get_account)")
        print(CAP.status("."))
        for s in todo:
            print(f"  #{s['n']:02d} {s['name']:<24} {s.get('image_url', '')[-48:]}\n      {s.get('motion', '')[:110]}")
        return 0
    new = [s for s in todo if str(s["n"]) not in pending]  # a pending task was paid already
    if new:
        CAP.check(".", len(new) * cost, f"{len(new)} clip(s)")
    for s in todo:
        out, key = clip_path(s), str(s["n"])
        what = f"clip #{s['n']} {s['name']} ({model} {secs}s)"
        task, url = pending.get(key), None
        if not task:
            CAP.check(".", cost, what)
            task, url = submit(s, {"prompt": s["motion"] + keep, "model": model, "duration": secs, "aspect_ratio": ar,
                                   "image_url": s["image_url"]}, cost, what, unknown, shown)
            if task:
                pending[key] = task; dump(PENDING, pending)
                log(f"#{s['n']} {s['name']} submitted {task}")
        if task and not url:
            url = poll(task, s)
            if not url:
                pending.pop(key, None); dump(PENDING, pending)
                library.spend(".", -cost, f"refund: {what} failed (Cremi refunds failed renders)", task)
                return 1
        urllib.request.urlretrieve(url, out)
        pending.pop(key, None); dump(PENDING, pending)
        log(f"#{s['n']} done -> {out} ({url})")
    log("ALL DONE" if not stuck else f"done, except {len(stuck)} shot(s) waiting on an unclear submit (see above)")
    return 3 if stuck else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
