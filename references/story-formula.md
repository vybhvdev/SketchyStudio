# SketchyStudio Storytelling Formula (5-Stage Beat Structure)

Target format: **10 to 14 rapid-fire scenes** totaling **30 to 45 seconds** (`~2.5–3.5s` per scene) for high-retention vertical Shorts (`9:16`).

## 5-Stage Story Beat Formula

1. **The Hook (`0–3s`, Scene 1)**
   - Drop the most absurd, scroll-stopping premise immediately—no "In today's video..." intro.
   - Visuals: `"motion": "zoom_punch"`, `"sfx": "vine_boom.wav"`, narrator shocked or high-drama pose.
2. **The Setup (`3–10s`, Scenes 2–4)**
   - Explain the historical loophole, bizarre situation, or context in 2–3 quick beats.
   - Visuals: `"motion": "pop_in"` / `"talk_bounce"`, chalkboard/blueprint or archival background, `"sfx": "whoosh.wav"`.
3. **Enter the Subject / Scammer (`10–18s`, Scenes 5–7)**
   - Introduce the main historical character making their move while the stickman narrator reacts from a corner (`secondary_char`).
   - Visuals: `"motion": "slide_left"` or `"slide_right"`, `"sfx": "pop.wav"`.
4. **The Twist / Execution (`18–30s`, Scenes 8–10)**
   - Show the audacious turning point or disaster unfolding. Vary framing (`zoom_punch`, `shake`, `pos` changes) every 2–3 seconds to keep visual momentum.
   - Visuals: `"sfx": "cash.wav"`, `"whoosh.wav"`, or `"vine_boom.wav"`.
5. **The Aftermath Punchline (`30–45s`, Scenes 11–13)**
   - Deliver the unexpected historical aftermath and end on a crisp punchline or light CTA.
   - Visuals: `"motion": "shake"` or `"zoom_punch"`, `"sfx": "pop.wav"` / `"vine_boom.wav"`.

## Writing Guidelines

- **Keep `subtitle` punchy**: under ~8 words per scene so captions render in 1–2 large, readable lines at `SUBTITLE_Y = 1500`.
- **Keep `vo` natural**: write short spoken sentences (`1–2` sentences per scene) and spell out numbers/years cleanly for `edge-tts` if needed.
- **Asset consistency**: when writing `script.json` manually (or via `-g`), list only character/prop filenames that actually exist under `assets/narrator/`, `assets/characters/`, and `assets/props/`—or omit missing characters so the narrator/background carries the shot cleanly.
- **Copyright-safe backgrounds**: set `"bg_query"` on scenes whose `"bg"` isn't in `assets/backgrounds/` yet so `commons_fetcher.py` fetches Public Domain / CC0 / CC-BY Wikimedia Commons assets and records attributions in `assets/ATTRIBUTIONS.md`.
