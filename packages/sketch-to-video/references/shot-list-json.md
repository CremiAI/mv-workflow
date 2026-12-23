# Format of `reel/shot-list.json`

Full example: [example-shot-list.json](example-shot-list.json) (a fictional coffee kiosk, 9 setups, 12 shots).

## Top level

| Key | Type | Meaning |
|---|---|---|
| `idea` | str | the idea in one sentence, for people |
| `setting` | str (EN) | shared location, put into the prompt when a setup has no `setting` of its own |
| `look` | str (EN) | light / colour, put into the video prompt |
| `final_aspect` | `"16:9"` · `"4:5"` · `"1:1"` · `"9:16"` | aspect ratio of the FINAL clips (default 16:9) |
| `sheet_style` | str (EN) | appended to the end of the sheet prompt (optional) |
| `window.from_s` | number | second to start looking for the first shot's downbeat (`--from` overrides) |
| `setups[]` | list | camera setups, see below |
| `shots[]` | list | the shots in time order |

## `setups[]` — English text (goes into the prompts)

| Key | Example | Used in |
|---|---|---|
| `id` | `"C"` | file names `clips/C.mp4`, `reel/sheets/C.png` |
| `name` | `"Back-Mounted Walk"` | sheet title "Shot N — …" |
| `camera` | `"snorricam back-mounted medium shot"` | shot size + camera type |
| `lens` | `"24mm"` | sheet (Lens) + video prompt |
| `height` | `"behind her head"` | camera position / height |
| `movement` | `"camera moves with her"` | camera movement |
| `action` | `"She walks between shelves"` | action (sheet: Notes; video: the main sentence) |
| `note` | `"Buffer setup"` | Notes on the sheet |
| `diagram` | `"Top View"` · `"Side View"` | title of the camera setup diagram panel |
| `settings` | `{"fps":"24","shutter":"1/50","aperture":"f/2.8","iso":"800","wb":"4500K"}` | Camera / Suggested Settings panel |
| `seconds` | `4` | declared clip length (the cut plan raises it when the setup is used a lot) |
| `model` | `"minimax-h3"` | video model for this setup (default `--model-video` or minimax-h3) |
| `setting` | str | location for this setup only |

## `shots[]`

| Key | Meaning |
|---|---|
| `setup` | setup id |
| `n_beats` | number of beats (1–2 for a normal shot) |
| `hold` | `true` = the shot may be longer than 1.5 s (the last shot) |

The shot number on a sheet = the order in which the setup first appears in `shots[]`.
