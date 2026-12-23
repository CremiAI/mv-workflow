---
name: mv-render-cremi
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Submits the video clips of an AI music video from the job list (mv-video-prompt's output) through the cremi CLI (costs credits; always --quote first, adds up against the project cap, polls get_video_task_status, downloads with curl). Writes manifest.jsonl + spend-log.jsonl and grabs the frame at the cut point to chain clips (i2v). Use when the user says "render the MV clips", "submit video jobs", "quote the renders", "poll video tasks", "download the clips", "chain clips", "re-render a scene".
---

# mv-render-cremi — submit clips, under the credit cap

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

The first step that spends real money. Clips follow the IMAGE, not the words (STD-35, NG1-03): do not render before the
images are approved.

## Example

```text
Render the clips.
```

Quotes every job first (`cremi-submit.py quote mv/my-song`), shows the total against the cap, and waits. After a yes it
runs `submit mv/my-song --yes`, polls, and downloads `clips/S01.mp4` and the rest. Every charge lands in
`spend-log.jsonl`.

## In / out (project folder `mv/<slug>/`)

| File | Written by | Content |
|---|---|---|
| `prompts/video/jobs.jsonl` + `prompts/video/<id>.<model>.txt` | mv-video-prompt | one line per job, append-only — the last line of each scene wins, `--model` picks a model (format: [references/jobs-and-manifest.md](references/jobs-and-manifest.md)). Missing ⇒ built from `storyboard.json` `scenes[].video` |
| `project.json` | mv-make | `credit_cap` the user approved |
| **`manifest.jsonl`** | this skill | status log, append-only; the last line of each id wins |
| **`spend-log.jsonl`** | this skill | credits charged (+) and refunded (−) |
| **`clips/<id>.mp4`**, `clips/<id>-last.png` | this skill | downloaded clip; an older copy is moved to `<id>.a<N>.mp4`, never overwritten |
| `frames/chain/<id>-cut.png` | `grab-frame.py` | frame at the cut point, for seamless chaining |

## Every clip goes through the cremi CLI

Any model the CLI lists (`cremi models --type video`). Hard scenes: Seedance 2.0 locks identity with up to 9 images,
Kling chains a first and a last frame. Price: `--quote` per job (live; the repo keeps no price table). A job line may
carry `"lane": "cremi"`; it is the default.

## Workflow

Scripts live in `.claude/skills/mv-render-cremi/scripts/`; run them with `python3 -I`, first argument = the project
folder.

**A. cremi path (costs credits)**

Commands, flags, models, prices: ask the CLI at run time — `cremi --help`, `cremi video --help`,
`cremi models --type video` and https://cremi.ai/llms.txt. Do
not copy them into the repo. Traps seen in real runs (2026-11-25): `image_url` must be directly downloadable — a
redirecting URL is rejected; if the session dies midway the `task_id` is still in `manifest.jsonl`, run `poll` again.

1. Cap: read `project.json`. None yet ⇒ ask the user **once for the whole session** (money rule), mv-make records it.
   No cap, no submission.
2. `cremi-submit.py upload <project>` — local files → URLs (free, saved in `prompts/upload-cache.json`); `--quote` with
   a local file would upload it again every time.
3. `cremi-submit.py quote <project>` — `cremi video … --quote` per job (no charge), prints the total + spent + cap + $.
4. **Stop and show the user the quote table.** A decision ≤ $5 that stays within the cap may be taken on your own; list
   it in your report.
5. `cremi-submit.py submit <project> --yes [--max-concurrent 2]` — submits only jobs whose quote matches the current
   parameters; stops when spent + price > cap; the MCP daily-limit error stops the run for good, no retry. 1–4 jobs at
   a time depending on the plan.
6. `cremi-submit.py poll <project> --wait` — `cremi run get_video_task_status task_id=…` every 15 s (the skill polls
   and downloads itself, it does not rely on a CLI wait flag), downloads with curl, takes the last frame (the
   provider's URL when there is one, otherwise ffmpeg).
7. `cremi-submit.py total <project>` — status table + total spent.

**You run steps 2–7 yourself** — in Claude Code and in Codex alike, once the user has approved the cap and seen the
quote: submit, poll, download and report the clips. Do not hand the commands to the user to type. A clip takes minutes:
Claude Code runs `poll --wait` in the background; in Codex run `poll <project>` without `--wait` (one check, returns at
once) every 30–60 s until every clip is `downloaded`, because a long `--wait` can outlast one shell call. Codex needs
the repo's `.codex/config.toml` (network) loaded — the folder must be trusted — or every `cremi` call fails with
"fetch failed".

**B. Singing scenes**
- A singing scene's audio slice opens exactly at the vocal entry (`clips/audio/slices.json`, R5 item 7 / NG5-01 — the
  cause of early lip-sync is silence at the start of the slice). A job built against a different edge
  (`slice_start_ms` in jobs.jsonl ≠ the slice) ⇒ rerun `build-video-prompts.py --audio …` before submitting; do not
  submit a clip whose shot marks do not match the slice.
- Send the face image and the full-body image separately rather than one multi-panel sheet when a model copies the
  whole sheet into the clip (NG4-14).

**C. Chaining clips (NG2-10, NG2-11)** — [references/clip-chaining.md](references/clip-chaining.md)
- For one continuous camera move: `grab-frame.py <project> --from S24` takes the frame **at the cut point** (not the
  last frame of the file); check the face is clear, then give the next job `"chain_mode": "i2v"`,
  `"image": "frames/chain/S24-cut.png"`.
- To cut to a new angle with the same state: no i2v needed; write `continues_from` mode `state`.

**D. Redo** — mv-clip-qa writes `qa/redo.txt`. Fix the prompt/image first, then `quote --only <ids>` →
`submit --only <ids>`. Do not limit the number of redos (MQ1-29), but redoing with the same prompt rarely helps on H3
(NG4-07): change the scene narration.

## Rules (with sources)

- `--quote` before every paid command; add up against the cap; ~1/5 of render money is redos ⇒ budget +20 % (MQ1-32).
- Clip length = `ceil(scene window)` in whole seconds, trimmed back at assembly (STD-20). H3 is at most 15 s.
- Splitting one scene into two clips "to keep the face" is negative (MQ2-13); 13–15 s clips do not "run out of
  battery" (MQ2-11).
- Seedance 2.0: the first frame (`--image`) excludes reference images (MQ2-28). H3/Seedance 2.5/Wan/PixVerse treat
  `image_url` as a reference, not a first frame (`list_video_models`).
- Keep a good take as a FILE, not as prompt + seed (STD-55); the seed is ignored on the provider path (AB-28).
- Provider rejects the audio: resending as is only works ~1/2 of the time; render without music (MQ2-29).
- Comparing two prompts needs ≥10 scenes, the unit is the scene (AB-02, MQ2-46) — one pair of renders proves nothing.

## Approvals

- **Before a cremi submission:** show the quote table (id, model, seconds, credits, total, spent, cap, $). The user
  approves the cap once.
- **Before i2v chaining:** show `frames/chain/<id>-cut.png` — is the face clear.
- **After download:** move on to mv-clip-qa; the user looks at the contact sheet and decides on redos.

## Naming

| You may say | Term | Meaning |
|---|---|---|
| quote | `--quote` (`quote_only`) | prints the price, charges nothing (local files still get uploaded) |
| model tier | Budget / Standard / Ultra | MiniMax H3 · Seedance 2.0 · Seedance 2.5 |
| chain clips | end-image chaining / i2v extension | the frame at the cut point becomes the first frame of the next clip |
| provider's last frame | `last_frame_url` | last frame Seedance returns; not the frame the audience sees |
| MCP daily limit | daily MCP credit limit | 10,000 cr/day by default, resets 00:00 UTC |
| spend log | spend log | `spend-log.jsonl` |

## Defaults (open decisions)

- Cap: none until the user sets one — the skill asks once and spends nothing without it.
- Credits convert at $0.0125–0.016/cr (customer top-up prices, November 2026).
