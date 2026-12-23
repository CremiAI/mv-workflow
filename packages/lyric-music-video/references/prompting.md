# Prompting keyframes and motion

## Keyframe prompt (gpt-image-2.6-sunburst, high, 2K, 16:9)

Pass the character sheet (and an outfit reference, if one was picked) as `reference_image_urls`, then:

```
Cinematic 16:9 film still. The exact same young woman as the reference character sheet (<Name>):
<hair>, <eyes>, <skin details>, <figure> exactly as in the sheet, <signature accessory>.
Outfit exactly as in the second reference: <outfit in words>.
<Scene: place, time of day, light, what she is doing, emotion — one clear action>.
She is centered in frame.
Shot on 35mm film, Kodak Portra 400, muted warm palette, soft haze, gentle grain,
shallow depth of field, photorealistic natural skin texture, indie lyric video aesthetic.
```

Why each part is there:
- Re-describing the face in words, not just "same as reference", keeps identity stable across 16+ images.
- "She is centered in frame" makes both 9:16 crops work without re-generating.
- One shared film-look line gives every shot the same grade, so cuts feel like one video.
- For a faithful edit of an existing image (only change the outfit or the expression), use `complexity=low`.

## Shot list pattern (~16 shots for 3 minutes)

Mix these so no two neighbouring cuts look alike:
- **Intro**: a wide establishing walk-away or landscape.
- **Verse**: intimate interiors (bedroom, window light), close-ups, still poses.
- **Pre-chorus**: rooftop or skyline, building scale.
- **Chorus**: movement and city (sidewalk low angle, shop-window reflections, macro hand on glass, pier at dusk).
- **Bridge**: one open, emotional location (a field, the sea).
- **Outro**: back to the opening location or the bedroom, a quiet look into the lens.

Angles: wide, medium, close-up, macro, low angle, over the shoulder, through glass. Times of day: golden hour, dusk, night bokeh.
Avoid things that read as AI (the user rejected these): fast running, a moving train behind her, crowds, rain-running, high-angle looking-up poses, toothy grins.

## Motion prompt (Kling 2.5 Turbo Pro, image-to-video, 5s)

One camera move + one or two small actions + one ambient detail:

```
Locked camera with a very slow push in. She sits on the bed listening to music, loose strands of hair drift
in a soft breeze, she blinks softly, her gaze drifts toward the window, the sheer curtain sways, dust floats
in the golden sunbeam.
```

`make_clips.py` appends: "Slow, subtle, natural movement only. Cinematic 35mm film look. Her face, expression and outfit stay consistent."

Do: very slow push-in, slow orbit, locked camera, slow side track; blink, breathe, hair in breeze, lower or raise the gaze, touch the headphones; light flicker, dust, steam, raindrops on glass.
Don't: "smile", "laughs", "runs", fast pans, trains or cars rushing past, anything with many people.
For an ending shot: "holding the same calm, gentle expression with lips softly closed, looking into the lens, she blinks slowly once…".

## Outfit test moodboard (one image, ~12 credits)

"A fashion moodboard, 5 full-body looks of the same woman (reference sheet) side by side on a neutral studio background, labelled A B C D E: A) …, B) …". Let the user pick, crop the chosen look out with PIL, upload it, and use it as the second reference image for the outdoor keyframes. Different outfits per location group (e.g. outfit A outside, the original tank top in bedroom scenes) are fine and add variety.
