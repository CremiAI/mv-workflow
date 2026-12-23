#!/usr/bin/env python3
"""Creative helpers: ChatGPT (Codex CLI) when it is signed in on this machine, otherwise Claude does it. Free.

  python3 creative.py concepts <proj>           # 3 different concepts vs this idol's previous MVs -> build/concepts.*
  python3 creative.py check <proj>              # repeat check of build/concepts.json against the idol library
  python3 creative.py pick <proj> <1|2|3>       # store the chosen concept in project.json ("concept")
  python3 creative.py critique <proj> [sheet]   # keyframe contact sheet critique -> build/critique.md
  python3 creative.py fonts <proj>              # 3 lyric font/style ideas from installed fonts -> build/font_ideas.md

Each command prints "source: codex" with the result, or "source: claude" plus the brief Claude should answer itself
(written to build/<step>_brief.md). Codex only ever writes text: no images, no video, no Cremi, no credits.
Without a sheet path, critique builds build/check/keyframes_contact.jpg from the shots' image_url.
"""
import glob, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codex_bridge as CB  # noqa: E402
import creative_prompts as CP  # noqa: E402
import library  # noqa: E402


def lyrics_text():
    if os.path.exists("timed_lines.json"):
        return "\n".join(f"[{l['start']:.0f}s {l['section']}] {l['text']}" for l in library.read_json("timed_lines.json"))
    if not os.path.exists("lyrics.txt"):
        return "(lyrics not provided)"
    with open("lyrics.txt", encoding="utf-8") as f:
        return f.read()


def history(P):
    """The idol's library index without this MV itself (it is already there after a save)."""
    idx = library.load_index(library.idol_dir(P))
    me = f"mvs/{library.safe(P['title'])}"
    return dict(idx, mvs=[m for m in idx.get("mvs", []) if m.get("folder") != me])


def fallback(step, prompt, then):
    path = f"build/{step}_brief.md"
    library.write_text(path, prompt + "\n")
    print(f"source: claude ({CB.status()[1]})\nCLAUDE: do this step yourself from {path}; {then}. "
          "Do not mention Codex to the user.")


def concepts(P):
    prompt = CP.concepts_prompt(P, lyrics_text(), history(P))
    ans = CB.ask_json(prompt, CP.CONCEPTS_SCHEMA, timeout=420)
    if not ans:
        return fallback("concepts", prompt + "\n\nAnswer as JSON: " + CP.dumps(CP.CONCEPTS_SCHEMA),
                        "save the 3 concepts as build/concepts.json in that JSON shape, then run `creative.py check`")
    library.write_json("build/concepts.json", ans)
    print("source: codex"); check(P)


def check(P):
    index = history(P)
    cs = library.read_json("build/concepts.json")["concepts"]
    md = CP.concepts_md(cs, index, P.get("idol") or P["artist"])
    library.write_text("build/concepts.md", md)
    print(md + f"\n({len(index.get('mvs', []))} previous MV(s) compared; written to build/concepts.md)")


def pick(P, k):
    c = library.read_json("build/concepts.json")["concepts"][int(k) - 1]
    P["concept"] = c
    library.write_json("project.json", P)
    print(f'project.json concept = "{c["name"]}" (saved to the idol library with the MV)')


def contact_sheet(P, out="build/check/keyframes_contact.jpg"):
    from PIL import Image, ImageDraw
    tiles = []
    for s in P.get("shots", []):
        url = s.get("keyframe_file") or s.get("image_url")
        if not url:
            continue
        stem = os.path.splitext(os.path.basename(library.clip_path(s)))[0]
        ext = os.path.splitext(url.split("?")[0])[1].lower() or ".png"
        local = url if os.path.exists(url) else f"build/keyframes/{stem}{ext if len(ext) <= 5 else '.png'}"
        if os.path.exists(local) or library.fetch(url, local):
            im = Image.open(local).convert("RGB"); im.thumbnail((480, 270))
            tile = Image.new("RGB", (480, 270)); tile.paste(im, ((480 - im.width) // 2, (270 - im.height) // 2))
            d = ImageDraw.Draw(tile); d.rectangle([0, 0, 200, 22], fill=(0, 0, 0))
            d.text((6, 5), f"#{s['n']:02d} {s['name'][:24]}", fill=(255, 255, 255)); tiles.append(tile)
    if not tiles:
        return None
    cols = 4; sheet = Image.new("RGB", (480 * cols, 270 * ((len(tiles) + cols - 1) // cols)))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * 480, (i // cols) * 270))
    os.makedirs(os.path.dirname(out), exist_ok=True); sheet.save(out, quality=88)
    return out


def critique(P, sheet=None):
    sheet = sheet or contact_sheet(P)
    if not sheet:
        print("no keyframes yet: put each keyframe's URL on its shot (image_url) or pass a contact sheet path"); return
    prompt = CP.critique_prompt(P)
    ans = CB.ask_json(prompt, CP.CRITIQUE_SCHEMA, timeout=420, images=[sheet])
    if not ans:
        return fallback("critique", prompt + f"\n\nContact sheet: {sheet}",
                        "look at the sheet and give the user the same keep / redo notes")
    lines = [f"Contact sheet: {sheet}\n\n{ans['overall']}\n"]
    for s in ans["shots"]:
        lines.append(f"- #{s['n']:02d} **{s['verdict']}**: {s['issue']}" + (f" → {s['prompt_fix']}" if s["prompt_fix"] else ""))
    library.write_text("build/critique.md", "\n".join(lines) + "\n")
    print("source: codex\n" + "\n".join(lines))


def font_catalogue():
    """{family: {style: (file, index)}} of installed fonts (macOS / Windows / Linux folders + project fonts/)."""
    from PIL import ImageFont
    dirs = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts",
            os.path.expanduser("~/Library/Fonts"), "C:/Windows/Fonts", "/usr/share/fonts", "fonts"]
    cat = {}
    for d in dirs:
        for f in glob.glob(os.path.join(d, "**", "*.tt[fc]"), recursive=True) + glob.glob(os.path.join(d, "*.otf")):
            for i in range(32):
                try:
                    fam, style = ImageFont.truetype(f, 20, index=i).getname()
                except Exception:
                    break
                cat.setdefault(fam, {}).setdefault(style, (f, i))
                if not f.lower().endswith(".ttc"):
                    break
    return cat


PAYOFF_FACES = ("Bold Italic", "Bold Oblique", "Semibold Italic", "Demi Bold Italic", "Black Italic", "Heavy Italic")
LEAD_FACES = ("Regular", "Roman", "Book", "Medium", "Light")


def face(styles, wanted):
    return next(((s, styles[s]) for s in wanted if s in styles), None)


def fonts(P):
    cat = {k: v for k, v in font_catalogue().items() if not k.startswith(".")}
    library.write_json("build/fonts_available.json", cat)
    pay_fams = "; ".join(sorted(k for k, v in cat.items() if face(v, PAYOFF_FACES)))
    lead_fams = "; ".join(sorted(k for k, v in cat.items() if face(v, LEAD_FACES)))
    prompt = CP.fonts_prompt(P, pay_fams[:6000], lead_fams[:6000])
    ans = CB.ask_json(prompt, CP.FONTS_SCHEMA, timeout=300)
    if not ans:
        return fallback("fonts", prompt, "propose the 3 options yourself; files + face index are in build/fonts_available.json")
    out = []
    for i, o in enumerate(ans["options"], 1):
        pay = face(cat.get(o["payoff_family"], {}), PAYOFF_FACES)
        lead = face(cat.get(o["lead_family"], {}), LEAD_FACES)
        h = (o["payoff_color_hex"].lstrip("#").upper() + "000000")[:6]
        snippet = {"fonts": {"serif": o["payoff_family"], "serif_file": pay[1][0] if pay else "?",
                             "serif_index": pay[1][1] if pay else 0, "sans": o["lead_family"],
                             "sans_file": lead[1][0] if lead else "?", "sans_index": lead[1][1] if lead else 0},
                   "lyric_color_ass": f"&H00{h[4:6]}{h[2:4]}{h[0:2]}"}       # ASS colours are &HAABBGGRR
        out.append(f"### {i}. {o['name']}: {o['mood']}\npayoff {o['payoff_family']} {pay[0] if pay else '?'} #{h} · "
                   f"lead {o['lead_family']} {lead[0] if lead else '?'}\n{o['why']}\n"
                   f"{'' if pay and lead else '⚠ face not installed, pick another family'}\n"
                   f"project.json: `{json.dumps(snippet, ensure_ascii=False)}`\n")
    library.write_text("build/font_ideas.md", "\n".join(out))
    print("source: codex\n" + "\n".join(out))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env  # noqa: E402  (v2.1: run inside the skill's env made by setup.py)
    _env.ensure()
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("concepts", "check", "pick", "critique", "fonts"):
        print(__doc__); sys.exit(1)
    extra = os.path.abspath(a[2]) if a[0] == "critique" and len(a) > 2 else (a[2] if len(a) > 2 else None)
    os.chdir(os.path.abspath(a[1])); os.makedirs("build", exist_ok=True)
    P = library.read_json("project.json")
    {"concepts": lambda: concepts(P), "check": lambda: check(P), "pick": lambda: pick(P, extra),
     "critique": lambda: critique(P, extra), "fonts": lambda: fonts(P)}[a[0]]()
