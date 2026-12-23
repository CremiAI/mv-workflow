"""Prompts, answer shapes and the repeat check for creative.py. Same text goes to Codex or, as a brief, to Claude."""
import json
import re

RULES = """House rules for this channel (from the producer; keep them):
- Cinematic, slow-motion indie "Official Lyric Video" look: many short shots of the idol, ~14-18 shots for 3 minutes,
  mixing wide / medium / close-up / macro / low and high angles, indoor and outdoor, day and night.
- Natural, slow, simple motion only. These read as AI and were rejected: fast running, moving trains, crowds,
  running in rain, high-angle looking-up poses, toothy grins / big smiles.
- Subject centred in frame (a 9:16 version is cropped from the 16:9 master).
- One shared film look so every shot feels like the same video (e.g. 35mm, Kodak Portra 400, soft haze, grain)."""

_STR = {"type": "string"}
_LIST = {"type": "array", "items": _STR}
CONCEPT_FIELDS = {"name": _STR, "logline": _STR, "story": _STR, "why_this_song": _STR, "locations": _LIST,
                  "outfits": _LIST, "palette": _LIST, "time_of_day": _LIST, "signature_shots": _LIST,
                  "lyric_style_hint": _STR, "differs_from_previous": _STR}


def _obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


CONCEPTS_SCHEMA = _obj({"concepts": {"type": "array", "minItems": 3, "maxItems": 3, "items": _obj(CONCEPT_FIELDS)}})
CRITIQUE_SCHEMA = _obj({"overall": _STR, "shots": {"type": "array", "items": _obj({
    "n": {"type": "integer"}, "verdict": {"type": "string", "enum": ["keep", "redo", "check"]},
    "issue": _STR, "prompt_fix": _STR})}})
FONTS_SCHEMA = _obj({"options": {"type": "array", "minItems": 3, "maxItems": 3, "items": _obj({
    "name": _STR, "mood": _STR, "payoff_family": _STR, "lead_family": _STR, "payoff_color_hex": _STR, "why": _STR})}})


def history_lines(index):
    """Compact text of the idol's previous MVs (from library index.json)."""
    out = []
    for m in index.get("mvs", []):
        c = m.get("concept") or {}
        out.append(f'- "{m["title"]}" ({m.get("first_saved", "")})' + (f', concept "{c["name"]}"' if c.get("name") else ""))
        for k in ("locations", "outfits", "palette", "signature_shots"):
            if c.get(k):
                out.append(f"    {k}: {'; '.join(c[k])}")
        shots = [f"{s['name']} ({s.get('section', '')})" for s in m.get("shots", [])]
        if shots:
            out.append(f"    shots: {'; '.join(shots)}")
    return "\n".join(out) or "- none yet (first MV for this idol)"


def concepts_prompt(P, lyrics, index):
    return f"""Propose 3 clearly different concepts for a lyric music video.

Song: "{P['title']}" by {P['artist']} (AI idol: {P.get('idol') or P['artist']}), {P.get('duration', 'about 3 min')} s.
Brief / references from the producer: {P.get('brief') or '(none given)'}

Lyrics:
{lyrics}

This idol's previous MVs (do NOT repeat their locations, outfits, palette or shot ideas):
{history_lines(index)}

{RULES}

Each concept: a short name; a one-line logline; a 2-3 sentence story told through places and small actions
(no plot that needs dialogue); why it fits these lyrics; 5-8 concrete filmable locations; 1-3 outfits; a palette of
3-5 colours; times of day; 4-6 signature shots (angle + place + action); a lyric-style hint; one line on how it
differs from the previous MVs. The 3 concepts must differ from each other in setting, palette and mood."""


def critique_prompt(P):
    shots = "\n".join(f"#{s['n']:02d} {s['name']} ({s.get('section', '')})" for s in P.get("shots", []))
    return f"""This contact sheet shows the keyframes (numbered tiles) for a lyric music video of the AI idol
{P.get('idol') or P['artist']}, song "{P['title']}". The producer approves them before any video is paid for.
Shots:
{shots}

Critique each tile, strictly but briefly:
- same person in every tile (face, hair, skin, signature accessory) and outfit continuity within a location group;
- anything that reads as AI (the rejected list below, plus warped hands, extra fingers, melted text, plastic skin);
- subject centred enough for a 9:16 crop; neighbouring shots varied in angle, distance and light;
- one consistent film look across the sheet.
verdict: keep, redo (name the problem) or check (borderline). prompt_fix: a short change to the image prompt.

{RULES}"""


def fonts_prompt(P, payoff_families, lead_families):
    c = P.get("concept") or {}
    return f"""Suggest 3 lyric typography styles for the lyric video "{P['title']}" by {P['artist']}.
Mood / concept: {c.get('name', '')} {c.get('logline', '')} palette: {', '.join(c.get('palette', [])) or 'n/a'}.
The layout is fixed ("stacked poster"): a small spaced-caps LEAD line (most of the lyric line) in a Regular face,
above a big PAYOFF (the last 1-3 words) always set in Bold Italic. Default today: lead Avenir Next, payoff
Baskerville, cream #F7E7C8. Pick fonts ONLY from these installed families, spelled exactly.
PAYOFF (have a Bold Italic face): {payoff_families}
LEAD (have a Regular face): {lead_families}
Give for each option: name, mood, payoff family, lead family, payoff colour as #RRGGBB, why.
Readable over moving video; no novelty or hard-to-read script fonts for the lead."""


_STOP = set("a an and the of in on at to with by for from her his she he its into over under near shot close up "
            "wide medium low high angle view scene light lit soft slow slowly gently quietly camera through frame "
            "centred centered sits sit sitting stands stand standing walks walk walking looks look looking holds "
            "holding small long big quiet".split())


def _words(text, skip=()):
    return {w for w in re.findall(r"[a-z]+", text.lower().replace("_", " "))
            if len(w) > 2 and w not in _STOP and w not in skip}


def repeats(concept, index, idol=""):
    """[(field, new item, past item, past title)] for items that mostly repeat something from a previous MV."""
    past = {"locations": [], "outfits": [], "signature_shots": [], "palette": []}
    for m in index.get("mvs", []):
        c = m.get("concept") or {}
        for k in past:
            past[k] += [(x, m["title"]) for x in c.get(k, [])]
        shot_names = [(s["name"], m["title"]) for s in m.get("shots", [])]
        past["signature_shots"] += shot_names
        if not c.get("locations"):                    # older MV without a saved concept: shot names stand in
            past["locations"] += shot_names
    hits, name = [], _words(idol)                     # the idol's own name is in every shot: not a repeat
    for k in ("locations", "outfits", "signature_shots"):
        for item in concept.get(k, []):
            w = _words(item, name)
            for old, title in past[k]:
                ow = _words(old, name)
                if w and ow and len(w & ow) >= max(1, (min(len(w), len(ow)) + 1) // 2):
                    hits.append((k, item, old, title)); break
    new_pal = _words(" ".join(concept.get("palette", [])))
    for m in index.get("mvs", []):
        old_pal = _words(" ".join((m.get("concept") or {}).get("palette", [])))
        if len(new_pal & old_pal) >= 2:
            hits.append(("palette", ", ".join(concept["palette"]), ", ".join(m["concept"]["palette"]), m["title"]))
    return hits


def concepts_md(concepts, index, idol=""):
    out = []
    for i, c in enumerate(concepts, 1):
        out.append(f"### {i}. {c['name']}\n{c['logline']}\n\n{c['story']}\n")
        for k in ("locations", "outfits", "palette", "time_of_day", "signature_shots"):
            out.append(f"- **{k.replace('_', ' ')}**: {'; '.join(c.get(k, []))}")
        out.append(f"- **why this song**: {c.get('why_this_song', '')}\n- **vs previous MVs**: {c.get('differs_from_previous', '')}")
        for k, item, old, title in repeats(c, index, idol):
            out.append(f"- ⚠ repeats {k}: \"{item}\" ≈ \"{old}\" ({title})")
        out.append("")
    return "\n".join(out)


def dumps(x):
    return json.dumps(x, indent=1, ensure_ascii=False)
