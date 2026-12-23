"""COST TABLE before generating — `cremi video --quote` prices (0 credits) for each dance block × model × resolution,
totals per model + resolution, × the number of takes per block.

  python3 -I $S/cost-table.py mv/<slug> [--model "seedance-2.5:480p,720p seedance-2.0-fast:480p"] [--takes 2] [--estimate]

By default asks for real quotes (`--quote`, ~18 s per combination, run in parallel, cached in dance/quotes.json). The
reference video + music are black / silent PLACEHOLDERS of the block's length (the price depends on reference seconds) —
no real content is sent out.
--estimate: estimate only from the live price table (`list_video_models`), WITHOUT the reference-video surcharge ⇒ a
lower bound. Writes dance/cost-table.md. Exit 0 · 2 some cells have no price · 1 error.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _quote as quotes  # noqa: E402
import _costs as C  # noqa: E402
import _dance_project as proj  # noqa: E402
from _live_prices import estimate_video  # noqa: E402
import _paths  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--model"); parser.add_argument("--takes", type=int, default=2)
    parser.add_argument("--estimate", action="store_true"); parser.add_argument("--blocks", default="")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    script = proj.read_script(o.project)
    blocks = proj.pick_blocks(script, o.blocks)
    models = C.parse_models(o.model)
    cache_path = os.path.join(o.project, "dance", "quotes.json")
    cache = quotes.read_cache(cache_path)
    jobs = {C.key(m, r, C.gen_seconds(k["length_s"]), round(k["length_s"], 2)): (m, r, C.gen_seconds(k["length_s"]),
                                                                          round(k["length_s"], 2))
            for k in blocks for m, r in models}
    if o.estimate:
        prices = {kk: estimate_video(m, r, g) for kk, (m, r, g, _) in jobs.items()}
    else:
        prices = quotes.ask_many(jobs, cache, proj.folder(o.project, ".placeholders"), cache_path)
    table = C.cost_table(blocks, models, prices, o.takes)
    md = C.write_md(table, sum(1 for k in script["blocks"] if k["kind"] == "sing"),
                   "estimated from the live price table — reference-video surcharge NOT included" if o.estimate else "cremi --quote")
    with open(os.path.join(o.project, "dance", "cost-table.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)
    return 2 if any(t["missing"] for t in table["total"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
