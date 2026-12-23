# project.json

Everything the scripts need about one video. Paths are relative to the project folder.
A complete worked example (Luna Vale, "Wish You Were Here", 182s, 16 shots, 40 cuts, 3 Shorts) is in
`assets/example_project.json`; copy it and edit rather than starting from zero.

```jsonc
{
  "title": "Wish You Were Here",            // shown on title cards and the Shorts tag
  "artist": "Luna Vale",                    // upper-cased on title cards
  "song": "song.mp3",
  "duration": 182.04,                       // optional; read from the song if missing
  "fps": 30,
  "output_name": "Luna_Vale_Wish_You_Were_Here",      // final files: <output_name>_16x9.mp4 / _9x16.mp4
  "credit_cap": 700,                        // v2.2, required before any paid step: credits this video may spend.
                                            // Set it with `credit_cap.py <proj> set N` (asks the user ONCE; changes
                                            // are kept in "cap_history"). Spent = credits.jsonl + spend-log.jsonl.

  "image": {                                // used by make_keyframes.py (v2.1); all optional, these are the defaults
    "model": "gpt-image-2.6-sunburst", "quality": "high", "resolution": "2K", "aspect_ratio": "16:9",
    "refs": ["https://.../character_sheet.png"], "credits_per_image": 12},   // a shot may add its own "refs"

  "video": {                                // used by make_clips.py
    "model": "kling-2.5-turbo-pro", "duration": 5, "aspect_ratio": "16:9",
    "credits_per_clip": 35,
    "prompt_suffix": " Slow, subtle, natural movement only. Cinematic 35mm film look. Her face, expression and outfit stay consistent."
  },

  "shots": [                                // one per keyframe / clip
    {"n": 1, "name": "street_walk_away", "section": "Intro",
     "image_url": "https://media.cremi.ai/...png",       // the APPROVED keyframe
     "motion": "Camera slowly follows behind her as she walks away down the golden cobblestone street...",
     "version": 1,                          // optional; bump to 2 when the shot is regenerated -> clips/01_name_v2.mp4
     "clip": "clips_v2/01_x.mp4"}           // optional explicit clip path (overrides name/version)
  ],

  "edl": [[0.0, 1, 0], [7.4, 2, 0], [12.0, 3, 1]],   // [cut time s, shot n, use the clip's tail half (1) or head (0)]

  "sections": [                             // drives the transition style; kinds: intro verse pre chorus break bridge outro
    {"start": 0, "kind": "intro"}, {"start": 7.4, "kind": "verse"}, {"start": 20.2, "kind": "pre"},
    {"start": 27.3, "kind": "chorus"}, {"start": 47.6, "kind": "break"}
  ],
  "fx_override": {"52.5": "fadeslow"},      // optional: force a transition at a cut time ("dissolve" renders as "fade")

  "title_cards": [[0.4, 2.45], [47.0, 52.2], [175.2, 181.0]],   // ARTIST / Title cards; lyrics never overlap them
  "title_tag": false,                       // v2.1: true = small ARTIST · TITLE tag in the corner for the whole video
                                            // (auto_edl.py sets it when the song starts on the voice: no card slot)
  "language": "en",                         // v2.1: Whisper language for lyric timing ("vi" for Vietnamese)

  "cx":      {"2": 0.74, "5": 0.45},        // subject centre (0..1 of width) for the 9:16 1:1 window; default 0.5
  "cx_full": {"2": 0.70, "8": 0.60},        // subject centre for full-screen 9:16 crops (Shorts); much narrower, set for every shot

  "shorts": [                               // optional
    {"name": "1_chorus_hook", "in": 27.2, "out": 57.0, "tag": true,
     "cuts": [[27.2, 14, 1, null], [30.2, 3, 1, "smoothleft"], [36.65, 6, 0, "fadewhite"]]}
                                            // [song time, shot, tail, transition INTO this shot; default "fade"]
  ],

  "fonts": {"serif": "Baskerville", "serif_file": "fonts/Baskerville.ttc", "serif_index": 3,
            "sans": "Avenir Next", "sans_file": "fonts/Avenir Next.ttc", "sans_index": 7},  // optional
  "lyric_color_ass": "&H00C8E7F7",          // optional; payoff colour in ASS &HAABBGGRR (cream)

  // ---- v2, all optional ----
  "idol": "Luna Vale",                      // library folder name; default = artist
  "library_dir": "~/Documents/Lyric Video Library",   // where the per-idol library lives (this is the default)
  "brief": "dreamy, Paris summer, reference: <YouTube link>",   // free notes, fed to the concept step
  "concept": {"name": "...", "logline": "...", "locations": [], "outfits": [], "palette": [],
              "signature_shots": []},       // written by `creative.py pick`; saved to the library index
  "beat_snap": {"window": 0.15, "min_shot": 0.8}       // or false to keep cut times exactly as written
}
```

v2 fields on a shot: `"prompt"` (the keyframe prompt, kept in the library) and `"keyframe_file"` (a local copy of the
keyframe, if you have one; otherwise the library downloads `image_url`).

Other files in the project:
- `lyrics.txt`: one sung line per line, `[Section]` headers allowed.
- `timed_lines.json`: written by `align_lyrics.py`, hand-editable: `[{"text","section","start","end"}]` plus, from
  v2.1, `conf` (alignment score 0-1), `how` (`ctc`, `ctc+stem`, `whisper`, `suno`), `check` / `note` (why a line is flagged).
- `clips/`, `build/` (segments, edits, lyric files, check sheets), `shorts/`: written by the scripts.
- v2.1: `clips/unknown.json` and `build/keyframes/unknown.json`: submits that got no clear answer (never resent);
  `build/auto_edl.json`: the last plan of `auto_edl.py`; `build/keyframes/`: local keyframe copies.
- v2: `credits.jsonl` (one line per paid job: `make_clips.py` / `make_keyframes.py` add theirs, `library.py spend` the rest);
  `build/stems/vocals.wav` (separated vocals, cached); `build/beats.json` (beat grid, cached);
  `build/concepts.json/.md`, `build/critique.md`, `build/font_ideas.md` (creative.py);
  optional Suno timestamps (`*.json` with aligned words, `.lrc`, `.srt`, `.vtt`) dropped in by the user.

## Choosing cut times (edl)

`python3 scripts/auto_edl.py <proj> --write` applies these rules for you (v2.1); edit its result by hand.

- Cut on lyric line starts (from `timed_lines.json`), every 1–2 lines: about 2–5s per shot, shorter in choruses.
- Use each shot 2–3 times across the song; alternate `tail` 0/1 so a repeat shows the other half of the clip.
- Match shots to words when you can ("close enough to touch" → hand on glass).
- Put the strongest, most energetic shots on chorus starts and the calm close-ups on verses.

## Finding cx / cx_full

Grab one frame per clip at 480×270 with gridlines every 10% (see the contact-sheet code in `render.py`), read off where the face is, and write fractions. For a shot with two points of interest (a hand in front of a face) pick a centre that keeps both.
