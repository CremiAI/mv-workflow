# Privacy and network

This repo has **no telemetry**: none of its code reports usage, errors or analytics anywhere. Your songs, lyrics and
projects stay in `mv/<slug>/` on your machine, except what you send to Cremi to generate. Network traffic comes only
from the tools it runs:

| When | Goes to | What is sent |
|---|---|---|
| `cremi login` | cremi.ai (`/api/cli/auth/start`) | your computer's host name, to label the sign-in request you approve in the browser. The token that comes back is stored in `~/.config/cremi/config.json` |
| every `cremi` command (images, clips, quotes, model lists, `cremi upload`) | cremi.ai, the Cremi MCP endpoint (`/mcp-server/http`) | your Cremi token, the CLI name and version, and the command's input: prompts, model and settings, and the files you upload (reference images, frames, song sections for lip-sync) |
| a finished image or clip | the media URL Cremi returns | a plain download |
| `scripts/doctor.py` | registry.npmjs.org (latest CLI version), huggingface.co (the whisper.cpp model, once), cremi.ai/install.sh (only when you agree to install the CLI) | nothing about you |
| first song analysis | PyTorch Hub / Hugging Face model downloads | nothing about you |
| optional, only if you set it up | packages: Codex CLI → ChatGPT (lyric-music-video: the song brief for concepts and fonts, and the keyframe contact sheet for a critique, with your own ChatGPT login), Mixkit / Wikimedia downloads and model files from GitHub, Google Storage and Hugging Face (dance-to-video) | what that tool needs |

The `cremi` CLI is a separate MIT-licensed package (`npm view @cremi_ai/cli`); `--server` / `CREMI_SERVER_URL` point it
at another server. What Cremi does with uploads is covered by Cremi's [Terms of Service](https://cremi.ai/tos) and
[Privacy Policy](https://cremi.ai/privacy-policy).
