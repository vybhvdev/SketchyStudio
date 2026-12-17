# SketchyStudio Script Schema & Asset Reference

Each `script.json` file is a JSON array of scene objects rendered sequentially at `1080x1920`, `24 FPS`.

## Canvas & Safe Zones

- **Canvas**: `1080 x 1920` (`9:16` vertical Shorts) at `24 FPS`.
- **Character display height**: `860px` (`CHAR_TARGET_HEIGHT`), planted at `GROUND_Y = 1380` (`GROUND_Y_LOW = 1420` for `bottom_center`).
- **Subtitles**: Centered around `SUBTITLE_Y = 1500` so characters stay clear above captions and captions stay clear above bottom platform UI.
- **Props safe zone**: Top-center area `y = 220..430` (max `380 x 210px`), rendered **behind** characters so props never block faces or hats.

## Scene Object Fields

| Field | Type | Default | Description |
| --- | --- | --- | --- |
| `subtitle` | `string` | `""` | Short, punchy on-screen caption (aim for <= 8 words). Also used for TTS if `vo` is omitted. |
| `vo` | `string` | `subtitle` | Spoken narration text passed to `edge-tts`. Prefer writing numbers/dates as spoken words. |
| `audio` | `string \| null` | auto | Relative path under `assets/audio/` if supplying pre-recorded voiceover clips. |
| `duration` | `float` | synced to TTS (or `3.0`) | Scene duration in seconds (overwritten automatically when TTS runs). |
| `bg` | `string` | procedural dark parchment | Background image/video filename in `assets/backgrounds/`. |
| `bg_query` | `string \| null` | `null` | Wikimedia Commons search query used by `commons_fetcher.py` when `bg` does not exist locally. |
| `bg_type` | `"image" \| "video"` | `"image"` | Media type hint for `commons_fetcher.py`. |
| `char` | `string` | `null` | Relative path in `assets/characters/` or `assets/narrator/` (e.g. `"narrator/narrator_shocked.png"`). |
| `pos` | `string` | `"center"` | Horizontal character anchor: `"center"` (540), `"left"` (270), `"right"` (740), `"bottom_center"` (540). |
| `flip` | `bool` | `false` | Mirror the primary character horizontally. |
| `scale` | `float` | `1.0` | Optional character scale multiplier (`char_scale` alias also accepted). |
| `x_offset` | `int` | `0` | Optional horizontal pixel offset (`pos_offset` alias also accepted). |
| `secondary_char` | `string \| null` | `null` | Optional reaction sprite shown in a bottom corner. |
| `secondary_pos` | `"bottom_left" \| "bottom_right"` | `"bottom_left"` | Corner placement for `secondary_char`. |
| `secondary_flip` | `bool` | `false` | Mirror `secondary_char` horizontally. |
| `prop` | `string \| null` | `null` | Optional transparent PNG under `assets/props/` that pops in mid-scene. |
| `prop_pos` | `string` | `"upper_center"` | `"upper_center"` / `"center"` / `"top_center"` (540, 325), `"upper_left"` / `"top_left"` (380, 325), `"upper_right"` / `"top_right"` (700, 325). |
| `prop_time` | `float` | `0.30` | Delay in seconds from scene start before `prop` pops in. |
| `motion` | `string` | `"pop_in"` | Character animation preset (see below). |
| `sfx` | `string \| null` | `null` | Sound effect filename under `assets/sfx/`. |

## Motion Presets (`motion`)

- `pop_in` — Elastic overshoot scale (`0.0 -> 1.15 -> 1.0` over `0.22s`), then talking bounce.
- `talk_bounce` — Continuous subtle squash-and-stretch anchored at the character's feet while audio plays.
- `shake` — Decaying high-energy X/Y jitter (`0.35s`) with a `1.12x` scale punch (great for shock/facepalm beats).
- `slide_left` — Cubic ease-out slide in from off-screen right (`0.30s`).
- `slide_right` — Cubic ease-out slide in from off-screen left (`0.30s`).
- `zoom_punch` — Immediate `1.25x` close-up framing on upper body/face for comedic emphasis.

## Built-in Asset Directories & Auto-Generated Audio

Running `sketchy_studio.py` initializes `assets/` automatically:

- `assets/narrator/` — Stickman narrator poses (transparent PNGs).
- `assets/characters/` — Historical/story character poses (transparent PNGs).
- `assets/props/` — Supporting visual props (transparent PNGs).
- `assets/backgrounds/` — `.jpg`, `.png`, `.mp4`, or `.webm` backgrounds (`default_dark_parchment.jpg` generated automatically).
- `assets/sfx/` — Auto-generates `whoosh.wav`, `pop.wav`, `vine_boom.wav`, `cash.wav` if missing.
- `assets/music/` — Auto-generates a subtle procedural BGM track if empty, or supply `--bgm path/to/track.mp3`.
- `assets/audio/` — Generated/cached TTS clips per scene.
