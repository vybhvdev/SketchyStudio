# SketchyStudio

A standalone, low-RAM (`3 GB` constraint) **1080×1920 (24 FPS) YouTube Shorts automation engine** built for **Termux on Android** and Linux, powered by **Pillow + FFmpeg `rawvideo` piping**, **Edge-TTS**, **Gemini** script generation, and **Wikimedia Commons** copyright-safe media fetching.

---

## Features

- **Low-Memory Video Pipeline (`sketchy_studio.py`)**
  - Streams composited 1080×1920 frames directly into FFmpeg via `rawvideo` pipe (avoids MoviePy memory spikes).
  - Forces IPv4 socket resolution to prevent Android/Termux IPv6 DNS timeouts.
  - Threaded `BackgroundLoader` for smooth background rendering.
  - Motion presets (`calculate_motion_transform`), safe-zone subtitle rendering, and spritesheet slicing (`slice_spritesheet`).
  - Built-in synthetic SFX, synthetic BGM, and procedural background generators.
  - Automatic Edge-TTS voiceover generation synced to scene durations.
  - Optional Gemini REST script generation (`generate_script_with_gemini`) with zero heavy SDK dependencies.

- **Copyright-Safe Media Fetcher (`commons_fetcher.py`)**
  - Queries the Wikimedia Commons API and strictly allows **Public Domain** (`PD`, `PD-US`, `PD-old`, `PD-Art`, `PD-Gov`, `CC0`) and commercial-safe Creative Commons (`CC-BY`, `CC-BY-SA`) assets while rejecting `NC` / `ND` licenses.
  - Auto-extracts high-resolution thumbnails and generates 24 FPS Ken Burns motion `.mp4` background clips.
  - Automatically logs attributions and license metadata to `assets/ATTRIBUTIONS.md` and `assets/licenses.json`.

---

## Requirements

- **Python 3.10+**
- **FFmpeg** (`ffmpeg` and `ffprobe` on `PATH`)
- Python packages:
  ```bash
  pip install -r requirements.txt
  ```

---

## Usage

### 1. Generate a script & render a Short
Set your Gemini API key (only required for `--generate`):
```bash
export GEMINI_API_KEY="your-gemini-api-key"
python sketchy_studio.py -g "The Man Who Sold the Eiffel Tower Twice" --render
```

### 2. Render from an existing `script.json`
```bash
python sketchy_studio.py -s script.json -o output/short.mp4
```

Optional audio & TTS flags:
```bash
python sketchy_studio.py -s script.json -o output/short.mp4 \
  --voice en-US-GuyNeural --rate "+22%" \
  --bgm path/to/music.mp3 --bgm-vol "-12dB"
```

### 3. Generate TTS voiceovers only (and sync durations)
```bash
python sketchy_studio.py -s script.json --tts-only
```

### 4. Slice a character spritesheet
```bash
python sketchy_studio.py --slice spritesheet.png hero
```

### 5. Fetch copyright-safe backgrounds for a `script.json`
```bash
python commons_fetcher.py -s script.json
```
Or fetch a single asset directly:
```bash
python commons_fetcher.py -q "Eiffel Tower 1925" -o assets/backgrounds/eiffel.jpg --type image
```
