# Pencil storyboard sheet template (one sheet per setup)

Landscape 16:9 sheet, pencil on white paper, neat handwriting. Five panels, with the same coordinates in the prompt
(`build-reel-prompts.py`) and in the blank template sheet (`frame-storyboard.py --draft`, 1920×1080):

```
┌ Shot N — <setup name> ─────────────────────────────────────┐ [#NN]
│ ┌──────────────────────────────────────┐ ┌──────────────┐ │
│ │ 1. SKETCH (2/3 wide, 2/3 high)       │ │ 2. Camera /  │ │
│ │    shot size, camera height, action  │ │  Suggested   │ │
│ │    generic sketched person, nobody   │ │  Settings    │ │
│ └──────────────────────────────────────┘ └──────────────┘ │
│ ┌─────────────┐ ┌─────────────┐ ┌──────────────────────┐ │
│ │ 3. Camera   │ │ 4. Framing  │ │ 5. Notes             │ │
│ │ Setup (Top/ │ │ thumbnail   │ │ note + action        │ │
│ │ Side View)  │ │ final frame │ │                      │ │
│ └─────────────┘ └─────────────┘ └──────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

| Panel | Coordinates on 1920×1080 (x, y, w, h) | Text |
|---|---|---|
| title | 40, 24, 1600, 72 | `Shot N — <name>` (N = order in which the setup appears) |
| 1 sketch | 40, 110, 1220, 620 | no text |
| 2 settings | 1290, 110, 590, 620 | Lens, FPS, Shutter, Aperture, ISO, WB |
| 3 camera setup diagram | 40, 760, 600, 290 | `Camera Setup (<diagram>)` + small labels |
| 4 framing | 660, 760, 600, 290 | `Framing` |
| 5 notes | 1280, 760, 600, 290 | `Notes` + `note` + `action` |
| number | 1700, 20, 180, 80 | `#NN` — stamped by `frame-storyboard.py` AFTER the model draws the sheet |

## Prompt rules

- The text on the sheet is written **verbatim in double quotes**; the model only copies it. English (image models draw
  English text more reliably).
- "simple generic sketched person, not a real person"; "no logos, no brand names".
- Suggested model: `gpt-image-2` 1K (the best on-image text among the CLI's image models; live price from `cremi tools`).
- The `#NN` number is stamped with ffmpeg after drawing ⇒ the numbering is always right even if the model misspells
  "Shot N".
- The sheet is ONLY for people. The video model gets `reel/frames/<setup>.png` (a real image, no text).
