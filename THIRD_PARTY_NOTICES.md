# Third-party files

Files in this repo that were not written for it, with their source and licence as published upstream. Check the
upstream page before redistributing them.

## Models (`.claude/skills/mv-edit/models/`)

| File | Used for | Source | Licence |
|---|---|---|---|
| `face_detection_yunet_2023mar.onnx` | finding the face in a clip (lip-sync offset) | YuNet, [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT |
| `face_landmarker.task` | mouth opening per frame | [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) | Apache-2.0 |

## Dance library previews (`packages/dance-to-video/library/previews/`)

One still frame of the depth video per library entry. The library itself (`library.jsonl`) records the source page,
author, licence and the date it was read for every entry; only these previews are stored in the repo (the downloaded
videos and the derived depth/pose files stay on the user's machine). The public release leaves out the previews of
Mixkit entries (Mixkit's licence does not allow redistributing items as a collection): those entries keep only the link
to their Mixkit page.

| Entries | Source | Licence |
|---|---|---|
| `mk-*` (24, link only in the public release) | [Mixkit](https://mixkit.co) stock videos | [Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree) |
| `wm-bakweri-mola`, `wm-khiamniungan-ahang`, `wm-waala-jaangsi`, `wm-yoruba-folk` | Wikimedia Commons | CC0 |
| `wm-japan-traditional` (Library of Congress), `wm-tyrol-folk` | Wikimedia Commons | Public domain |
| `wm-georgia-tbilisoba` | Wikimedia Commons, by David Osipov | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

Per-entry source URLs: the `url` field of each entry in `library.jsonl`.

## README pictures (`docs/media/`)

Not third-party, but not MIT either: stills and excerpts from Cremi's own music videos, © Cremi AI, all rights reserved.
See [docs/media/README.md](docs/media/README.md).
