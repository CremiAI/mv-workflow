"""cremi CLI path (costs credits): quote → submit under the cap → poll → download → write manifest + spend log.

  python3 -I cremi-submit.py upload <project>                       # local files → URLs (free), saved in prompts/upload-cache.json
  python3 -I cremi-submit.py quote  <project> [--only S03,S07] [--dry-run]
  python3 -I cremi-submit.py submit <project> --yes [--cap 2000] [--max-concurrent 2] [--only …] [--dry-run]
  python3 -I cremi-submit.py poll   <project> [--wait] [--interval 15]
  python3 -I cremi-submit.py total  <project>

Only jobs with "lane": "cremi" are handled. `submit` runs only when: project.json has a cap (--cap can only lower it),
--yes is given (the user has seen the quote total), the quote still matches the job parameters, and spent + job price
≤ cap. The MCP daily limit error stops the run for good, no retry. The CLI has no --wait/--output, so the script polls
with get_video_task_status and downloads with curl.

Pre-0.15 names still work and print a notice: the script name nop-cremi.py, the subcommands bao-gia/nop/tong, the flags
--dong-y/--tran/--dong-thoi/--chi/--in-lenh/--cho/--moi, and project folders with du-an.json / tran_credit.
"""
import argparse
import json
import os
import re
import sys
import time
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
import _common as C  # noqa: E402
from _cremi_command import MEDIA, build_command, hit_daily_limit, params_key, run_cremi, upload_cache  # noqa: E402

try:
    from _project_migration import migrate_if_needed  # noqa: E402 — pre-0.15 project folders
except ImportError:  # skill copied out of the repo: no upgrade of old project folders
    def migrate_if_needed(project_dir, stream=None):
        return []
try:
    from _legacy_names import translate_argv  # noqa: E402 — pre-0.15 subcommand and flag names
except ImportError:  # skill copied out of the repo: old names are not accepted
    def translate_argv(argv, prog, subcommands=None, flags=None, stream=None):
        return list(argv)

LEGACY_SUBCOMMANDS = {"bao-gia": "quote", "nop": "submit", "tong": "total"}
LEGACY_FLAGS = {"--dong-y": "--yes", "--tran": "--cap", "--dong-thoi": "--max-concurrent", "--chi": "--only",
                "--in-lenh": "--dry-run", "--cho": "--wait", "--moi": "--interval"}


def cremi_jobs(o):
    js = [j for j in C.read_jobs(o.project, o.jobs, o.model) if j.get("lane") == "cremi"]
    return [j for j in js if not o.only or j["id"] in o.only]


def upload(o):
    cmap, p = upload_cache(o.project)
    for j in cremi_jobs(o):
        for k in MEDIA:
            for v in (j.get(k) if isinstance(j.get(k), list) else [j.get(k)]):
                if C.is_local_file(v) and v not in cmap:
                    out = run_cremi(["cremi", "--json", "--quiet", "upload", os.path.join(o.project, v)])
                    if not out.get("url"):
                        sys.exit(f"upload {v} failed: {out.get('error') or out['text'][:200]}")
                    cmap[v] = out["url"]
                    print("upload", v, "→ ok")
    json.dump(cmap, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def quote(o):
    cmap, _ = upload_cache(o.project)
    total = 0
    for j in cremi_jobs(o):
        a, missing = build_command(j, o.project, cmap, quote=True)
        if missing:
            print(f"{j['id']}: local files not uploaded yet {missing} — run `upload` first (free)")
            continue
        if o.dry_run:
            print(" ".join(a[:4]), json.dumps(a[4][:60] + "…", ensure_ascii=False), " ".join(a[5:]))
            continue
        out = run_cremi(a)
        m = re.search(r"Quote: (\d+) credits", out["text"])
        if not m:
            print(f"{j['id']}: quote failed — {out.get('error') or out['text'][:300]}")
            continue
        cr = int(m.group(1))
        total += cr
        C.append_manifest(o.project, {"id": j["id"], "lane": "cremi", "model": j["model"], "duration": j["duration"],
                                      "resolution": j.get("resolution"), "status": "quoted", "quote_cr": cr,
                                      "key": params_key(a)})
        print(f"{j['id']}: {cr} cr  ({j['model']} {j.get('resolution') or ''} {j['duration']}s)")
    if not o.dry_run:
        t = C.read_cap(o.project)
        print(f"TOTAL quote {total} cr · spent {C.spent(o.project)} cr · cap {t if t is not None else 'NOT SET'}"
              f" · ≈ ${total * 0.0125:.2f}–{total * 0.016:.2f}")


def submit(o):
    t = C.read_cap(o.project, o.cap)
    if t is None:
        print("STOP: project.json has no credit_cap — ask the user ONCE (mv-make `project.py cap`), then run again. "
              "No job was submitted.", file=sys.stderr)
        sys.exit(3)
    if not o.yes and not o.dry_run:
        sys.exit("missing --yes: show the user the quote total before submitting")
    cmap, _ = upload_cache(o.project)
    man = C.manifest(o.project)
    running = sum(1 for r in man.values() if r.get("lane") == "cremi" and r.get("status") in ("submitted", "processing"))
    spent = C.spent(o.project)
    for j in cremi_jobs(o):
        r = man.get(j["id"], {})
        a, missing = build_command(j, o.project, cmap, quote=False)
        if r.get("status") != "quoted" or r.get("key") != params_key(a) or missing:
            print(f"{j['id']}: skipped — no quote matching the current parameters (run quote --only {j['id']})")
            continue
        if running >= o.max_concurrent:
            print(f"{running} jobs already running (limit {o.max_concurrent}) — run `poll`, then submit again")
            break
        if spent + r["quote_cr"] > t:
            print(f"{j['id']}: STOP — spent {spent} + {r['quote_cr']} > cap {t}. Ask the user to raise the cap; "
                  "never go over it.")
            break
        if o.dry_run:
            print(f"[would run] {j['id']} ({r['quote_cr']} cr):", " ".join(a[:4]),
                  json.dumps(a[4][:60] + "…", ensure_ascii=False), " ".join(a[5:]))
            spent += r["quote_cr"]
            running += 1
            continue
        out = run_cremi(a)
        if not out.get("ok"):
            print(f"{j['id']}: submit failed — {out.get('error') or out['text'][:300]}")
            C.append_manifest(o.project, {"id": j["id"], "lane": "cremi", "status": "failed", "note": out.get("error")})
            if hit_daily_limit(out):
                sys.exit("hit the MCP daily limit (resets 00:00 UTC) — STOP, do not retry in a loop")
            continue
        txt = out["text"]
        tid = re.search(r"Task ID: (\S+)", txt)
        url = re.search(r"URL: (\S+)", txt)
        charged = re.search(r"Credits charged: (\d+)", txt)
        cr = int(charged.group(1)) if charged else r["quote_cr"]
        rec = {"id": j["id"], "lane": "cremi", "status": "submitted", "task_id": tid.group(1) if tid else None,
               "credit": cr}
        C.append_manifest(o.project, rec)
        C.append_spend(o.project, {"id": j["id"], "kind": "charge", "credit": cr, "model": j["model"],
                                   "task_id": rec["task_id"]})
        spent += cr
        running += 1
        if url:  # a short job finished within the submit call
            finish(o.project, j["id"], url.group(1), re.search(r"Last frame: (\S+)", txt))
            running -= 1
        print(f"{j['id']}: submitted, {cr} cr, task {rec['task_id'] or '(finished at once)'} · spent {spent}/{t}")


def finish(project, jid, url, lf):
    dst = C.download(url, os.path.join(project, "clips", f"{jid}.mp4"))
    last = os.path.join(project, "clips", f"{jid}-last.png")
    try:
        C.download(lf.group(1), last) if lf else C.last_frame(dst, last)
    except Exception as e:  # the last frame is a convenience only; it must not break the job
        print(jid, "could not get the last frame:", type(e).__name__)
    C.append_manifest(project, {"id": jid, "lane": "cremi", "status": "downloaded", "url": url,
                                "last_frame_url": lf.group(1) if lf else None,
                                "file": os.path.relpath(dst, project), "last_frame_file": os.path.relpath(last, project)})


def poll(o):
    while True:
        man = C.manifest(o.project)
        running = [r for r in man.values() if r.get("lane") == "cremi" and r.get("status") in ("submitted", "processing")]
        for r in running:
            if not r.get("task_id"):
                continue
            out = run_cremi(["cremi", "--json", "--quiet", "run", "get_video_task_status", f"task_id={r['task_id']}"])
            txt = out["text"]
            if "Video ready" in txt or "generated successfully" in txt:
                finish(o.project, r["id"], re.search(r"URL: (\S+)", txt).group(1), re.search(r"Last frame: (\S+)", txt))
                print(r["id"], "done, downloaded")
            elif "failed" in txt.lower() or not out.get("ok"):
                C.append_manifest(o.project, {"id": r["id"], "lane": "cremi", "status": "failed", "note": txt[:300]})
                if "refunded" in txt:
                    C.append_spend(o.project, {"id": r["id"], "kind": "refund", "credit": -r.get("credit", 0)})
                print(r["id"], "failed:", txt[:200])
            else:
                print(r["id"], "rendering")
        if not o.wait or not running:
            break
        time.sleep(o.interval)


def total(o):
    man = C.manifest(o.project)
    for k in sorted(man):
        r = man[k]
        print(f"{k:6} {r.get('lane', ''):7} {r.get('status', ''):11} attempt {r.get('attempt', 0)}  {r.get('file') or ''}")
    print(f"spent {C.spent(o.project)} cr · cap {C.read_cap(o.project)}")


def main(argv):
    argv = translate_argv(argv, "cremi-submit.py", subcommands=LEGACY_SUBCOMMANDS, flags=LEGACY_FLAGS)
    parser = argparse.ArgumentParser(prog="cremi-submit.py", description="cremi CLI render path (costs credits).")
    parser.add_argument("cmd", choices=["upload", "quote", "submit", "poll", "total"])
    parser.add_argument("project", help="project folder, mv/<slug>")
    parser.add_argument("--jobs", help="job file, default prompts/video/jobs.jsonl")
    parser.add_argument("--model", help="only take job lines of this model")
    parser.add_argument("--only", type=lambda s: set(s.split(",")), default=set(), help="comma-separated job ids")
    parser.add_argument("--cap", type=int, help="lower the cap for this run (never raises the project.json cap)")
    parser.add_argument("--yes", action="store_true", help="the user has seen the quote total")
    parser.add_argument("--max-concurrent", type=int, default=2, help="jobs rendering at the same time (default 2)")
    parser.add_argument("--dry-run", action="store_true", help="print the commands, run nothing")
    parser.add_argument("--wait", action="store_true", help="poll: keep polling until nothing is rendering")
    parser.add_argument("--interval", type=int, default=15, help="poll: seconds between rounds (default 15)")
    o = parser.parse_args(argv)
    migrate_if_needed(o.project)  # pre-0.15 folder (du-an.json, so-chi.jsonl, ...) ⇒ English names, once
    {"upload": upload, "quote": quote, "submit": submit, "poll": poll, "total": total}[o.cmd](o)


if __name__ == "__main__":
    main(sys.argv[1:])
