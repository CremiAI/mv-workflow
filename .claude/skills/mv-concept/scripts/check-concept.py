"""Deterministic review of a concept file (options or expansion) against brief.md + song.json. $0, no network.

Usage: python3 -I check-concept.py --project mv/<slug> --concept mv/<slug>/concept/options.md [--out …/review.md]
Writes markdown: ❌ must fix · ⚠ look again · ✅ pass. Rules and sources: references/concept-review.md.
"""
import argparse
import json
import os
import re

LABELS = ["Title", "Format", "Theme", "Emotional core", "Premise", "Arc", "Signature device", "Hook image", "Palette",
          "Lighting", "Energy", "Places", "Wardrobe", "Props", "Sections", "Production risk"]
# Vietnamese alternatives (the *_VI patterns) are data, kept on purpose: concept values may be written in any language
# (concept-template.md), so the checks also catch drafts written in Vietnamese.
NATION_VI = r"người Việt|Việt Nam|người Mỹ|người Hàn|người Nhật|người Hoa|người Thái"
TEXTY_VI = r"tờ giấy|lá thư|mẩu giấy|chữ viết|biển hiệu|tờ ghi chú"
CLICHE_VI = r"cánh hoa hồng|sân thượng đêm|giọt nước mắt"
SING_VI = r"hát nhép|cầm micro"
NEG_VI = r"không|chẳng|cấm"
HONORIFIC_VI = r"Ông|Bà|Cô|Chú|Bác"
NATION = (r"\b(Vietnamese|American|Mexican|Korean|Japanese|Chinese|Thai|Filipino|Indian|British|English|Irish|Welsh|"
          r"Scottish|French|German|Italian|Spanish|African|Arab|Egyptian|Latino|Latina|Hispanic|Asian)\b|"
          r"\b(Black|White|Caucasian) (man|woman|men|women|person|people|family)\b|" + NATION_VI)
CAMERA = r"\b\d{2,3}\s?mm\b|Kodak|Portra|Fujifilm|\bARRI\b|Alexa|Sony|Canon|Nikon|Leica|Cinestill|anamorphic|Super ?8"
TEXTY = r"\b(letter|note|handwriting|newspaper|signboard)\b|" + TEXTY_VI
CLICHE = (r"rooftop at night|rose petals?|rain for sadness|single tear|neon|mirror corridor|train window|"
          r"it was a dream|floating in a void|particle dissolve|" + CLICHE_VI)
SING = r"\b(sings?|singing|lip-?sync\w*|mouths? the words|microphone)\b|" + SING_VI
NEG = re.compile(rf"(no|nobody|never|not|{NEG_VI}|without)\W+(\w+\W+){{0,3}}$", re.I)


def t2ms(s):
    m, sec = s.replace(",", ".").split(":")
    return int((int(m) * 60 + float(sec)) * 1000)


def mmss(ms):
    return f"{ms // 60000}:{ms % 60000 / 1000:04.1f}"


def read_brief(path):
    """brief.md labels: `MV type:`, `Client script: yes/no`, `World: locked/open`, `Character names: a, b`, `Origin:`,
    and under `## Hard requirements` lines `- <requirement> — keywords: a/b; c` (a/b = either word, ; = all groups)."""
    b = {"hard": [], "names": [], "origin": "", "user_plot": False, "world_open": True, "type": "", "text": ""}
    if not os.path.exists(path):
        return b
    txt = open(path).read()
    b["text"] = txt
    sec = None
    for line in txt.splitlines():
        low = line.lower()
        if line.startswith("## "):
            sec = low
        elif low.startswith("client script:"):
            b["user_plot"] = "yes" in low
        elif low.startswith("world:"):
            b["world_open"] = "open" in low
        elif low.startswith("mv type:"):
            b["type"] = low.split(":", 1)[1].strip()
        elif low.startswith("character names:"):
            b["names"] = [x.strip() for x in line.split(":", 1)[1].split(",") if x.strip()]
        elif low.startswith("origin:"):
            b["origin"] = line.split(":", 1)[1]
        elif sec and "hard requirements" in sec and line.startswith("- ") and "keywords:" in low:
            text, kw = re.split(r"keywords:", line, flags=re.I)
            groups = [[w.strip().lower() for w in g.split("/") if w.strip()] for g in kw.split(";") if g.strip()]
            b["hard"].append((text.strip("- —").strip(), groups))
    return b


def options(txt):
    """Expansion (has `## Beat sheet`) ⇒ the whole file is one concept. Otherwise each `## Option N` up to the next
    `## ` heading."""
    if re.search(r"^## Beat sheet\s*$", txt, re.M) or not re.search(r"^## Option \d+", txt, re.M):
        return [("Concept (expansion)", txt)]
    parts = re.split(r"^(## .*)$", txt, flags=re.M)
    return [(parts[i][3:].strip(), parts[i + 1]) for i in range(1, len(parts), 2)
            if re.match(r"## Option \d+", parts[i])]


HEADING = {"Places": "World"}  # expansion (concept-template.md): Palette/Lighting/Energy under `## Look`, places under `## World`


def label(body, name):
    m = re.search(rf"^{re.escape(name)}:\s*(.+)$", body, re.M)
    if m:
        return m.group(1).strip()
    h = re.search(rf"^#{{2,3}} {re.escape(HEADING.get(name, name))}\b[^\n]*\n(.*?)(?=^#|\Z)", body, re.M | re.S)
    txt = " ".join(x.strip() for x in h.group(1).splitlines() if x.strip()) if h else ""
    return txt or None


def chapters(body):
    src = label(body, "Chapters") or ""
    m = re.search(r"^## Chapters\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
    src += "\n" + (m.group(1) if m else "")
    pat = r"(\d+)\s+([^();\n]+?)\s*\((\d+:\d{2}(?:[.,]\d+)?)\s*[–-]\s*(\d+:\d{2}(?:[.,]\d+)?)\)"
    seen, out = set(), []
    for n, name, a, b in re.findall(pat, src):
        if n not in seen:
            seen.add(n)
            out.append((int(n), name.strip(), t2ms(a), t2ms(b)))
    return sorted(out)


def beat_lines(body):
    m = re.search(r"^## Beat sheet\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
    rows = []
    for line in (m.group(1).splitlines() if m else []):
        t = re.search(r"\((\d+:\d{2}(?:[.,]\d+)?)\s*[–-]\s*(\d+:\d{2}(?:[.,]\d+)?)\)", line)
        if line.startswith("- ") and "role:" in line and t:
            rows.append((t2ms(t.group(1)), t2ms(t.group(2)), line))
    return rows


def hits(pattern, txt, skip_neg=False, raw=False):
    out = []
    for m in re.finditer(pattern, txt, re.I):
        if skip_neg and NEG.search(txt[max(0, m.start() - 40):m.start()]):
            continue
        out.append(m.group(0) if raw else txt[max(0, m.start() - 30):m.end() + 30].replace("\n", " "))
    return out


def main():
    ap = argparse.ArgumentParser(description="Review a concept file against brief.md + song.json ($0, no network).")
    ap.add_argument("--project", required=True, help="project folder mv/<slug>")
    ap.add_argument("--concept", required=True, help="concept file: concept/options.md or concept.md")
    ap.add_argument("--out", help="review file (default: <project>/concept/review.md)")
    a = ap.parse_args()
    brief = read_brief(os.path.join(a.project, "brief.md"))
    sp = os.path.join(a.project, "song.json")
    song = json.load(open(sp)) if os.path.exists(sp) else None
    txt = open(a.concept).read()
    R = [f"# Concept review — `{os.path.basename(a.concept)}`\n",
         f"brief: {'yes' if brief['text'] else 'MISSING'} · song.json: {'yes' if song else 'MISSING'} · "
         f"client script: {brief['user_plot']} · world open: {brief['world_open']}\n"]
    add = lambda mark, msg: R.append(f"- {mark} {msg}")  # noqa: E731
    opts = options(txt)
    regs = []
    for head, body in opts:
        R.append(f"\n## {head}: {label(body, 'Title') or '(no Title)'}\n")
        need = LABELS if head.startswith("Option") else [x for x in LABELS if x not in ("Sections", "Production risk")]
        miss = [x for x in need if not label(body, x)]
        if head.startswith("Option") or miss != need:
            add("❌" if miss else "✅", f"card labels missing: {', '.join(miss)}" if miss else "all card labels present")
        pal = label(body, "Palette") or ""
        add("✅" if len(re.findall(r"#[0-9A-Fa-f]{6}", pal)) >= 2 else "❌", "Palette has ≥2 hex codes")
        arc = (label(body, "Arc") or "").lower()
        if brief["user_plot"]:
            add("✅" if "user_plot" in arc else "❌", f"Arc: user_plot because the client wrote the script (SP-27) — now: {arc[:40]}")
        regs.append((label(body, "Register") or "").split("—")[0].strip().lower())
        low = body.lower()
        for text, groups in brief["hard"]:
            lost = [g for g in groups if not any(re.search(rf"\b{re.escape(w)}(?:s|es)?\b", low) for w in g)]
            add("❌" if lost else "✅", f"hard requirement \"{text}\"" + (f" — missing {lost}" if lost else "") + " (MC-05)")
        for n in brief["names"]:
            if n.lower() not in low:
                own = sorted(set(re.findall(rf"\b(?:{HONORIFIC_VI}|Mr\.|Mrs\.) [A-ZĐ][^\s,.;:()]+", body)))
                add("❌", f"brief character name \"{n}\" is missing" + (f"; the draft uses {own}" if own else "") + " (C1 #2)")
        for h in sorted(set(hits(NATION, body, raw=True))):
            if h.lower() not in brief["text"].lower():
                add("⚠", f"origin/nationality \"{h}\" is not in the brief (RS2-23)")
        chs = chapters(body)
        if chs and song:
            dur = song.get("duration_ms") or song["source"]["duration_ms"]
            secs = [s["start_ms"] for s in song["sections"]]
            lines = song["lyric_lines"]
            add("✅" if chs[0][2] <= 1000 and chs[-1][3] >= dur - 1500 else "❌",
                f"chapters cover the whole song: {mmss(chs[0][2])}–{mmss(chs[-1][3])} / {mmss(dur)}")
            for (n, name, s0, e0), nxt in zip(chs, chs[1:] + [None]):
                if nxt and abs(nxt[2] - e0) > 500:
                    add("❌", f"ch.{n} ends {mmss(e0)} but ch.{nxt[0]} starts {mmss(nxt[2])}: gap/overlap")
                inside = [l for l in lines if l["start_ms"] + 300 < s0 < l["end_ms"] - 300]
                near = min(secs, key=lambda x: abs(x - s0)) if secs else s0
                if s0 > 0 and inside:
                    add("❌", f"ch.{n} {name} starts {mmss(s0)} IN THE MIDDLE OF the sung line \"{inside[0]['text']}\" "
                        f"({mmss(inside[0]['start_ms'])}–{mmss(inside[0]['end_ms'])})")
                elif s0 > 0 and abs(near - s0) > 1500:
                    add("⚠", f"ch.{n} starts {mmss(s0)}, nearest section in song.json {mmss(near)}")
        rows = beat_lines(body)
        if rows:
            n_sec = len(song["sections"]) if song else None
            add("✅" if n_sec in (None, len(rows)) else "⚠", f"Beat sheet {len(rows)} rows / song.json {n_sec} sections")
            dur = (song.get("duration_ms") or song["source"]["duration_ms"]) if song else rows[-1][1]
            fore = [r for r in rows if "foretaste:" in r[2] and r[0] < 0.4 * dur]
            add("✅" if fore else "❌", f"foretaste in the first 40 % ({mmss(int(0.4 * dur))}) (RS2-09)")
            bad = [r[2][:60] for r in rows if not all(k in r[2] for k in ("role:", "device:", "lead:"))]
            add("❌" if bad else "✅", f"rows missing role/device/lead: {bad[:3]}" if bad else "every row has role/device/lead")
        props = label(body, "Props") or ""
        motif = re.split(r"\s[—–-]\s|:", props.split(";")[0])[0].strip().lower()
        words = [w for w in re.findall(r"\w+", motif) if len(w) >= 2][:2]
        scope = "\n".join(r[2] for r in rows) if rows else (label(body, "Sections") or "")
        unit = "Beat sheet rows" if rows else "parts of Sections (split on ';')"
        cnt = sum(any(w in seg.lower() for w in words) for seg in (scope.splitlines() if rows else scope.split(";")))
        # short cut of the song (e.g. 30 s = 2 sections): one Beat sheet row per section, so 3 rows are impossible
        can = min(3, len(rows)) if rows else 3
        if words:
            add("✅" if cnt >= can else "❌", f"motif \"{motif}\" in {cnt} {unit} (needs ≥{can})")
        for pat, msg in ((CAMERA, "camera/lens/film name (Process v1 §03, R4 Q6)"),
                         (TEXTY, "readable text ⇒ show it with image/colour"), (CLICHE, "cliché (MQ1-24)")):
            for h in sorted(set(hits(pat, body)))[:4]:
                add("⚠", f"{msg}: …{h}…")
        if "no-lipsync" in brief["type"] or "classic" in brief["type"]:
            for h in hits(SING, body, skip_neg=True)[:4]:
                add("⚠", f"No Lip-Sync has singing/lip-sync words: …{h}…")
    if len(opts) == 3 and brief["world_open"] and not brief["user_plot"]:
        ok = len(set(regs)) == 3 and any(r in ("fantasy", "surreal") for r in regs)
        R.append(f"\n- {'✅' if ok else '⚠'} 3 imagination registers: {regs} (PD-02, MC-10)")
    s = "\n".join(R)
    R.append(f"\n**Total: ❌ {s.count('❌')} · ⚠ {s.count('⚠')} · ✅ {s.count('✅')}**")
    out = a.out or os.path.join(a.project, "concept", "review.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write("\n".join(R) + "\n")
    print(out, f"❌ {s.count('❌')} ⚠ {s.count('⚠')} ✅ {s.count('✅')}")


if __name__ == "__main__":
    main()
