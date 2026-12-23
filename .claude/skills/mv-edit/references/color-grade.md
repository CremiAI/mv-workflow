# Colour and grade (R1 research, recipe book colour-grading layer)

## Why our MVs look "raw"

Not because of colour: saturation, warmth and palette match the references. The difference is sharpness everywhere in
the frame (38 % vs 16 %), blacks clipped to 0, harsh whites, every scene exposed the same (sd L* 4–7 vs Novi 12–14).
The right name: *ungraded video look* (NG1-01).
⇒ Do not push saturation. Fix it with a black foot, rolled-off highlights, a light–dark rhythm between scenes.

## Ready-made looks — `.claude/skills/mv-edit/scripts/looks/` (R1; the `.cube` files are generated on first use by `make-look-luts.py`)

| Look | Use for | Parameters in `apply-look.py` |
|---|---|---|
| `warm-dark-single-source` | template A — brought all 3 of our test MVs closest to the references (NG1-06) | halation 170/14/0.45 · edge blur 3 · vignette 0.45 · grain 5 |
| `teal-orange` | template B, neutral scenes / blue hour; on an already warm MV it changes almost nothing (NG1-07) | vignette 0.30 · grain 3 |
| `soft-film-print` | only for deliberate nostalgia; white text stands out poorly (NG1-08) | diffusion 0.20 · grain 7 (do not use for the delivery file) |
| `deep-black-high-contrast` | not for the current AI MVs (NG1-08) | |

Command (Mac and Windows): `python3 -I …/looks/apply-look.py <look> in.mp4 out.mp4 [start_s] [duration_s]` — order LUT →
diffusion → halation in RGB (gbrp; in YUV it gives a magenta cast) → edge blur → vignette → luma grain LAST (MQ1-16).
BT.709 forced on input/output. Output CRF 18 veryfast, audio copied. Measured on a Mac: ~1–2× the MV duration with
blur/halation.

When the script cannot run (no bash/ffmpeg filter): `assemble-mv.py export in out --lut …/looks/<look>.cube --grain 3`
— LUT + grain only. In DaVinci/CapCut: load the `.cube`, add grain + halation there.

## Traps

- ffmpeg's default vignette (PI/5) darkens the whole frame 17 % ⇒ use 0.30 rad (0.45 for warm dark) (NG1-09).
- A curve that pulls down the Y≈0.2 zone (the median of our footage) makes the MV 35 % darker: the LUT must keep the median where it is; measure the mean brightness before/after.
- Grain inflates the file (grain 3 → 112 MB, 5 → 416 MB, 7 → 752 MB on a 44 MB MV) ⇒ export with `-maxrate 12M` (NG1-10).
- Fire/lamp-style glow comes from the content of the IMAGE; a LUT cannot create it (NG1-16). Shallow depth of field cannot be faked in post (NG1-05).
- Comparing with a YouTube MV: compress your own version to AV1 ~500 kbps before measuring; do not draw conclusions about grain/halation from the YouTube copy (NG1-11).
- One shared grade layer does not fix look differences between scenes (MQ1-17); we are already more even than the references ⇒ no shot-by-shot colour matching (NG1-14).

## Colour gate (template A, NG1-15, not fully measured yet)

`measure-color.py`: black p1 ≥ 2 · white p99 ≤ 200 · sharp area ≤ 30 % (target 22 %) · sd L* ≥ 8.
Full targets: mean brightness 48–64, black p1 0–10, white p99 161–208, C* 8–17, b* +3…+11. Novi 9zCLK3u9V70 measures:
p1 9.9 · p99 184 · sharp 8 % · sd L* 11.6. The sharp area is a property of the generated image: grading cannot move it much.
