"""PAID A/B plan (written only, WAITING for your approval): ref layout A vs B (± C depth in the scene), same block,
same shared prompt part, N takes per cell; total credits from a real `--quote`; scoring rubric. Standard library, $0,
tested.
"""
NAMES = {"side-by-side": "A side by side (depth ‖ previs)", "overlay": "B overlay (pose stick figure in the previs scene)",
       "overlay-depth": "C depth overlay (luma-keyed depth in the previs scene, background not removed)"}

RUBRIC = [
    ("Move match", "dance-qa.py: joint-angle correlation clip ↔ source choreography per eight-count (0–100)",
     "phrase passes ≥ 50; block passes with ≥ 75 % phrases passing and person detected in ≥ 70 % of frames"),
    ("Shot size", "dance-qa.py: size measured from joint points (ankles / knees / hips visible, person height / frame) vs shot-plan",
     "≥ 70 % of shots in the right size group"),
    ("Cuts", "dance-qa.py: cuts detected in the clip vs the shot-plan cuts (±2 frames) + beat offset",
     "≥ 80 % of planned cuts present, none off the beat by > 1 frame"),
    ("Style flags", "flags: ends with arms raised + static camera ≥ 1.5 s; phrase with few moves / standing still; bounce on the beat",
     "0 red flags"),
    ("Human eye", "a reviewer watches the blind versions (dance-qa.py --blind: codes X1…Xn, key hidden) and scores 1–5: "
     "choreography kept · consistent character · camera matches previs · overall look", "mean ≥ 3.5, no item ≤ 2"),
]


def matrix(blocks, branches, takes, block_prices):
    """blocks: [{i, length_s}]; block_prices: {(i, branch): credit|None}. Returns (rows, total, missing)."""
    rows, total, missing = [], 0, 0
    for k in blocks:
        for n in branches:
            c = block_prices.get((k["i"], n))
            rows.append({"block": k["i"], "branch": n, "takes": takes, "each": c, "sum": None if c is None else c * takes})
            if c is None:
                missing += takes
            else:
                total += c * takes
    return rows, total, missing


def write_md(blocks, branches, takes, block_prices, model, res, cap=None, spent=0):
    rows, total, missing = matrix(blocks, branches, takes, block_prices)
    n_gens = len(blocks) * len(branches) * takes
    L = ["# Paid A/B plan — ★ WAITING for your approval (nothing spent yet)", "",
         f"**Total: {total} credits** for {n_gens} generations · {model} {res} · blocks {', '.join(str(k['i']) for k in blocks)}"
         f" · {len(branches)} branches × {takes} takes" + (f" · ⚠ {missing} generations without a price" if missing else ""),
         f"Prices: a real `cremi --quote` (0 credits), placeholder references of the same length. Project cap: "
         f"{cap if cap is not None else 'NOT SET'} · spent {spent}.", "",
         "## Branches", ""]
    L += [f"- **{NAMES[n]}** — ref `dance/ref/block-NN.{n}.mp4`" for n in branches]
    L += ["", "## Held constant", "",
          "- Same block, same block music, same character sheet + look images, same model / resolution / length.",
          "- Same prompt except ONE passage describing @Video1 (each layout must say which panel holds the moves) — `dance/prompts/`.",
          "- **Seed: cannot be locked** — the cremi CLI / MCP `generate_video` has no seed parameter (measured 2026-11-30). "
          f"Compensation: {takes} takes per cell ⇒ you see the variation within a branch before comparing branches.",
          "", "## Matrix + credits", "", "| block | branch | takes | credits / take | sum |", "|---|---|---|---|---|"]
    L += [f"| {d['block']} | {d['branch']} | {d['takes']} | {d['each'] if d['each'] is not None else '?'} | "
          f"{d['sum'] if d['sum'] is not None else '?'} |" for d in rows]
    L += [f"| **total** | | **{n_gens}** | | **{total}** |", "", "## Rubric (per clip)", "",
          "| measure | measured with | pass threshold |", "|---|---|---|"]
    L += [f"| {a} | {b} | {c} |" for a, b, c in RUBRIC]
    L += ["", "## Decision", "",
          "- Winning branch: median move-match score higher by ≥ 10 points AND not worse on the human eye. Gap < 10 ⇒ the"
          " human eye decides; still a tie ⇒ A (one previs, easy-to-read ref, does not depend on pose detection).",
          "- A branch below threshold in both blocks ⇒ drop that branch for the whole song.",
          "- Results go to `dance/qa/dance.md`; the winning branch becomes the default of `generate-blocks.py --layout`.", "",
          "## Commands (after you approve + a cap is set)", "",
          "```bash", "python3 -I $S/generate-blocks.py mv/<slug> --blocks "
          + ",".join(str(k["i"]) for k in blocks) + f" --layout {','.join(branches)} --takes {takes} --submit --yes",
          "python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py poll mv/<slug> --jobs dance/jobs.jsonl --wait",
          "python3 -I $S/dance-qa.py mv/<slug> --blind", "```"]
    return "\n".join(L) + "\n", total
