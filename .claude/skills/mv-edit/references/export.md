# Delivery file (recipe book, delivery-file layer)

| Item | Value | Source |
|---|---|---|
| Length | = the song, off by ≤ 1 frame; never ends before the song | MQ1-12 (still checked), stage 0 C2 |
| Frame | 1920×1080 16:9, SAR 1:1 (vertical version 1080×1920) | C6, MQ1-15 |
| Video | libx264 CRF 18 preset medium, `-maxrate 12M -bufsize 24M`, yuv420p, 24 fps | MQ1-13, NG1-10 |
| Colour | BT.709 primaries/trc/matrix tags, range tv — set with `setparams` on the frames | NG1-02, R1 S5a |
| Audio | AAC 256k (192k is the floor; 320k buys nothing); a mono output comes from the original song | MQ1-14 |
| Loudness | record integrated LUFS and true peak; the target −14 LUFS ±1, ≤ −1 dBTP is not measured yet, so not a gate | STD-53 |
| Flashing | ≤3 flashes per second over ≥25 % of the frame (BT.1702); prompts with "strobe", "rapid flashing" easily break it | STD-53, NG3-11 |
| Ending | fade to black over 1–2 s on the last note, no abrupt cut | stage 0 D9 |
| `-movflags +faststart` | playable while still downloading | — |

## Vertical 9:16 version (Shorts)

- 2–3 segments of 20–45 s, with motion within the first ≤1 s (D1), around the chorus / the hook "I'm still here".
- `assemble-mv.py vertical … --cx` sets the crop centre (0 left … 1 right). Check the contact sheet: character and text inside the safe area (D10).
- The vertical version is only secondary; lyric text must be re-placed for the vertical frame if there is any.

## Do not

- Do not export from a pre-joined render (a joined file can cut a few frames late at every seam, NG2-01): assemble from the clips.
- Do not make AI upscaling the default before the 1080p + long-song combination has been measured (MQ2-08).
