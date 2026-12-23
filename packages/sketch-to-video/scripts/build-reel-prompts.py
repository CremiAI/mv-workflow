"""Steps 2–3 — pencil storyboard sheet prompts (images) and per-setup video prompts. $0: only writes files, prints commands.

  python3 -I build-reel-prompts.py <project> [--image-model gpt-image-2] [--model-video minimax-h3] [--res-video 720p]
                                        [--aspect 9:16]

Reads `reel/shot-list.json` + `reel/cut-plan.json` (step 1). Writes:
  reel/prompts/sheet-<setup>.txt     5-panel storyboard sheet prompt, text spelled out (template:
                                     references/storyboard-sheet-template.md)
  reel/prompts/image-commands.sh     `cremi image` commands that GO THROUGH the cremi-spend.py money gate (run from the
                                     project folder)
  prompts/video/jobs.jsonl           one job per setup for mv-render-cremi (`cremi-submit.py quote|submit`) — APPEND ONLY
Prints the estimated image price (live price from `cremi tools`, 0 credits). Real video price:
`cremi-submit.py quote <project>` (`--quote`, 0 credits).

Rule: the sheet with text is ONLY for people. The video model gets a real frame with no text (`reel/frames/<setup>.png`,
made with mv-image-prompt) — never the storyboard sheet, or the text/grid leaks into the clip.
"""
import argparse
import json
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from _paths import CREMI_SPEND, VIDEO_MODELS  # noqa: E402

try:
    from _live_prices import image_price  # noqa: E402 — live prices, the repo keeps no price table
except ImportError:
    def image_price(model, res="1K", quality=None):
        return None

DEFAULT_SETTINGS = {"fps": "24", "shutter": "1/50", "aperture": "f/2.8", "iso": "800", "wb": "4500K"}


def sheet_prompt(st, number, styles=None):
    """5-panel storyboard sheet prompt for one setup. The text on the sheet is spelled out verbatim; the model only copies it."""
    ts = {**DEFAULT_SETTINGS, **(st.get("settings") or {})}
    diagram = st.get("diagram", "Top View")
    settings = [f"Lens: {st.get('lens', '35mm')}", f"FPS: {ts['fps']}", f"Shutter: {ts['shutter']}",
                f"Aperture: {ts['aperture']}", f"ISO: {ts['iso']}", f"WB: {ts['wb']}"]
    notes = [x for x in (st.get("note"), st.get("action")) if x]
    return "\n".join([
        "A single landscape 16:9 director's storyboard sheet, hand-drawn graphite pencil on clean white paper, thin "
        "confident line art, light cross-hatching, no color, no photo, no logos, no brand names.",
        f'Top-left handwritten header exactly: "Shot {number} — {st.get("name", "")}".',
        "Layout, five ruled panels with thin pencil borders:",
        f"1. Large main panel (left, two thirds of the width, top two thirds of the height): a sketch of the shot — "
        f"{st.get('camera', 'medium shot')}, {st.get('height', 'eye level')}, {st.get('movement', 'static camera')}. "
        f"Action: {st.get('action', '')}. Setting: {st.get('setting') or 'as in the shot list'}. "
        f"The figure is a simple generic sketched person, not a real person.",
        f'2. Right column box titled "Camera / Suggested Settings" with these handwritten lines exactly: '
        + "; ".join(f'"{x}"' for x in settings) + ".",
        f'3. Bottom-left small panel titled "Camera Setup ({diagram})": a simple diagram showing where the camera '
        f"stands relative to the subject, an arrow for the camera move, small handwritten labels.",
        '4. Bottom-middle small panel titled "Framing": a tiny thumbnail of the final frame composition.',
        '5. Bottom-right box titled "Notes" with handwritten lines exactly: ' + "; ".join(f'"{x}"' for x in notes) + ".",
        "Handwriting is neat and legible, all text in English, nothing else written on the sheet."
        + (f" {styles}" if styles else ""),
    ])


def prompt_video(st, look=None):
    """Video prompt for one setup: one continuous shot, no cuts (the fast cutting happens in the edit)."""
    parts = [
        f"{st.get('camera', 'Medium shot')}, {st.get('lens', '35mm')} lens, camera {st.get('height', 'at eye level')}, "
        f"{st.get('movement', 'static camera')}.",
        f"{st.get('action', '')}.",
        f"Setting: {st.get('setting', '')}." if st.get("setting") else "",
        f"Look: {look}." if look else "",
        "One continuous shot, no cuts, no transitions, no on-screen text, no logos. Motion starts in the first second.",
    ]
    return " ".join(p for p in parts if p)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--image-model", default="gpt-image-2")
    parser.add_argument("--image-res", default="1K")
    parser.add_argument("--model-video", default=None, help="default: setup.model or minimax-h3")
    parser.add_argument("--res-video", default="720p")
    parser.add_argument("--aspect", default=None, help="FINAL clip aspect ratio (default: shot-list final_aspect or 16:9)")
    o = parser.parse_args()
    D = o.project
    R._paths.upgrade_project(D)
    sl = R.read(os.path.join(D, "reel", "shot-list.json"))
    plan = R.read(os.path.join(D, "reel", "cut-plan.json"), {})
    if not plan:
        sys.exit("STOP: no reel/cut-plan.json yet — run plan-cuts.py (step 1) first")
    video_models = R.read(VIDEO_MODELS, {})
    aspect = o.aspect or sl.get("final_aspect", "16:9")
    pdir = os.path.join(D, "reel", "prompts")
    os.makedirs(pdir, exist_ok=True)
    price = image_price(o.image_model, o.image_res)
    lines = ["#!/usr/bin/env bash", "# run from the project folder: cd mv/<slug> && bash reel/prompts/image-commands.sh",
            "# every command goes through the cremi-spend.py money gate: no cap yet ⇒ exit 3, over the cap ⇒ exit 4", "set -e",
            "mkdir -p reel/sheets"]
    gate = shlex.quote(os.path.relpath(CREMI_SPEND, os.path.abspath(D)).replace(os.sep, "/"))
    order = []
    for x in plan["shots"]:
        if x["setup"] not in order:
            order.append(x["setup"])
    setups = {s["id"]: s for s in sl["setups"]}
    jobs = []
    for number, sid in enumerate(order, 1):
        st = {"setting": sl.get("setting", ""), **setups[sid]}
        rel = f"reel/prompts/sheet-{sid}.txt"
        with open(os.path.join(D, rel), "w", encoding="utf-8") as f:
            f.write(sheet_prompt(st, number, sl.get("sheet_style")) + "\n")
        lines.append(f'python3 -I {gate} . --id sheet-{sid} -- cremi image "$(cat {rel})" --model {o.image_model} '
                    f'--resolution {o.image_res} --aspect-ratio 16:9 -o reel/sheets/{sid}.png')
        model = o.model_video or st.get("model") or "minimax-h3"
        p = prompt_video(st, sl.get("look"))
        char_cap = (video_models.get(model) or {}).get("cap_chars")
        if char_cap and len(p) > char_cap:
            sys.exit(f"STOP: video prompt {sid} is {len(p)} characters > the {char_cap} limit of {model}")
        frame = f"reel/frames/{sid}.png"
        job = {"id": sid, "lane": "cremi", "model": model, "duration": plan["setups"][sid]["clip_seconds"],
               "resolution": o.res_video, "aspect_ratio": aspect, "prompt": p, "source": f"{R.PACKAGE} build-reel-prompts"}
        if os.path.exists(os.path.join(D, frame)):
            job["image"] = frame
        elif (video_models.get(model) or {}).get("image_required"):
            print(f"  ! {sid}: {model} needs a reference image — make {frame} (mv-image-prompt) before quoting/submitting")
        jobs.append(job)
    with open(os.path.join(pdir, "image-commands.sh"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    os.makedirs(os.path.join(D, "prompts", "video"), exist_ok=True)
    with open(os.path.join(D, "prompts", "video", "jobs.jsonl"), "a", encoding="utf-8") as f:
        for j in jobs:
            f.write(json.dumps(j, ensure_ascii=False) + "\n")
    R.log_step(D, "build-reel-prompts", {"setups": len(order), "image_model": o.image_model})
    n = len(order)
    print(f"{n} storyboard sheets → reel/prompts/sheet-*.txt · commands: reel/prompts/image-commands.sh")
    print(f"  image {o.image_model} {o.image_res}: ~{price if price is not None else '?'} cr/sheet · total ~"
          f"{price * n if price is not None else '?'} cr (live price from `cremi tools`; the image CLI has no --quote)")
    print(f"{len(jobs)} video jobs → prompts/video/jobs.jsonl · real price (0 credits): "
          f"python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py quote {D}")
    print("★ stop: have the sheet prompts + price approved before running image-commands.sh")


if __name__ == "__main__":
    main()
