# Schema `dance-lib/1` — one JSONL line per entry (`packages/dance-to-video/library/library.jsonl`)

Checked by `_library.check()` (standard library); `library.py add` rejects invalid entries. The file is sorted by `id`.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `schema` | `"dance-lib/1"` | ✓ | |
| `id` | slug ≤ 48 | ✓ | `mk-<mixkit id>`, `wm-<name>`, a short prefix + name for self-filmed entries |
| `name` | string | ✓ | title on the source page |
| `status` | `pending-download` · `pending-processing` · `ready` | ✓ | metadata added → original downloaded (approved) → depth/pose done, original deleted. `find` shows only `ready` by default |
| `source.kind` | `stock` · `wikimedia` · `self-filmed` | ✓ | any other source is rejected |
| `source.platform` | `mixkit` · `pexels` · `pixabay` · `wikimedia` · `self-filmed` | ✓ | |
| `source.license` | string | ✓ | stock: `Mixkit Stock Video Free License` / `Pexels License` / `Pixabay Content License` · wikimedia: `CC0`, `CC BY x.y`, `Public domain` (no SA / NC / ND) · `self-filmed` |
| `source.choreo` | `stock-released` · `folk` · `own-choreo` · `licensed` | ✓ | rights to the DANCE, separate from the video license. Commons: `folk` only |
| `source.url` · `license_url` · `retrieved` | string | ✓ (external source) | video page · license page that was read · retrieval date |
| `source.license_quote` | string | recommended | quote / license line read on the entry's page, with the time it was read |
| `source.credit` | string | ✓ for CC BY | credit line for publishing |
| `source.file_url` / `source.file` | string | one of the two | direct link to the file (approved download) / local file (self-filmed) |
| `source.bytes` | number | — | source file size as reported (HEAD) — printed when asking for approval |
| `source.dancer_consent` | bool | self-filmed | the dancer agreed in writing ⇒ risk `low` |
| `author` | string | ✓ | not known ⇒ `unknown` |
| `bpm` · `bpm_source` | number 40–250 · `motion` / `audio` / `manual` | ✓ when `ready` | the tempo of the MOVES |
| `eight_count` | `{start_s, n_phrases, source, downbeat_reliable, confidence, audio_check?}` | ✓ when `ready` | `source: from-motion` when measured from motion; `audio_check` = the tempo of the original audio on the same segment (for checking only) |
| `duration_s` · `dancers` | number > 0 · integer ≥ 1 | ✓ | length of the kept segment (15–30 s) · number of dancers |
| `styles` | [slug] | ✓ | `hiphop`, `street`, `breakdance`, `contemporary`, `club`, `party`, `folk`, … |
| `energy` · `difficulty` | 1–5 | ✓ | energy · difficulty of the moves |
| `risk` · `risk_reason` | `low` · `medium` · `high` | ✓ | the floor is computed automatically (CC BY / self-filmed without consent ⇒ `medium`); it can only be raised |
| `note` · `added_at` | string · `YYYY-MM-DDTHH:MM` | — | free note (e.g. `weak reference: …`) · when the entry was added |
| `original` | `{downloaded_at, bytes, sha256, approved_by, segment_s, fps, size, deleted, deleted_at}` | after download | the way back: link + sha256 + segment ⇒ the exact file can be downloaded again |
| `files` | `{depth, pose, points, preview, depth_bytes, pose_bytes, size, fps, frames}` | when `ready` | file names in `mv/_dance-library/`; `preview` is relative to the metadata folder |
| `processing` | `{depth: {model, code_commit, device, input_size, s_per_frame}, pose: {…}}` | when `ready` | |
| `anonymity` | `{depth: {passed, face_orig, face_out}, pose: {…}}` | when `ready` | share of frames that still show a face (YuNet), original → output |

Download approval codes (`mv/_dance-library/.pending-approvals.json`): `{id: {code, expires, fingerprint}}` —
`fingerprint` = sha256(id + source + estimated size) ⇒ changing the source after asking for approval invalidates the
code. A code works once.
