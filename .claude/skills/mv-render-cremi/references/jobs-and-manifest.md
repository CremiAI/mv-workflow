# Job, manifest and spend-log formats

## `prompts/video/jobs.jsonl` (written by mv-video-prompt, append-only; one line per clip)

The real line mv-video-prompt writes (`build-video-prompts.py`): `{"scene","model","duration","resolution","chars","cap",
"credit_estimate","prompt_file","cmd","warn","credit_quote"}` — the script pulls the media (`--image`, `--ref-image`,
`--audio`, `--end-image`, `--aspect-ratio`) out of the `cmd` string. A scene run several times / with several models ⇒
the last line wins, filter with `--model`. No `lane` ⇒ `cremi`.

Full format this skill understands (add fields by hand for i2v chaining, seed, lane):

```json
{"id": "S08", "lane": "cremi", "model": "minimax-h3", "duration": 9, "resolution": "720p", "aspect_ratio": "16:9",
 "prompt_file": "prompts/video/S08.txt", "image": "frames/S08.png", "ref_images": ["assets/walt-face.png"],
 "audio": [], "end_image": null, "chain_mode": null, "seed": 20261121}
```

| Field | Required | Note |
|---|---|---|
| `id` | yes | same as the scene id (`S08`); the clip is written to `clips/<id>.mp4` |
| `lane` | — | `cremi` (the default) |
| `model` | yes | cremi id (`cremi models --type video`) |
| `duration` | yes | whole seconds = ceil(scene window) (STD-20), within the model's range |
| `prompt` / `prompt_file` | yes | the full prompt, fixed lines already assembled by mv-video-prompt (the CLI sends the text as is) |
| `image` | yes for H3 | cremi: first frame (Seedance 2.0, Kling) or first reference image (H3, 2.5…) |
| `ref_images`, `audio`, `video`, `end_image` | — | paths inside the project or public URLs |
| `slice_start_ms` | — | the audio-slice edge the job was built against (mv-video-prompt); mv-edit places the clip from `clips/audio/slices.json` |

Other names still read: `job_id`, `image_url`, `first_frame`, `reference_image_urls`, `reference_audio_urls`,
`end_image_url`. No job file ⇒ built from `storyboard.json` `scenes[].video` (`prompt`/`prompt_file`, `model`,
`lane`, `duration`…), the image from `scenes[].image.url|file`, `continues_from.mode` becomes `chain_mode`.

## `manifest.jsonl` (append-only)

```json
{"ts": "…", "id": "S08", "lane": "cremi", "status": "quoted", "quote_cr": 50, "key": "<hash of the parameters>"}
{"ts": "…", "id": "S08", "lane": "cremi", "status": "submitted", "task_id": "…", "credit": 50}
{"ts": "…", "id": "S08", "lane": "cremi", "status": "downloaded", "url": "…", "last_frame_url": "…",
 "file": "clips/S08.mp4", "last_frame_file": "clips/S08-last.png"}
```

Status: `quoted` → `submitted` → `downloaded` | `failed`. Number of redos = number of `submitted` lines for the id. mv-clip-qa and mv-edit read
`file`.

## `spend-log.jsonl`

`{"ts","id","kind":"charge|refund","credit":±N,"model","task_id"}` — the sum of `credit` = what was really spent. A refund when a job fails (`credits refunded`) is logged as a negative number. The MCP daily limit still
counts refunded jobs. The `cremi-spend.py` gate (images) also writes `command`, `estimate`, `source: "cremi-spend"`.
