---
name: sketchy-studio
description: >-
  Creates 1080x1920 (24 FPS) vertical YouTube Shorts in a sketchy historical
  storytelling style (optimized for 3 GB RAM / Termux and Linux) using Pillow +
  FFmpeg rawvideo piping, Edge-TTS narration, optional character spritesheet
  slicing, and copyright-safe Wikimedia Commons backgrounds. Use when the user
  asks for a SketchyTimeline-style history Short, an absurd true-story cartoon
  Short, a sprite-based stickman Short, or mentions "SketchyStudio" or
  "sketchy_studio".
---

# SketchyStudio

Produces narrated `1080x1920` (`24 FPS`) vertical Shorts by streaming composited Pillow frames directly to FFmpeg, with built-in Edge-TTS voiceovers, synthetic SFX/BGM fallbacks, spritesheet slicing, and copyright-safe Wikimedia Commons backgrounds.

## Folder Map

- [sketchy_studio.py](./sketchy_studio.py): Main engine (rendering, TTS sync, spritesheet slicer, Gemini script generator).
- [commons_fetcher.py](./commons_fetcher.py): Wikimedia Commons copyright-safe background & Ken Burns clip downloader.
- [setup.sh](./scripts/setup.sh): Dependency check & Python setup script.
- [story-formula.md](./references/story-formula.md): 5-stage absurd-history beat formula (read before writing `script.json`).
- [script-schema.md](./references/script-schema.md): Complete `script.json` fields, motion presets, safe zones, and asset folders.
- [sample_script.json](./examples/sample_script.json): Complete 12-scene reference script.

## Workflow

### 1. Verify Environment
Run [setup.sh](./scripts/setup.sh) from the skill root:
```bash
bash scripts/setup.sh
```
This checks `python3`, `ffmpeg`, `ffprobe`, installs any missing packages from `requirements.txt`, and verifies the Python scripts compile.

### 2. Prepare Character & Prop Sprites (Optional)
If the user supplies a character/narrator spritesheet with a uniform background, slice it into transparent PNGs:
```bash
python3 sketchy_studio.py --slice path/to/spritesheet.png assets/characters/hero
```
Place narrator poses in `assets/narrator/`, story characters in `assets/characters/`, and optional pop-in props in `assets/props/`.

### 3. Write or Generate `script.json`
Read [story-formula.md](./references/story-formula.md) and [script-schema.md](./references/script-schema.md), then either:
- Author `script.json` directly (following [sample_script.json](./examples/sample_script.json)) using available filenames in `assets/` and setting `"bg_query"` on scenes that need Wikimedia Commons backgrounds, **or**
- Generate via Gemini REST when `GEMINI_API_KEY` is configured:
  ```bash
  python3 sketchy_studio.py -g "The Man Who Sold the Eiffel Tower Twice" -s script.json
  ```

### 4. Fetch Copyright-Safe Backgrounds
Ensure every `"bg"` referenced in `script.json` exists locally and has verified Public Domain / CC0 / CC-BY / CC-BY-SA licensing (writes attributions to `assets/ATTRIBUTIONS.md` and `assets/licenses.json`):
```bash
python3 commons_fetcher.py -s script.json
```

### 5. Render the Short
Render with automatic Edge-TTS generation and duration syncing (or pass `--no-tts` if using pre-recorded audio in `assets/audio/`, and optional `--bgm path/to/track.mp3`):
```bash
python3 sketchy_studio.py -s script.json -o output/final_short.mp4 --voice en-US-GuyNeural --rate "+22%"
```

### 6. Verify Output
Before delivering the video:
1. Check stream properties and duration:
   ```bash
   ffprobe -v error -show_entries format=duration -show_entries stream=width,height,codec_name -of default=noprint_wrappers=1 output/final_short.mp4
   ```
2. Spot-check a few rendered frames (or verify subtitle/character safe zones) and deliver `output/final_short.mp4` along with `assets/ATTRIBUTIONS.md` if CC-BY / CC-BY-SA backgrounds were used.
