# SketchyStudio

An **Agent Skill** and standalone **1080×1920 (24 FPS) YouTube Shorts automation engine** built for **Termux on Android (`3 GB` RAM constraint)** and Linux, powered by **Pillow + FFmpeg `rawvideo` piping**, **Edge-TTS**, **Gemini** script generation, and **Wikimedia Commons** copyright-safe media fetching.

---

## Install as an Agent Skill

Clone directly into your agent skills directory (Antigravity, Codex, Claude Code, etc.):

```bash
git clone https://github.com/vybhvdev/SketchyStudio.git ~/.agents/skills/sketchy-studio
```

Or install using `skills`:

```bash
npx skills add vybhvdev/SketchyStudio
```

Once installed, the agent automatically reads [SKILL.md](SKILL.md) along with [references/story-formula.md](references/story-formula.md), [references/script-schema.md](references/script-schema.md), and [examples/sample_script.json](examples/sample_script.json) whenever you ask for a historical / absurd true-story Short.

---

## Skill & Project Layout

```text
SketchyStudio/
├── SKILL.md                     # Agent Skill instructions & workflow
├── sketchy_studio.py            # Core 1080x1920 (24 FPS) Pillow + FFmpeg engine
├── commons_fetcher.py           # Wikimedia Commons copyright-safe media downloader
├── scripts/
│   └── setup.sh                 # Dependency check & Python setup helper
├── references/
│   ├── story-formula.md         # 5-stage absurd history beat formula
│   └── script-schema.md         # Full JSON schema, motion presets & safe zones
├── examples/
│   └── sample_script.json       # Ready-to-render 12-scene demo script
├── requirements.txt
└── README.md
```

---

## Features

- **Low-Memory Video Pipeline (`sketchy_studio.py`)**
  - Streams composited 1080×1920 frames directly into FFmpeg via `rawvideo` pipe (avoids MoviePy memory spikes).
  - Forces IPv4 socket resolution to prevent Android/Termux IPv6 DNS timeouts.
  - Threaded `BackgroundLoader` for smooth background rendering.
  - Motion presets (`pop_in`, `talk_bounce`, `shake`, `slide_left`, `slide_right`, `zoom_punch`), safe-zone subtitle rendering, and spritesheet slicing (`slice_spritesheet`).
  - Built-in synthetic SFX, synthetic BGM, and procedural background generators.
  - Automatic Edge-TTS voiceover generation synced to scene durations.
  - Optional Gemini REST script generation (`generate_script_with_gemini`) with zero heavy SDK dependencies.

- **Copyright-Safe Media Fetcher (`commons_fetcher.py`)**
  - Queries the Wikimedia Commons API and strictly allows **Public Domain** (`PD`, `PD-US`, `PD-old`, `PD-Art`, `PD-Gov`, `CC0`) and commercial-safe Creative Commons (`CC-BY`, `CC-BY-SA`) assets while rejecting `NC` / `ND` licenses.
  - Auto-extracts high-resolution thumbnails and generates 24 FPS Ken Burns motion `.mp4` background clips.
  - Automatically logs attributions and license metadata to `assets/ATTRIBUTIONS.md` and `assets/licenses.json`.

---

## Standalone CLI Usage

### 1. Check / Install Requirements
```bash
bash scripts/setup.sh
```
Requires Python 3.10+, `ffmpeg`, and `ffprobe` on `PATH`.

### 2. Generate a Script & Render a Short
Set your Gemini API key (only required for `--generate`):
```bash
export GEMINI_API_KEY="your-gemini-api-key"
python3 sketchy_studio.py -g "The Man Who Sold the Eiffel Tower Twice" --render
```

### 3. Render from an Existing `script.json`
```bash
python3 sketchy_studio.py -s examples/sample_script.json -o output/short.mp4
```

Optional audio & TTS flags:
```bash
python3 sketchy_studio.py -s script.json -o output/short.mp4 \
  --voice en-US-GuyNeural --rate "+22%" \
  --bgm path/to/music.mp3 --bgm-vol "-12dB"
```

### 4. Generate TTS Voiceovers Only (Sync Durations)
```bash
python3 sketchy_studio.py -s script.json --tts-only
```

### 5. Slice a Character Spritesheet
```bash
python3 sketchy_studio.py --slice spritesheet.png assets/characters/hero
```

### 6. Fetch Copyright-Safe Backgrounds for a `script.json`
```bash
python3 commons_fetcher.py -s script.json
```
Or fetch a single asset directly:
```bash
python3 commons_fetcher.py -q "Eiffel Tower 1925" -o assets/backgrounds/eiffel.jpg --type image
```
