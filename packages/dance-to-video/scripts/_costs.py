"""Cost table before generating (stage ⑤): each dance block × model × resolution, quoted with `cremi video --quote`
(0 credits) using PLACEHOLDER reference video + music of the same length (black / silent — the price depends on the
reference seconds, not on the content, so the real depth / music is never sent out just to get a price). Standard
library only; the arithmetic is tested.
"""
import math
import re

DEFAULTS = [("seedance-2.5", "480p"), ("seedance-2.5", "720p"), ("seedance-2.5-flash", "480p"),
            ("seedance-2.0-fast", "480p")]
GEN_MIN, GEN_MAX = 4, 15


def gen_seconds(length_s):
    """Clip length to request from the model: an integer ≥ the block length (the excess is trimmed in mv-edit),
    clamped to [4, 15]."""
    return max(GEN_MIN, min(GEN_MAX, math.ceil(length_s - 1e-3)))


def key(model, res, gen_s, ref_s):
    return f"{model}|{res}|{gen_s}|{ref_s:.2f}"


def parse_models(items):
    """"seedance-2.5:480p,720p seedance-2.0-fast:480p" → [(model, res)]."""
    out = []
    for x in (items or "").split():
        m, _, r = x.partition(":")
        out += [(m, y) for y in (r or "480p").split(",") if y]
    return out or list(DEFAULTS)


def parse_quote(text):
    m = re.search(r"Quote:\s*([\d,]+)\s*credits", text or "")
    return int(m.group(1).replace(",", "")) if m else None


def cost_table(blocks, models, prices, takes=2):
    """blocks: dance blocks (length_s); prices: {key: credit|None}. Returns {rows: [...], total: {"model res": {...}}}."""
    rows, total = [], {}
    for k in blocks:
        g, ref = gen_seconds(k["length_s"]), round(k["length_s"], 2)
        row = {"block": k["i"], "length_s": k["length_s"], "gen_s": g, "ref_s": ref, "prices": {}}
        for m, r in models:
            c = prices.get(key(m, r, g, ref))
            row["prices"][f"{m} {r}"] = c
            t = total.setdefault(f"{m} {r}", {"once": 0, "missing": 0})
            if c is None:
                t["missing"] += 1
            else:
                t["once"] += c
        rows.append(row)
    for t in total.values():
        t["takes"] = takes
        t["total"] = t["once"] * takes
    return {"rows": rows, "total": total}


def write_md(b, n_sing=0, source="quote"):
    cols = list(b["total"])
    L = [f"# Dance block cost table — {len(b['rows'])} blocks · prices: {source}", "",
         "Credits per call / block, with a reference video (length = block) + reference music. 0 credits spent "
         "(`--quote`).",
         "", "| block | length s | gen s | " + " | ".join(cols) + " |", "|---|---|---|" + "---|" * len(cols)]
    for d in b["rows"]:
        L.append(f"| {d['block']} | {d['length_s']:.2f} | {d['gen_s']} | "
                 + " | ".join("?" if d["prices"][c] is None else str(d["prices"][c]) for c in cols) + " |")
    L.append("| **1 take / block** | | | " + " | ".join(f"**{b['total'][c]['once']}**" for c in cols) + " |")
    takes = next(iter(b["total"].values()))["takes"] if b["total"] else 1
    L.append(f"| **{takes} takes / block (pick one)** | | | " + " | ".join(f"**{b['total'][c]['total']}**" for c in cols)
             + " |")
    if any(t["missing"] for t in b["total"].values()):
        L.append("\n? = no quote yet (cremi not logged in / model rejected the request). Re-run when online.")
    if n_sing:
        L.append(f"\n{n_sing} SING block(s) not counted here — quote the lip-sync lane with mv-video-prompt `--quote`.")
    L.append("\n★ You approve model + resolution + number of takes before P3; generation goes through cremi-submit.py "
             "(project cap).")
    return "\n".join(L) + "\n"
