# Chaining clips — one continuous camera move, or a cut with the same state

| Goal | How | Path | Evidence |
|---|---|---|---|
| two clips joined like one camera move | i2v: the frame AT THE CUT POINT of the previous clip becomes the first frame | cremi `seedance-2.0 --image` (loses reference images) · `kling-3.0-standard --image --end-image` | NG2-10: 5/5 seamless joins, dE 2.1–4.4 |
| cut to a new angle, same person/object/marks | `continues_from` mode `state`: describe the state in words + reference images as usual | every path | NG2-10: adding the frame as a reference image only carries the state; the model picks its own camera angle |
| a chained clip pinned at both ends | `--image` + `--end-image` | seedance-2.0, kling-2.5-turbo-pro, kling-3.0-standard | CLI README "Chaining" |

## Steps for a seamless chain

1. The previous clip exists and has passed mv-clip-qa.
2. `grab-frame.py <project> --from S24` → `frames/chain/S24-cut.png` (1 frame before the cut point; cut point = length
   of the scene window, or `--at` from `edit/edl.json` once the edit exists). Never use the `-sseof` last frame of the
   file (the audience never sees it).
3. Check the image: the character's face is clear, ≥2.5 % of the frame (NG4-13). No face ⇒ move the cut point to a
   frame with a face (change the scene window or `--at`) — an i2v chain invents a different person at a faceless frame
   (NG2-11).
4. Next job: `"chain_mode": "i2v"`, `"image": "frames/chain/S24-cut.png"`, drop the image-definition block from the
   prompt, call the character by name. Write the last second of each segment with the face in frame (so the next
   chain still has a face).
5. After the render: check the face is the right person; grade the i2v clip to match (~9 L* brighter, R2 §4b).

## Don't

- Don't split one scene into two clips "to keep the face" (MQ2-13).
- Don't promise the clip opens exactly on the approved image when that image is a reference (MQ2-28).
- MA-07 (settled-conflicts table, amended): the old rule "one engine step per clip" conflicts with `continues_from` —
  when the board links two scenes, one action may run on through the cut.
- Community tips (repeat the description verbatim, many reference images) are a list to try, not measured (RS1-40).
