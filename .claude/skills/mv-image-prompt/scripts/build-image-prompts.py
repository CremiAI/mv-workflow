#!/usr/bin/env python3
"""Assemble the final image prompts from storyboard.json ($0, no API calls).

python3 -I build-image-prompts.py mv/<slug>/storyboard.json (--scene S02 | --all) [--model gpt-image-2] [--resolution 2K]
    [--allow-no-sheet]
The prompt body comes from scenes[].image.prompt. Assembly: Style + look line + References + identity lock + body +
Avoid. @Name -> plain name; References says which image is
whose sheet. Writes prompts/image/<id>.txt, appends one line to prompts/image/jobs.jsonl, prints the cremi image command
and the credit estimate (the image CLI has no --quote).

A scene with a character that has no sheet url yet is HELD: its prompt is written, but no paid command is printed —
without the sheet the model invents the face (preview run 2026-12-22: a woman "about 65, short grey hair" came out
~35 with dark hair in a bun) and invents a different one in every scene. The script prints the sheet command and its
price instead. --allow-no-sheet prints the scene command anyway.
"""
import argparse
import json
import os
import re
import shlex
import sys

# money gate (mv-make/scripts/cremi-spend.py): the printed command runs from the project folder, exit ≠ 0 when no cap is set
GATE = shlex.quote(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "mv-make",
                                                 "scripts", "cremi-spend.py")))
# models this skill writes prompts for (a workflow choice, AB-19); prices are not copied — read live with `cremi tools`
MODELS = ("gpt-image-2", "nano-banana-pro", "nano-banana-2")
SKILLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    from _live_prices import image_price  # noqa: E402
except ImportError:  # skill copied out of the repo ⇒ no price estimate
    def image_price(model, res, quality=None):
        return None
# MS-16: drop the anatomy items only after an image A/B ties.
AVOID = "Avoid: watermark, on-screen text or logos nobody asked for, extra limbs, warped faces"
ORDER = ("character", "wardrobe", "location", "element")  # the ref that needs the most precision goes first (MQ2-05)
MENTION = re.compile(r"@([A-Za-z0-9][\w'’-]*(?: [A-Za-z0-9][\w'’-]*)*)")


def sheet_role(kind, name, asset, worn_by, dressed):
    if kind == "character":
        role = f"the character sheet for {name}: who they are and their face"
        return role + (f", dressed in {dressed}, not the sheet's plain clothes" if dressed else ", with clothing from the scene's own looks")
    if kind == "wardrobe":
        who = f", worn by {' and '.join(worn_by)}" if worn_by else ""
        return f"the wardrobe sheet for {name}{who}: use its cut, fabric and colour only; the hanger or form it is shown on stays out"
    if kind == "location":
        return f"the location sheet for {name}: the same place from several angles"
    return f"the element sheet for {name}, one object"


def brief(asset):
    """Words standing in for an asset with no sheet: 'short', or the first sentence of the description (<=200 chars,
    leading article lower-cased)."""
    if asset.get("short"):
        return asset["short"]
    first = (asset.get("description") or "").split(". ")[0].strip().rstrip(".")
    return re.sub(r"^(A|An|The) ", lambda m: m.group(1).lower() + " ", first) if 0 < len(first) <= 200 else ""


def resolve(text, names, first=None):
    """@Name (longest match first) -> Name; ``first[name]`` replaces the first mention (asset with no sheet: described
    in words)."""
    unknown, seen, first = [], set(), first or {}

    def sub(m):
        raw = m.group(1)
        for n in sorted(names, key=len, reverse=True):
            if raw.lower().startswith(n.lower()):
                word = first[n] if n in first and n not in seen else n
                if re.search(r"\b(her|his|their|its|the|a|an|my|your|our)\s$", m.string[:m.start()], re.I):
                    word = re.sub(r"^(a|an|the) ", "", word)
                seen.add(n)
                return word + raw[len(n):]
        unknown.append(raw)
        return raw
    return MENTION.sub(sub, text), unknown


def identity_lock(scene, assets):
    """Age and hair for every character in the scene, stated in the prompt (the sheet carries the face; these two are
    what a model drifts on first). Same fields as the sheet's `Locked identity` and the video identity lock."""
    rows = []
    for n in scene.get("characters", []):
        a = assets.get(n) or {}
        hair = a.get("hair") or ""
        bits = [f"apparent age {a['age']}" if a.get("age") else "",
                hair if "hair" in hair.lower() else (f"hair {hair}" if hair else "")]
        if any(bits):
            rows.append(", ".join([n] + [b for b in bits if b]))
    return ("Identity lock — " + "; ".join(rows) + ". Keep exactly that age and hair.") if rows else ""


def build(board, scene, assets, model):
    img = scene.get("image") or {}
    body = (img.get("prompt") or "").strip()
    if not body:
        return None, f"{scene['id']}: no image.prompt yet"
    named = [(k, n) for k in ORDER for n in scene.get({"character": "characters", "wardrobe": "wardrobe",
                                                       "location": "locations", "element": "elements"}[k], [])]
    refs = [(k, n) for k, n in named if (assets.get(n) or {}).get("url")]
    extra = list(img.get("extra_refs") or [])  # e.g. the old image when editing: [{"role": "...", "url": "..."}]
    slot = {n: i for i, (_k, n) in enumerate(refs, 1)}
    parts = []
    for i, (k, n) in enumerate(refs, 1):
        worn_by = [f"Image {slot[w]}" for w in assets[n].get("wears", []) if w in slot] if k == "wardrobe" else []
        dressed = " or ".join(f"Image {slot[w]}" for w in scene.get("wardrobe", [])
                              if w in slot and n in assets.get(w, {}).get("wears", [])) if k == "character" else ""
        parts.append(f"Image {i} is {sheet_role(k, n, assets[n], worn_by, dressed)}")
    for j, e in enumerate(extra, len(refs) + 1):
        parts.append(f"Image {j} is {e['role']}")
    words = {n: brief(assets[n]) for _k, n in named if n not in slot and brief(assets.get(n, {}))}
    body, unknown = resolve(body, list(assets), words)
    if unknown:
        return None, f"{scene['id']}: @names not registered in assets.json: {', '.join(sorted(set(unknown)))}"
    avoid = AVOID + (", mannequins, dress forms" if any(k == "wardrobe" for k, _ in refs) else "") + "."
    lines = [f"Style: {board['style'].rstrip('. ')}." if board.get("style") else "",
             board.get("look", "").strip(),
             ("References: " + "; ".join(parts) + ".") if parts else "",
             identity_lock(scene, assets), body, avoid]
    urls = [assets[n]["url"] for _k, n in refs] + [e["url"] for e in extra]
    missing = [n for k, n in named if n not in slot]
    no_sheet = [n for k, n in named if k == "character" and n not in slot]
    return {"prompt": "\n".join(l for l in lines if l), "urls": urls, "text_only": missing, "no_sheet": no_sheet}, None


def rel(path):
    """Path as typed from the repo root when it is inside the current folder, else absolute."""
    try:
        r = os.path.relpath(path)
    except ValueError:  # Windows: another drive
        return path
    return path if r.startswith("..") else r


def sheet_advice(root, names, raw_assets):
    """What to run before the held scenes: the sheet builder for each character without a sheet, and its price."""
    cfg = {"model": "gpt-image-2", "resolution": "2K", **(raw_assets.get("_project") or {})}
    each = image_price(cfg["model"], cfg["resolution"])
    builder = rel(os.path.join(SKILLS, "mv-character-sheet", "scripts", "build_sheet_prompt.py"))
    keys = [re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-") for n in names]
    cost = "?" if each is None else each * len(names)
    print(f"\nHELD — no character sheet yet for {', '.join(names)}. Without it the model invents the face (wrong age and "
          "hair, a different person in every scene), so no paid scene command was printed.\n"
          f"Make the sheet first: {len(names)} image(s), ~{cost} cr ({cfg['model']} {cfg['resolution']}):\n"
          f"  python3 -I {shlex.quote(builder)} {shlex.quote(rel(root))} --only {','.join(shlex.quote(n) for n in names)}\n"
          f"  then, from {rel(root)}, run the {' / '.join('sheet:' + k for k in keys)} line(s) of assets/sheet-commands.sh"
          " (money gate; it records the sheet url in assets/assets.json)\n"
          "Run this script again afterwards: the scene command then sends the sheet as Image 1. "
          "(--allow-no-sheet prints the scene commands anyway.)")
    return 0 if each is None else each * len(names)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard")
    parser.add_argument("--scene")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--model", default="gpt-image-2", choices=MODELS)
    parser.add_argument("--resolution", default="2K", choices=("1K", "2K", "4K"))
    parser.add_argument("--allow-placeholder", action="store_true", help="also send placeholder urls (only for --quote dry runs)")
    parser.add_argument("--assets", help="default: assets/assets.json next to the storyboard")
    parser.add_argument("--allow-no-sheet", action="store_true",
                        help="print the paid command even when a character has no sheet (the face will be invented)")
    args = parser.parse_args()
    root = os.path.dirname(os.path.abspath(args.storyboard))
    try:
        board = json.load(open(args.storyboard))
        raw_assets = json.load(open(args.assets or os.path.join(root, "assets", "assets.json")))
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"Cannot read file: {exc}")
    assets = {k: (dict(v, url="") if v.get("placeholder") and not args.allow_placeholder else v)
              for k, v in raw_assets.items() if isinstance(v, dict) and not k.startswith("_")}
    scenes = [s for s in board["scenes"] if args.all or s["id"] == args.scene]
    if not scenes:
        sys.exit("No scenes selected: use --scene Sxx or --all")
    out_dir = os.path.join(root, "prompts", "image")
    os.makedirs(out_dir, exist_ok=True)
    total, failed, held, held_cost = 0, False, [], 0
    cost = image_price(args.model, args.resolution)  # None: could not read `cremi tools`
    for s in scenes:
        res, err = build(board, s, assets, args.model)
        if err:
            print("ERROR", err)
            failed = True
            continue
        rel_p = f"prompts/image/{s['id']}.txt"
        open(os.path.join(root, rel_p), "w").write(res["prompt"] + "\n")
        if res["no_sheet"] and not args.allow_no_sheet:
            held += [n for n in res["no_sheet"] if n not in held]
            held_cost += cost or 0
            print(f"{s['id']}: {len(res['prompt'])} chars · ~{cost if cost is not None else '?'} cr · HELD until "
                  f"{', '.join(res['no_sheet'])} has a sheet (prompt written to {rel_p})")
            continue
        total += cost or 0
        cmd = (f'python3 -I {GATE} . --id {s["id"]} -- cremi image "$(cat {rel_p})" --model {args.model} --resolution {args.resolution} '
               f'--aspect-ratio {board.get("aspect_ratio", "16:9")}'
               + (" --reference " + " ".join(shlex.quote(u) for u in res["urls"]) if res["urls"] else "") + f" -o frames/{s['id']}.png")
        job = {"scene": s["id"], "mode": (s.get("image") or {}).get("mode", "scene_ref"), "model": args.model,
               "resolution": args.resolution, "refs": len(res["urls"]), "chars": len(res["prompt"]),
               "credit_estimate": cost, "prompt_file": rel_p, "cmd": cmd}
        with open(os.path.join(out_dir, "jobs.jsonl"), "a") as fh:
            fh.write(json.dumps(job, ensure_ascii=False) + "\n")
        note = f" · words only (no url yet): {', '.join(res['text_only'])}" if res["text_only"] else ""
        if res["no_sheet"]:
            note += " · NO SHEET (--allow-no-sheet): the face is invented"
        print(f"{s['id']}: {len(res['prompt'])} chars · {len(res['urls'])} ref · ~{cost if cost is not None else '?'} cr{note}\n  {cmd}")
    sheets = sheet_advice(root, held, raw_assets) if held else 0
    print(f"Estimated total: {total} credits for the printed commands"
          + (f"; after them: ~{sheets} for the sheet(s), then {held_cost} for the held scenes" if held else "")
          + " (live prices from `cremi tools`; the image CLI has no --quote — ask for the cap before running)"
          if cost is not None else "Estimated total: ? — could not read prices (`cremi tools`); the cremi-spend.py"
          " gate still stops when it cannot get a price")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
