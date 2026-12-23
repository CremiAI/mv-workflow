"""Stage ⑤ — GENERATE PER BLOCK via cremi (Seedance 2.5 + composed ref + character sheet + block music). DRY RUN BY
DEFAULT: builds prompts + jobs, prints the commands, quotes with `--quote` (0 credits), a TOTAL cost table (dance + sing
+ sheets), checks the money gate. No upload, no spend.

  python3 -I $S/generate-blocks.py mv/<slug> [--blocks 2,3] [--layout side-by-side|overlay|overlay-depth|A,B…]
      [--takes 1] [--model seedance-2.5] [--res 480p] [--character <key>] [--setting "…"] [--ab]
  … --submit --yes     # REAL SUBMIT: only when the dry-run gate passes (cap in project.json) — goes through
                       # mv-render-cremi cremi-submit.py

Writes dance/jobs.jsonl (cremi-submit.py job format, cremi lane), dance/prompts/<id>.txt, dance/dry-run.md; --ab also
writes dance/ab-plan.md (paid A/B plan, awaiting approval). Exit = gate code: 0 pass · 3 no cap · 4 over the cap ·
5 price missing · 6 missing files/images · 1 error.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _quote as quotes  # noqa: E402
import _costs as C  # noqa: E402
import _dance_project as proj  # noqa: E402
import _paths  # noqa: E402
import _generate_block as G  # noqa: E402
import _ab_plan as AB  # noqa: E402
import _join_blocks as N  # noqa: E402
from _live_prices import image_price  # noqa: E402

SUBMIT = os.path.join(_paths.SKILLS, "mv-render-cremi", "scripts", "cremi-submit.py")
SING_MODEL, SING_RES = "minimax-h3", "720p"


def read_json(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def cap_and_spent(project):
    t = read_json(os.path.join(project, "project.json"), {}).get("credit_cap")
    t = t if isinstance(t, (int, float)) and not isinstance(t, bool) and t > 0 else None
    p, spent = os.path.join(project, "spend-log.jsonl"), 0
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            spent = sum(json.loads(x).get("credit", 0) for x in f if x.strip())
    return t, spent


def sheets_to_draw(assets):
    """Character / look sheets not approved yet ⇒ still to draw: [(key, credit|None)] at the live price for _project."""
    pose_meta = assets.get("_project") or {}
    return [(k, image_price(pose_meta.get("model", "gpt-image-2"), pose_meta.get("resolution", "2K")))
            for k, v in assets.items() if not k.startswith("_") and isinstance(v, dict)
            and v.get("kind") in ("character", "wardrobe") and v.get("status") != "approved"]


def print_cmd(j):
    a = ["cremi", "video", json.dumps(j["prompt"][:70] + "…", ensure_ascii=False), "--model", j["model"], "--duration",
         str(j["duration"]), "--resolution", j["resolution"], "--aspect-ratio", j["aspect_ratio"],
         "--video", *j["video"], "--audio", *j["audio"]]
    return " ".join(a + (["--ref-image", *j["ref_images"]] if j["ref_images"] else []))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--blocks", default=""); parser.add_argument("--layout", default="side-by-side")
    parser.add_argument("--takes", type=int, default=1); parser.add_argument("--model", default="seedance-2.5")
    parser.add_argument("--res", default="480p"); parser.add_argument("--character"); parser.add_argument("--setting")
    parser.add_argument("--ab", action="store_true"); parser.add_argument("--submit", action="store_true")
    parser.add_argument("--yes", dest="consent", action="store_true")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    layouts = [{"A": "side-by-side", "B": "overlay", "C": "overlay-depth"}.get(x, x) for x in o.layout.split(",") if x]
    if any(x not in G.LAYOUTS for x in layouts):
        print(f"--layout only accepts {', '.join(G.LAYOUTS)} (or A,B,C)", file=sys.stderr)
        return 1
    script = proj.read_script(o.project)
    blocks = proj.pick_blocks(script, o.blocks)
    assets = read_json(os.path.join(o.project, "assets", "assets.json"), {})
    name, images, missing_images = G.character_images(assets, o.character, script.get("dancers", 1))
    character = {"name": name, "has_look": len(images) > 1} if images else None
    jobs = []
    for k in blocks:
        for b in layouts:
            p = G.block_prompt(k, b, script["bpm"], character, script.get("dancers", 1), o.setting)
            jobs += [G.block_job(k, b, n, p, images, o.model, o.res) for n in range(1, o.takes + 1)]
    pdir = proj.folder(o.project, "prompts")
    for j in jobs:
        with open(os.path.join(pdir, f"{j['id']}.txt"), "w", encoding="utf-8") as f:
            f.write(j["prompt"] + "\n")
    # merge: existing jobs of other blocks / layouts stay (cremi-submit manifest + dance-qa can still look them up);
    # the same id is replaced
    jobs_path = os.path.join(o.project, "dance", "jobs.jsonl")
    all_jobs = {j["id"]: j for j in N.read_jsonl(jobs_path)}
    all_jobs.update({j["id"]: j for j in jobs})
    with open(jobs_path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(j, ensure_ascii=False) + "\n" for j in all_jobs.values())
    missing_files = [v for j in jobs for v in j["video"] + j["audio"] if not os.path.exists(os.path.join(o.project, v))]
    # prices: dance (Seedance, ref video) + sing (H3, image + music) — one round of quotes, cached in dance/quotes.json
    sing_blocks = [k for k in script["blocks"] if k["kind"] == "sing"]
    jobs_to_quote = {C.key(j["model"], j["resolution"], j["duration"], j["ref_s"]):
            (j["model"], j["resolution"], j["duration"], j["ref_s"], True) for j in jobs}
    jobs_to_quote.update({C.key(SING_MODEL, SING_RES, C.gen_seconds(k["length_s"]), round(k["length_s"], 2)):
                 (SING_MODEL, SING_RES, C.gen_seconds(k["length_s"]), round(k["length_s"], 2), False) for k in sing_blocks})
    cache_path = os.path.join(o.project, "dance", "quotes.json")
    prices = quotes.ask_many(jobs_to_quote, quotes.read_cache(cache_path), proj.folder(o.project, ".placeholders"), cache_path)
    job_prices = {j["id"]: prices[C.key(j["model"], j["resolution"], j["duration"], j["ref_s"])] for j in jobs}
    sing_prices = [prices[C.key(SING_MODEL, SING_RES, C.gen_seconds(k["length_s"]), round(k["length_s"], 2))] for k in sing_blocks]
    sheets = sheets_to_draw(assets)
    cap, spent = cap_and_spent(o.project)
    code, total, reasons = G.dry_run_gate(jobs, job_prices, cap, spent, missing_files, missing_images)
    sing_total = sum(c or 0 for c in sing_prices)
    sheets_total = sum(c or 0 for _, c in sheets)
    L = [f"# Generate dance blocks — DRY RUN (0 credits) · {len(jobs)} job(s) · {o.model} {o.res}", "",
         "| id | block | layout | gen s | credit |", "|---|---|---|---|---|"]
    L += [f"| {j['id']} | {j['block']} | {j['layout']} | {j['duration']} | {job_prices[j['id']] or '?'} |" for j in jobs]
    L += ["", "## TOTAL cost table before generating", "", "| part | count | credit |", "|---|---|---|",
          f"| dance blocks (Seedance, ref video + music + sheet) | {len(jobs)} | {total} |",
          f"| sing blocks (lip-sync {SING_MODEL} {SING_RES}, 1 take — prompt: mv-video-prompt) | {len(sing_blocks)} | "
          f"{sing_total} |",
          f"| character / look sheets still to draw (mv-character-sheet, live price) | {len(sheets)} | {sheets_total} |",
          f"| **total** | | **{total + sing_total + sheets_total}** |", "",
          f"Project cap: {cap if cap is not None else 'NOT SET'} · spent {spent}. Real submit gate: "
          + ("**PASS**" if code == 0 else f"**STOP (code {code})**")]
    L += [f"- {x}" for x in reasons]
    if cap is not None and spent + total + sing_total + sheets_total > cap:
        L.append(f"- ⚠ the whole MV (dance + sing + sheets = {total + sing_total + sheets_total}) is over the cap {cap} "
                 "— sing / sheets go through their own gates but share the cap: ask the user to raise the cap before "
                 "doing everything")
    L += ["", "## Commands that will run (through cremi-submit.py, never typed directly)", "", "```"] + \
        [print_cmd(j) for j in jobs] + ["```"]
    md = "\n".join(L) + "\n"
    with open(os.path.join(o.project, "dance", "dry-run.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    if o.ab:
        block_prices = {(j["block"], j["layout"]): job_prices[j["id"]] for j in jobs}
        ab, t_ab = AB.write_md(blocks, layouts, o.takes, block_prices, o.model, o.res, cap, spent)
        with open(os.path.join(o.project, "dance", "ab-plan.md"), "w", encoding="utf-8") as f:
            f.write(ab)
        print(f"→ {o.project}/dance/ab-plan.md · A/B total {t_ab} credits (AWAITING your approval)")
    if not o.submit:
        print("DRY RUN: nothing uploaded, nothing spent. Real submit: add --submit --yes once you have approved the "
              "total and a cap is set.")
        return code
    if not o.consent or code:
        print("NOT SUBMITTED: " + ("--yes missing (total not approved yet)" if not o.consent
                                   else f"gate stopped with code {code}"),
              file=sys.stderr)
        return code or 1
    ids = ",".join(j["id"] for j in jobs)
    for cmd in ("upload", "quote", "submit"):
        a = [sys.executable, "-I", SUBMIT, cmd, o.project, "--jobs", "dance/jobs.jsonl", "--only", ids]
        r = subprocess.run(a + (["--yes"] if cmd == "submit" else []))
        if r.returncode:
            return r.returncode
    print(f"follow: python3 -I {os.path.relpath(SUBMIT)} poll {o.project} --jobs dance/jobs.jsonl --wait")
    return 0


if __name__ == "__main__":
    sys.exit(main())
