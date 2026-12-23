# `assets/assets.json` — the shared asset table

One file, keyed by **the `@Name` handle** (same schema as `mv-storyboard/references/storyboard-json.md` §assets.json).
`mv-character-sheet` and `mv-design-sheets` write it; `mv-storyboard`, `mv-image-prompt`, `mv-video-prompt` read `kind`, `url`, `file`, `age`, `hair`, `face_hidden`, `wears`.
Keys starting with `_` are configuration; other steps skip them. Project folder `mv/<slug>/` (alongside `project.json`, `spend-log.jsonl`, `manifest.jsonl` of mv-render-cremi).

```json
{
  "_project": {
    "bucket": "realistic",              // realistic | 2d | 3d | anime — from the concept's MEDIUM (PD-08)
    "medium_line": "",                  // drawn styles: one medium sentence; leave empty for realistic (the script uses SHEET_CAPTURE)
    "style": {"sheet": "Photorealistic …", "location": "Film-like image: …"},
    "model": "gpt-image-2", "resolution": "2K", "aspect_ratio": "16:9",
    "concept": {"path": "concept/opt1.png", "url": null}      // the concept image the user APPROVED
  },
  "Walt": {
    "kind": "character", "type": "person",        // type: person | animal | group
    "who": "man",                                  // the word for the person/animal in the concept-image role sentence
    "members": 1,                                  // group: head count, stated outright (STD-18)
    "description": "…", "age": "mid 50s", "hair": "…",
    "face_hidden": false, "face_hidden_source": "",   // quote the client's own words VERBATIM (MA-16)
    "refs": [{"role": "photo", "name": "Walt", "path": "input/walt.jpg", "url": null}],
    "status": "draft",                             // draft | rendered | approved
    "url": null, "file": "assets/characters/walt/sheet.png",          // sheet
    "face_url": null, "face_file": "assets/characters/walt/face.png"  // cropped panel, for lanes that do not accept multi-panel sheets
  },
  "Walt work clothes": {"kind": "wardrobe", "wears": ["Walt"], "description": "…", "refs": [], "status": "draft", "url": null},
  "Plaid jacket":      {"kind": "element", "sheet_layout": "…", "description": "…", "status": "draft", "url": null},
  "Small props":       {"kind": "props_board", "objects": [{"name": "…", "description": "…"}], "url": null},
  "Kitchen":           {"kind": "location", "place": "interior", "sheet_layout": "…", "description": "…", "crowd": "", "url": null}
}
```

## Rules of the file
- Key = the handle the whole MV uses. Spell it exactly the same everywhere (MQ1-04: not called by @handle ⇒ the plate drops off). Renaming ⇒ fix the storyboard too.
- `url` is the URL of the **sheet**. `placeholder: true` ⇒ the script treats it as having no URL (a stand-in image for a later step's `--quote`).
- `status: approved` ⇒ the script prints no redraw command (PD-64: a redraw does not give back the old face). To redraw: `--force-redraw <key>` and the user agrees.
- `refs[].role`: `photo` (client photo) · `concept` · `character` · `element`, or write your own `label`.
  The script adds on its own: the wearer's sheet for a wardrobe with exactly 1 wearer; the `_project.concept` image for every sheet.
- Empty URL ⇒ the script prints `<URL:path>` and a warning. Getting a URL: `cremi --json upload <file>`, or the `url` field in the JSON that `cremi --json image` returns.
- After each image: `url`, `file` and `status: rendered` are written by the money gate (`cremi-spend.py --asset <Name>`, on every line of `sheet-commands.sh`); by hand only when the gate says it found no URL. The user approves ⇒ `approved`.
- A character with no `url` holds every scene image it appears in (mv-image-prompt): without the sheet the face is invented.

## Files per asset
```
assets/<characters|wardrobe|elements|props|locations>/<key>/
  prompt.txt   written by the script — exactly what the model receives
  sheet.png    cremi image -o
  face.png body.png   (characters) sheet_tools.py crop
  compare.png  sheet_tools.py compare — for the user's review
assets/sheet-commands.sh   printed commands, in dependency order: characters → elements/props → wardrobe → locations
```
Default `key` = the name lowercased, hyphenated (`Walt work clothes` → `walt-work-clothes`).
