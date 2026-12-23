"""Build the readable recipe book (knowledge/recipe-book.md) from its JSONL rows. $0, local files only.

  python3 -I scripts/build-recipe-book.py            # public edition: knowledge/recipe-book.md
  python3 -I scripts/build-recipe-book.py --check    # exit 1 if recipe-book.md is out of date

Inputs (knowledge/): recipe-book.jsonl (public rows), recipe-book-front-matter.md (intro + glossary),
recipe-book-layout.json (section order). When knowledge/internal/ exists (private repo only) it also writes
knowledge/internal/recipe-book-full.md with every row, including the rows kept out of the public edition.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(ROOT, "knowledge")
INTERNAL = os.path.join(K, "internal")
HIDDEN = {"merged", "shipped-or-expired"}  # kept in the JSONL, not listed in the readable book


def read_jsonl(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read(path, default=""):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default


def render_row(r):
    out = [f"- **{r['id']}** {r['claim']}"]
    if r.get("implication"):
        out.append(f"  - → {r['implication']}")
    if r.get("evidence"):
        out.append(f"  - Evidence: {r['evidence']}")
    if r.get("refuted_by"):
        out.append(f"  - Refuted / contradicted by: {r['refuted_by']}")
    if r.get("overlaps"):
        out.append(f"  - Overlaps: {r['overlaps']}")
    meta = [", ".join(r.get("mv_types") or []), f"confidence {r['confidence']}", r["status"], r["kind"], r.get("date") or ""]
    sources = "; ".join(r.get("sources") or [])
    out.append("  - _" + " · ".join(x for x in meta if x) + (f" · sources: {sources}" if sources else "") + "_")
    return "\n".join(out)


def build(rows, front_matter, layout, contradictions, title, note):
    by_id = {r["id"]: r for r in rows}
    shown = [r for r in rows if r["status"] not in HIDDEN]
    counts = {}
    for r in shown:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    parts = [f"# {title}", "", note, "",
             f"**{len(shown)} rows** · " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])),
             "", "Machine-readable copy: `recipe-book.jsonl` in the same folder; it also keeps merged rows (with "
             "`merged_into`) and shipped-or-expired rows, which this page does not list.", "", front_matter.strip(), ""]
    entries = [c["markdown"] for c in contradictions if all(i in by_id for i in c["ids"])]
    if entries:
        parts += ["## The book contradicts itself — two rows that disagree", "", *entries, ""]
    placed = set()
    for sec in layout:
        ids = [i for i in sec["ids"] if i in by_id and by_id[i]["status"] not in HIDDEN]
        if not ids:
            continue
        count = f" ({len(ids)})" if sec.get("count") else ""
        parts += [f"## {sec['title']}{count}", ""] + [render_row(by_id[i]) for i in ids] + [""]
        if sec.get("count"):
            placed.update(ids)
    rest = [r for r in shown if r["id"] not in placed]
    if rest:
        parts += [f"## Other ({len(rest)})", ""] + [render_row(r) for r in rest] + [""]
    return "\n".join(parts).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if a generated file is out of date")
    o = ap.parse_args()
    layout = json.loads(read(os.path.join(K, "recipe-book-layout.json"), "[]"))
    public = read_jsonl(os.path.join(K, "recipe-book.jsonl"))
    # The public page must rebuild identically without knowledge/internal/ (the public repo checks it in CI): it reads
    # only knowledge/recipe-book-contradictions.json, which the private repo generates from the internal list.
    public_contra_path = os.path.join(K, "recipe-book-contradictions.json")
    contradictions = json.loads(read(os.path.join(INTERNAL, "recipe-book-contradictions.json"), "[]"))
    jobs = []
    if os.path.isdir(INTERNAL):
        ids = {r["id"] for r in public}
        public_contra = [c for c in contradictions if all(i in ids for i in c["ids"])]
        jobs.append((public_contra_path, json.dumps(public_contra, ensure_ascii=False, indent=1) + "\n"))
    else:
        public_contra = json.loads(read(public_contra_path, "[]"))
    jobs += [(os.path.join(K, "recipe-book.md"),
             build(public, read(os.path.join(K, "recipe-book-front-matter.md")), layout, public_contra,
                   "MV recipe book",
                   "What the team A/B-tested, measured or decided while making AI music videos. Rows about the "
                   "Cremi product's internals are not part of this public edition; their IDs are skipped."))]
    if os.path.isdir(INTERNAL):
        full = public + read_jsonl(os.path.join(INTERNAL, "recipe-book-internal.jsonl"))
        order = {i: n for n, i in enumerate(json.loads(read(os.path.join(INTERNAL, "recipe-book-order.json"), "[]")))}
        full.sort(key=lambda r: order.get(r["id"], len(order)))
        jobs.append((os.path.join(INTERNAL, "recipe-book-full.md"),
                     build(full, read(os.path.join(INTERNAL, "recipe-book-front-matter.md")),
                           json.loads(read(os.path.join(INTERNAL, "recipe-book-layout.json"), "[]")) or layout, contradictions,
                           "MV recipe book (full, internal)",
                           "Every row, including those kept out of the public edition. Private repo only.")))
    stale = 0
    for path, text in jobs:
        if read(path) == text:
            continue
        stale += 1
        if not o.check:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", os.path.relpath(path, ROOT))
    if o.check and stale:
        print(f"{stale} generated file(s) out of date: run python3 -I scripts/build-recipe-book.py", file=sys.stderr)
    sys.exit(1 if o.check and stale else 0)


if __name__ == "__main__":
    main()
