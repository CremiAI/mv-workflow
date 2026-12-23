"""Templates of the studio preset: image prompts, minimal storyboard + assets for build-video-prompts.py. No network.

Rules taken from mv-video-prompt/references/lipsync.md (singing-shot framing, the singing line, face >= 15 % of the frame
height, nothing covering the mouth) and mv-image-prompt/references/image-models.md (image models, prices).
"""
import math

DEFAULT_MODELS = ["minimax-h3-lite", "minimax-h3-highspeed", "seedance-2.5-flash"]  # cheap · middle · best; all take audio
MAX_SLICE_S = 15.0   # --audio 2–15 s per clip (lipsync.md)
MIN_SLICE_S = 4.0    # shortest clip of the models above
SR = 48000           # samples/second of the WAV slices — slice boundaries are set in samples, so the slices add up to the selected section with 0 samples off
CHARACTER_IMAGE = {"model": "gpt-image-2", "resolution": "2K", "aspect": "3:4"}
STUDIO_IMAGE = {"model": "nano-banana-pro", "resolution": "2K", "aspect": "9:16"}  # keeps the face via --reference
# image prices are read LIVE (scripts/_live_prices.py) — the repo keeps no price table
DEFAULT_ROOM = ("a small professional recording studio at night: acoustic foam panels, a large-diaphragm condenser "
                "microphone with a round pop filter on a boom arm, closed-back headphones, warm practical lamps and "
                "a soft teal glow from the mixing desk behind")


def split_slices(start, end):
    """[(start_s, end_s, first_sample, last_sample)]: split [start, end] evenly into the fewest slices of <= 15 s each."""
    length = end - start
    if length < MIN_SLICE_S:
        raise ValueError(f"selected section {length:.2f} s is shorter than {MIN_SLICE_S:.0f} s (the shortest clip)")
    n = math.ceil(length / MAX_SLICE_S - 1e-9)
    total = round(length * SR)
    edges = [round(i * total / n) for i in range(n + 1)]
    return [(start + a / SR, start + b / SR, a, b) for a, b in zip(edges, edges[1:])]


def character_prompt(name, description):
    return (f"Character reference portrait of {name}: {description.rstrip('. ')}. Upper body, facing the camera, relaxed "
            "neutral expression with lips gently closed, even soft studio light, plain mid-grey seamless background, "
            "sharp natural skin texture, true-to-life colours. One person only, no text, no watermark.")


def studio_prompt(name, room):
    return (f"Vertical 9:16 frame. {name}, the same person as in the reference image (same face, hair and outfit), sits "
            f"on a stool singing in {room.rstrip('. ')}. Medium close-up from the chest up, face turned three-quarters "
            "toward the camera and filling about a quarter of the frame height; the microphone and pop filter sit "
            "beside the face at mouth height, never covering the mouth; headphones on, eyes open, mouth slightly "
            "open mid-phrase. Shallow depth of field, cinematic warm light. Photorealistic, no text, no watermark.")


def shot_text(name):
    return (f"a medium close-up of @{name} seated at the studio microphone, the camera holds almost still with a slow "
            f"push-in. @{name} sings the line, the mouth visibly forming every word in sync, lip-sync is precise and "
            "grounded, every word clearly articulated; the shoulders lift on each breath and the head sways gently "
            "with the beat")


def board_and_assets(cfg, character_url="", studio_url=""):
    """Minimal storyboard.json + assets.json: one singing scene with one shot per slice."""
    name, room = cfg["name"], cfg.get("room") or DEFAULT_ROOM
    scenes = []
    for sl in cfg["slices"]:
        length = sl["end_s"] - sl["start_s"]
        scenes.append({
            "id": sl["id"], "performance": "lipsync", "characters": [name],
            "audio_start_ms": round(sl["start_s"] * 1000), "audio_end_ms": round(sl["end_s"] * 1000),
            "shots": [{"start": 0.0, "end": round(length, 3)}],
            "image": {"url": studio_url, "mode": "scene_ref"} if studio_url else {},
            "lyrics": "",
            "video": {"scene": f"a late-night recording session in {room}",
                      "cast_and_set": f"@{name} alone at the microphone in the studio",
                      "first_frame": f"@{name} mid-phrase at the microphone, medium close-up",
                      "light": "warm practical lamps, soft teal fill from the desk",
                      "shots": [{"text": shot_text(name), "sound": "", "sings": True}]},
        })
    board = {"aspect_ratio": "9:16", "video_model": cfg["models"][0], "style": "photorealistic cinematic music session",
             "scenes": scenes}
    assets = {name: {"kind": "character", "description": cfg["character"], "url": character_url}}
    return board, assets
