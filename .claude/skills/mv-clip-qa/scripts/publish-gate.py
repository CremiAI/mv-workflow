"""Pre-publish gate: the MACHINE-measurable part of the 6 gates + the R1 colour gate + the R2 cut gate, written to
qa/publish-gate.md together with the lines a person must score. Failing one gate ⇒ do not publish (stage 0 §3.1). $0.

  python3 -I publish-gate.py <project> --mv edit/mv.mp4 --audio audio/song.mp3 [--template A|B] [--tech-only]

--tech-only: measure only the file part (length, frame, audio, tags) — mv-edit runs it right after export.
The colour/cut gates call R1 measure-color.py and R2 measure-cuts.py (research measurement scripts, copied next to this
file) with the repo venv that has OpenCV/librosa (`.venv/bin/python`, Windows `.venv/Scripts/python.exe`, or the MV_PY
variable); without the venv the gate says "not measured" instead of inventing numbers. The machine cut count is a LOWER
BOUND (NG2-14, MQ2-45) ⇒ a failed cut gate must be checked again by eye.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _coarse_checks as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))  # <repo>/.claude/skills/mv-clip-qa/scripts
VENV = os.environ.get("MV_PY") or os.path.join(REPO, ".v" "env", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))
R1 = os.path.join(HERE, "measure-color.py")
R2 = os.path.join(HERE, "measure-cuts.py")


def loudness(p):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-vn", "-f",
                          "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s*(-?[\d.]+) LUFS", err)
    tp = re.findall(r"Peak:\s*(-?[\d.]+) dBFS", err)
    return (float(i[-1]) if i else None), (float(tp[-1]) if tp else None)


def add_row(rows, name, ok, value, source):
    rows.append((name, ok if isinstance(ok, str) else {True: "PASS", False: "FAIL", None: "not measured"}[ok], value,
                 source))


def run_venv(script, args, out):
    if not (os.path.exists(VENV) and os.path.exists(script)):
        return None
    r = subprocess.run([VENV, "-I", script, *args, "--out", out], capture_output=True, text=True)
    return json.load(open(out)) if r.returncode == 0 and os.path.exists(out) else None


def main():
    ap = argparse.ArgumentParser(description="Pre-publish gate: machine-measured part + checklist for people ($0).")
    ap.add_argument("project"); ap.add_argument("--mv", default="edit/mv.mp4"); ap.add_argument("--audio", required=True)
    ap.add_argument("--template", default="A"); ap.add_argument("--tech-only", action="store_true")
    o = ap.parse_args()
    D = o.project
    mv, au = os.path.join(D, o.mv), os.path.join(D, o.audio)
    os.makedirs(os.path.join(D, "qa"), exist_ok=True)
    pv, pa = T.probe(mv), T.probe(au)
    rows = []
    diff = pv["dur"] - pa["dur"]
    add_row(rows, "C2 MV as long as the song", diff >= -1 / 24,
            f"video {pv['dur']:.3f} s · song {pa['dur']:.3f} s · diff {diff:+.3f}", "stage 0 C2, MQ1-12")
    ok6 = pv["w"] >= 1920 and pv["h"] >= 1080 and abs(pv["w"] / pv["h"] - 16 / 9) < 0.01 and pv["sar"] in ("1:1", None)
    br = int((pv["audio"] or {}).get("bit_rate") or 0)
    add_row(rows, "C6 ≥1080p 16:9, SAR 1:1", ok6, f"{pv['w']}×{pv['h']} sar {pv['sar']} {pv['fps']} fps", "C6, MQ1-15")
    add_row(rows, "C6 audio AAC ≥192 kb/s", br >= 190000, f"{(pv['audio'] or {}).get('codec_name')} {br // 1000} kb/s",
            "MQ1-14")
    add_row(rows, "BT.709 colour tags", pv["tags"][0] == "bt709", "/".join(str(x) for x in pv["tags"]), "NG1-02")
    lufs, tp = loudness(mv)
    loud_off = lufs is not None and (abs(lufs + 14) > 1 or tp is None or tp > -1)
    add_row(rows, "Loudness −14 LUFS ±1, peak ≤ −1 dBTP (recorded only, not a gate yet)",
            "note: off" if loud_off else "note", f"{lufs} LUFS · peak {tp} dBTP", "STD-53 not measured")
    black = [x for x in T.black(mv, 0.5, pv["dur"])]
    opening = [x for x in black if x[0] < 1.0 and x[1] > 1.0]
    add_row(rows, "D1 opening: black ≤1 s", not opening, f"black at start {opening or 'none'}", "stage 0 D1")
    if not o.tech_only:
        long_black = [x for x in black if x[1] > 1.0 and x[0] >= 1.0 and x[0] + x[1] < pv["dur"] - 2.5]
        frozen = T.frozen(mv, 1.0, pv["dur"])
        leak = T.grid_leak(mv)
        add_row(rows, "C3 machine: black/frozen >1 s, grid leak", not (long_black or frozen or leak),
                f"black {long_black or '—'} · frozen {frozen[:5] or '—'} · grid {leak[:5] or '—'}",
                "C3, MQ2-03 (watermark, garbled text: by eye)")
        m1 = run_venv(R1, [mv], os.path.join(D, "qa", "color.json"))
        if m1:
            a, sd = m1["agg"], m1["consistency"]["frame_L_std"]
            ok = a["Y_p1"] >= 2 and a["Y_p99"] <= 200 and a["sharp_area"] <= 0.30 and sd >= 8
            add_row(rows, "Colour (template A): black p1 ≥2 · white p99 ≤200 · sharp area ≤30 % · sd L* ≥8", ok,
                    f"p1 {a['Y_p1']:.1f} · p99 {a['Y_p99']:.0f} · sharp {a['sharp_area'] * 100:.0f} % · sd L* {sd:.1f}",
                    "Workflow v1 §06, NG1-15")
        else:
            add_row(rows, "Colour R1", None, "R1 venv/script missing", "NG1-15")
        m2 = run_venv(R2, [mv, "--audio", au], os.path.join(D, "qa", "cuts.json"))
        if m2 and m2.get("shot_stats"):
            s, c, b = m2["shot_stats"], m2["counts"], (m2.get("beats") or {})
            soft = c.get("dip", 0) + c.get("dip_cut", 0) + c.get("dissolve", 0)
            hit = b.get("beat_42ms")
            ok = (o.template != "A") or (hit is not None and hit >= 0.5 and s["median"] <= 3.5 and s["cv"] >= 0.6
                                         and soft >= 3)
            add_row(rows, "Cuts (template A): on the beat ≥50 % · median shot ≤3.5 s · CV ≥0.6 · ≥3 soft transitions",
                    ok, f"on beat {hit} (random {b.get('beat_42ms_null')}) · median {s['median']:.2f} s · "
                        f"CV {s['cv']:.2f} · soft {soft} · {c}", "Workflow v1 §06, NG2-14 (lower bound)")
        else:
            add_row(rows, "Cuts R2", None, "R2 venv/script missing or too few cuts", "NG2-14")
    md = ["# Pre-publish gate", "", f"File: `{o.mv}` · template {o.template}", "",
          "| Gate | Result | Measurement | Source |", "|---|---|---|---|"]
    md += [f"| {a} | **{b}** | {c} | {d} |" for a, b, c, d in rows]
    if not o.tech_only:
        md += ["", "## Scored by people (the machine cannot measure these)", "",
               "- [ ] C1 song passes a blind listen by 3 people · C4 visible singing mouth ≤5 % · C5 AI disclosed, no "
               "real person's face/voice",
               "- [ ] C3 by eye: watermark, garbled text in the picture · D8 no warped face/hands at normal speed",
               "- [ ] 10 items D1–D10 scored 0/1/2, pass ≥14/20 (references/publish-gate.md)",
               "- [ ] 30 s blind comparison against the reference MV, 5 people: passes when picked to keep watching ≥2/5 "
               "and called cheap ≤2/5 (`blind-compare.py`)"]
    open(os.path.join(D, "qa", "publish-gate.md"), "w").write("\n".join(md) + "\n")
    for a, b, c, _ in rows:
        print(f"{b:12} {a} — {c}")


if __name__ == "__main__":
    main()
