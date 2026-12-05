#!/usr/bin/env python3
"""
sketchy_studio.py - Standalone Video Automation Engine for @SketchyTimeline
Optimized for Termux on Android (3 GB RAM constraint)
Pillow + FFmpeg rawvideo pipe | 1080x1920 (24 FPS) YouTube Shorts
"""

import os
import sys
import math
import time
import json
import shutil
import wave
import re
import struct
import socket
import argparse
import subprocess
import requests
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

# Force IPv4 socket resolution to prevent Android/Termux IPv6 unreachable delay
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(*args, **kwargs):
    res = _orig_getaddrinfo(*args, **kwargs)
    ipv4 = [r for r in res if r[0] == socket.AF_INET]
    return ipv4 if ipv4 else res
socket.getaddrinfo = _ipv4_getaddrinfo

# ==============================================================================
# CONFIGURATION & CONSTANTS
# ==============================================================================
CANVAS_W = 1080
CANVAS_H = 1920
FPS = 24
FRAME_DURATION = 1.0 / FPS

# Safe-zone anchors for vertical Shorts (Character above subtitles, subtitles in safe zone)
CHAR_TARGET_HEIGHT = 860   # Base character display height
GROUND_Y = 1380            # Planted feet position (completely above subtitle area)
GROUND_Y_LOW = 1420        # For "bottom_center" anchor
SUBTITLE_Y = 1500          # Subtitle center anchor (safe from mobile UI & character overlap)

# Character horizontal anchor positions: left is shifted inward by +85px (240 instead of 155)
POSITIONS = {
    "center": 540,
    "left": 270,
    "right": 740,
    "bottom_center": 540,
    "bottom_left": 270,
    "bottom_right": 840
}

# Dedicated top-center safe zone for props (y = 220 to 430, centered at x = 540, max width 380px)
# Rendered BEHIND character layer so props never overlap faces, eyes, or hats
PROP_SAFE_ZONE_Y_MIN = 220
PROP_SAFE_ZONE_Y_MAX = 430
PROP_MAX_WIDTH = 380
PROP_MAX_HEIGHT = PROP_SAFE_ZONE_Y_MAX - PROP_SAFE_ZONE_Y_MIN  # 210px

PROP_POSITIONS = {
    "upper_center": (540, 325),
    "center": (540, 325),
    "top_center": (540, 325),
    "upper_left": (380, 325),
    "upper_right": (700, 325),
    "top_left": (380, 325),
    "top_right": (700, 325)
}

# Directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
NARRATOR_DIR = os.path.join(ASSETS_DIR, "narrator")
CHARACTERS_DIR = os.path.join(ASSETS_DIR, "characters")
BACKGROUNDS_DIR = os.path.join(ASSETS_DIR, "backgrounds")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")
AUDIO_DIR = os.path.join(ASSETS_DIR, "audio")
MUSIC_DIR = os.path.join(ASSETS_DIR, "music")
PROPS_DIR = os.path.join(ASSETS_DIR, "props")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DOWNLOAD_EXPORT_DIR = "/sdcard/Download/Sketchy_Studio"


# ==============================================================================
# FOLDER SETUP & DEMO ASSETS INITIALIZATION
# ==============================================================================
def init_directories():
    """Ensure all required asset and export directories exist."""
    dirs = [
        NARRATOR_DIR, CHARACTERS_DIR, BACKGROUNDS_DIR, SFX_DIR, AUDIO_DIR,
        MUSIC_DIR, PROPS_DIR, OUTPUT_DIR, DOWNLOAD_EXPORT_DIR
    ]
    for d in dirs:
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass


def generate_synthetic_sfx():
    """Create essential sound effects (.wav) if sfx directory is empty."""
    sfx_files = {
        "whoosh.wav": "whoosh",
        "pop.wav": "pop",
        "vine_boom.wav": "boom",
        "cash.wav": "cash"
    }
    sample_rate = 44100
    
    for filename, sfx_type in sfx_files.items():
        filepath = os.path.join(SFX_DIR, filename)
        if os.path.exists(filepath):
            continue
            
        data = bytearray()
        if sfx_type == "pop":
            # Quick 800Hz sine blip with rapid exponential decay (0.12s)
            duration = 0.12
            n_samples = int(sample_rate * duration)
            for i in range(n_samples):
                t = i / sample_rate
                decay = math.exp(-35.0 * t)
                freq = 850.0 - 400.0 * (t / duration)
                val = int(32767 * 0.75 * decay * math.sin(2.0 * math.pi * freq * t))
                val = max(-32768, min(32767, val))
                data.extend(struct.pack('<h', val))
                
        elif sfx_type == "whoosh":
            # Filtered noise frequency sweep (0.28s)
            duration = 0.28
            n_samples = int(sample_rate * duration)
            np.random.seed(101)
            raw_noise = np.random.uniform(-1.0, 1.0, n_samples)
            t_arr = np.linspace(0, 1, n_samples)
            envelope = np.sin(t_arr * np.pi) ** 1.8
            filtered = raw_noise * envelope * 0.6
            for val_f in filtered:
                val = int(val_f * 32767)
                data.extend(struct.pack('<h', max(-32768, min(32767, val))))
                
        elif sfx_type == "boom":
            # Low 55Hz sub-bass punch with slow decay (0.65s)
            duration = 0.65
            n_samples = int(sample_rate * duration)
            for i in range(n_samples):
                t = i / sample_rate
                decay = math.exp(-4.5 * t)
                freq = 60.0 - 25.0 * (t / duration)
                val = int(32767 * 0.95 * decay * math.sin(2.0 * math.pi * freq * t))
                data.extend(struct.pack('<h', max(-32768, min(32767, val))))
                
        elif sfx_type == "cash":
            # Dual chime bell ping (0.35s)
            duration = 0.35
            n_samples = int(sample_rate * duration)
            for i in range(n_samples):
                t = i / sample_rate
                decay = math.exp(-12.0 * t)
                sig = 0.5 * math.sin(2.0 * math.pi * 1950.0 * t) + 0.5 * math.sin(2.0 * math.pi * 2600.0 * t)
                val = int(32767 * 0.7 * decay * sig)
                data.extend(struct.pack('<h', max(-32768, min(32767, val))))
                
        try:
            with wave.open(filepath, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(data)
        except Exception:
            pass


def generate_synthetic_bgm():
    """Generates a bouncy comedic pizzicato background music track (.wav) if music directory is empty."""
    cache_path = os.path.join(MUSIC_DIR, "sneaky_comedy_heist.wav")
    if os.path.exists(cache_path):
        return cache_path
        
    sr = 44100
    bpm = 120
    beat_len = 60.0 / bpm
    total_dur = 16.0
    n_samples = int(sr * total_dur)
    audio = np.zeros(n_samples)

    # 1. Pizzicato walking bass
    notes = [146.83, 174.61, 196.00, 207.65, 220.00, 196.00, 174.61, 164.81] * 4
    for beat_idx, freq in enumerate(notes):
        start_t = beat_idx * beat_len
        idx_start = int(start_t * sr)
        dur = 0.35
        idx_end = min(n_samples, idx_start + int(dur * sr))
        seg_len = idx_end - idx_start
        if seg_len <= 0: continue
        t_seg = np.linspace(0, dur, seg_len, endpoint=False)
        env = np.exp(-12.0 * t_seg)
        wave_val = (
            0.6 * np.sin(2 * np.pi * freq * t_seg) +
            0.3 * np.sin(2 * np.pi * freq * 2 * t_seg) +
            0.15 * np.sin(2 * np.pi * freq * 3 * t_seg)
        )
        audio[idx_start:idx_end] += wave_val * env * 0.45

    # 2. Upbeat playful melody
    melody = [
        (1.5, 587.33), (2.5, 622.25), (3.5, 659.25),
        (5.5, 587.33), (6.5, 523.25), (7.5, 493.88),
        (9.5, 587.33), (10.5, 622.25), (11.5, 659.25),
        (13.5, 698.46), (14.5, 659.25), (15.5, 587.33)
    ] * 2
    for mel_beat, freq in melody:
        start_t = (mel_beat % 16.0) * beat_len
        idx_start = int(start_t * sr)
        dur = 0.22
        idx_end = min(n_samples, idx_start + int(dur * sr))
        seg_len = idx_end - idx_start
        if seg_len <= 0: continue
        t_seg = np.linspace(0, dur, seg_len, endpoint=False)
        env = np.exp(-16.0 * t_seg)
        wave_val = 0.5 * np.sin(2 * np.pi * freq * t_seg) + 0.3 * np.sin(2 * np.pi * freq * 2 * t_seg)
        audio[idx_start:idx_end] += wave_val * env * 0.25

    # 3. Sneaky tiptoe percussion
    np.random.seed(42)
    for i in range(int(total_dur / 0.25)):
        p_t = i * 0.25
        idx_start = int(p_t * sr)
        dur = 0.04 if i % 2 == 1 else 0.07
        idx_end = min(n_samples, idx_start + int(dur * sr))
        seg_len = idx_end - idx_start
        if seg_len <= 0: continue
        t_seg = np.linspace(0, dur, seg_len, endpoint=False)
        env = np.exp(-40.0 * t_seg)
        noise = np.random.uniform(-1, 1, seg_len)
        wb_freq = 950.0 if i % 4 == 2 else 720.0
        wb_tone = np.sin(2 * np.pi * wb_freq * t_seg) * 0.4
        audio[idx_start:idx_end] += (noise * 0.15 + wb_tone * 0.2) * env

    audio = np.clip(audio / (np.max(np.abs(audio)) + 1e-4) * 0.75, -0.95, 0.95)
    int_data = (audio * 32767).astype(np.int16)
    try:
        with wave.open(cache_path, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(int_data.tobytes())
    except Exception:
        pass
    return cache_path


def generate_procedural_background():
    """Generates an aesthetic dark textured parchment background with radial vignette."""
    cache_path = os.path.join(BACKGROUNDS_DIR, "default_dark_parchment.jpg")
    if os.path.exists(cache_path):
        return cache_path
        
    w, h = CANVAS_W, CANVAS_H
    y, x = np.ogrid[:h, :w]
    cy, cx = h / 2.0, w / 2.0
    r = np.sqrt(((x - cx) / (w * 0.62)) ** 2 + ((y - cy) / (h * 0.62)) ** 2)
    vignette = np.clip(1.0 - 0.45 * (r ** 1.8), 0.22, 1.0)
    
    # Base warm aged slate/charcoal tones
    base_r = 44 * vignette
    base_g = 40 * vignette
    base_b = 36 * vignette
    
    np.random.seed(77)
    noise = np.random.normal(0, 3.2, (h, w))
    r_chan = np.clip(base_r + noise, 0, 255).astype(np.uint8)
    g_chan = np.clip(base_g + noise, 0, 255).astype(np.uint8)
    b_chan = np.clip(base_b + noise * 0.8, 0, 255).astype(np.uint8)
    
    bg_arr = np.dstack([r_chan, g_chan, b_chan])
    im = Image.fromarray(bg_arr, 'RGB')
    im.save(cache_path, quality=93)
    return cache_path


def create_demo_script_if_needed(script_path):
    """Creates an upgraded sample 30-40s demo script.json following the 5-stage story beat formula."""
    if os.path.exists(script_path):
        return
        
    demo_data = [
        # 1. The Hook (0-3s)
        {
            "duration": 2.8,
            "bg": "eiffel_tower_sunset.jpg",
            "char": "narrator/narrator_shocked.png",
            "pos": "center",
            "flip": False,
            "motion": "zoom_punch",
            "subtitle": "In 1925, ONE MAN SOLD THE EIFFEL TOWER... TWICE!",
            "sfx": "vine_boom.wav"
        },
        # 2. The Setup (3-10s)
        {
            "duration": 2.6,
            "bg": "chalkboard_blueprint.jpg",
            "char": "narrator/narrator_chalkboard.png",
            "pos": "left",
            "flip": False,
            "motion": "pop_in",
            "subtitle": "Paris was broke and the tower was rusting into oblivion.",
            "sfx": "whoosh.wav"
        },
        {
            "duration": 2.8,
            "bg": "chalkboard_blueprint.jpg",
            "char": "narrator/narrator_explaining.png",
            "pos": "left",
            "flip": False,
            "motion": "talk_bounce",
            "subtitle": "The newspapers wrote: 'Tearing it down might actually save money.'",
            "sfx": None
        },
        # 3. Enter the Scammer (10-18s)
        {
            "duration": 2.7,
            "bg": "vintage_newspaper_parchment.jpg",
            "char": "characters/lustig_smug.png",
            "pos": "right",
            "flip": False,
            "motion": "slide_left",
            "subtitle": "Enter Count Victor Lustig: history's smoothest con artist.",
            "sfx": "pop.wav"
        },
        {
            "duration": 2.6,
            "bg": "vintage_newspaper_parchment.jpg",
            "char": "characters/lustig_gesture.png",
            "pos": "right",
            "flip": False,
            "motion": "talk_bounce",
            "subtitle": "He forged government stationery and summoned Paris's top scrap dealers.",
            "sfx": None
        },
        {
            "duration": 2.5,
            "bg": "default_dark_parchment.jpg",
            "char": "narrator/narrator_sneaky.png",
            "pos": "left",
            "flip": False,
            "motion": "pop_in",
            "subtitle": "He whispered: 'The sale is a secret. Public would riot.'",
            "sfx": "whoosh.wav"
        },
        # 4. The Twist / Execution (18-30s)
        {
            "duration": 2.8,
            "bg": "default_dark_parchment.jpg",
            "char": "characters/lustig_bribe.png",
            "pos": "center",
            "flip": False,
            "motion": "zoom_punch",
            "subtitle": "Dealer André Poisson was suspicious... so Lustig played the 'corrupt official'.",
            "sfx": None
        },
        {
            "duration": 2.7,
            "bg": "default_dark_parchment.jpg",
            "char": "characters/lustig_bribe.png",
            "pos": "right",
            "flip": False,
            "motion": "talk_bounce",
            "subtitle": "Poisson paid the fake contract PLUS a massive secret bribe!",
            "sfx": "cash.wav"
        },
        {
            "duration": 2.5,
            "bg": "eiffel_tower_sunset.jpg",
            "char": "characters/lustig_running.png",
            "pos": "center",
            "flip": False,
            "motion": "slide_right",
            "subtitle": "Lustig hopped the next steam train to Vienna with a suitcase of cash!",
            "sfx": "whoosh.wav"
        },
        {
            "duration": 2.6,
            "bg": "chalkboard_blueprint.jpg",
            "char": "narrator/narrator_facepalm.png",
            "pos": "center",
            "flip": False,
            "motion": "shake",
            "subtitle": "Poisson was so humiliated he NEVER EVEN REPORTED IT TO POLICE!",
            "sfx": "vine_boom.wav"
        },
        # 5. The Aftermath Punchline (30-38s)
        {
            "duration": 2.8,
            "bg": "eiffel_tower_sunset.jpg",
            "char": "characters/lustig_triumph.png",
            "pos": "right",
            "flip": False,
            "motion": "talk_bounce",
            "subtitle": "So six months later... Lustig returned to Paris and sold it AGAIN!",
            "sfx": "pop.wav"
        },
        {
            "duration": 2.7,
            "bg": "eiffel_tower_sunset.jpg",
            "char": "narrator/narrator_shrug.png",
            "pos": "center",
            "flip": False,
            "motion": "shake",
            "subtitle": "Subscribe to @SketchyTimeline before someone sells your house.",
            "sfx": "vine_boom.wav"
        }
    ]
    with open(script_path, "w", encoding="utf-8") as f:
        json.dump(demo_data, f, indent=2)
    print(f"✨ Created upgraded 12-scene (32s) demo script at: {script_path}")


# ==============================================================================
# FONT LOADER & SUBTITLE ENGINE
# ==============================================================================
def get_subtitle_font(size=56):
    """Finds high-impact bold condensed fonts on Termux/Android with fallbacks."""
    candidate_paths = [
        "/system/fonts/BarlowSemiCondensed-Black.ttf",
        "/system/fonts/BarlowSemiCondensed-Bold.ttf",
        "/system/fonts/Roboto-Bold.ttf",
        "/system/fonts/DroidSans-Bold.ttf",
        os.path.join(BASE_DIR, "assets/font.ttf")
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def create_subtitle_layer(text, font, canvas_w=CANVAS_W, center_y=SUBTITLE_Y):
    """
    Pre-renders high-contrast, centered captions with black outline in the Shorts safe zone.
    Returns (layer_img, (paste_x, paste_y)) or (None, (0, 0)) if text is empty.
    Word-wrapped to guarantee 90px safe margins on left and right.
    """
    if not text or not text.strip():
        return None, (0, 0)
        
    # Strip any XML/SSML tags like <prosody ...> or </prosody>
    clean_text = re.sub(r'<[^>]+>', '', text).strip()
    if not clean_text:
        return None, (0, 0)
        
    words = clean_text.split()
    lines = []
    current_line = []
    max_w = canvas_w - 180  # 90px margins on left/right
    
    # Measure line widths using scratch image
    scratch = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(scratch)
    for w in words:
        test_line = " ".join(current_line + [w])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        line_w = bbox[2] - bbox[0]
        if line_w <= max_w or not current_line:
            current_line.append(w)
        else:
            lines.append(" ".join(current_line))
            current_line = [w]
    if current_line:
        lines.append(" ".join(current_line))
        
    line_height = 68
    total_text_h = len(lines) * line_height
    start_y = center_y - (total_text_h // 2)
    
    strip_h = total_text_h + 30
    strip_img = Image.new("RGBA", (canvas_w, strip_h), (0, 0, 0, 0))
    strip_draw = ImageDraw.Draw(strip_img)
    
    for i, line in enumerate(lines):
        bbox = strip_draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        x = (canvas_w - w) // 2
        y = (i * line_height) + 10
        
        # Soft dark drop shadow
        strip_draw.text((x + 3, y + 4), line, font=font, fill=(0, 0, 0, 180),
                        stroke_width=6, stroke_fill=(0, 0, 0, 180))
        # Bold primary text: Bright Yellow (#FFE600) with solid black stroke
        strip_draw.text((x, y), line, font=font, fill=(255, 230, 0),
                        stroke_width=7, stroke_fill=(15, 15, 18))
                        
    return strip_img, (0, start_y - 10)


def render_subtitles(draw, text, font, canvas_w=CANVAS_W, center_y=SUBTITLE_Y):
    """Fallback per-frame direct renderer."""
    layer, pos = create_subtitle_layer(text, font, canvas_w, center_y)
    if layer:
        draw._image.paste(layer, pos, layer)


# ==============================================================================
# 2.5D MOTION TRANSFORM ENGINE
# ==============================================================================
def calculate_motion_transform(motion_preset, t, scene_duration, base_pos_name, is_speaking=True):
    """
    Computes mathematical transforms per frame (t = elapsed seconds in scene).
    Anchors to bottom-center of the sprite so feet stay planted during bounces.
    Returns: (scale_x, scale_y, dx, dy)
    """
    base_x = POSITIONS.get(base_pos_name, 540)
    base_y = GROUND_Y_LOW if base_pos_name == "bottom_center" else GROUND_Y
    
    motion = (motion_preset or "").lower().strip()
    
    # Continuous subtle talking bounce while audio is playing (anchored at feet)
    if is_speaking:
        talk_sy = 1.0 + 0.022 * abs(math.sin(t * 11.0))
        talk_sx = 1.0 - (talk_sy - 1.0) * 0.45
    else:
        talk_sy = 1.0 + 0.008 * math.sin(t * 2.5)
        talk_sx = 1.0 - 0.004 * math.sin(t * 2.5)

    if motion == "pop_in":
        # Elastic overshoot scale (0.0 -> 1.15 -> 1.0 over first 0.22s) followed by talking bounce
        pop_dur = 0.22
        if t < pop_dur:
            p = t / pop_dur
            if p < 0.65:
                q = p / 0.65
                s = 1.15 * math.sin(q * math.pi * 0.5)
            else:
                q = (p - 0.65) / 0.35
                s = 1.15 - 0.15 * math.sin(q * math.pi * 0.5)
            return s, s, 0, 0
        else:
            return talk_sx, talk_sy, 0, 0
            
    elif motion == "talk_bounce":
        # Conversational bounce anchored at feet while speaking
        return talk_sx, talk_sy, 0, 0
        
    elif motion == "shake":
        # High-energy (x,y) jitter (+-18px decaying over 0.35s) + 1.12x scale punch
        shake_dur = 0.35
        if t < shake_dur:
            p = t / shake_dur
            decay = (1.0 - p) ** 2
            dx = 18.0 * math.sin(t * 70.0) * decay
            dy = 14.0 * math.cos(t * 85.0) * decay
            s = 1.12 - 0.08 * p
            return s, s, dx, dy
        else:
            return talk_sx, talk_sy, 0, 0
        
    elif motion == "slide_left":
        # Cubic ease-out slide from off-screen right to target pos over 0.30s
        slide_dur = 0.30
        if t < slide_dur:
            p = t / slide_dur
            ease = 1.0 - (1.0 - p) ** 3
            dx = 800.0 * (1.0 - ease)
            return 1.0, 1.0, dx, 0
        else:
            return talk_sx, talk_sy, 0, 0
        
    elif motion == "slide_right":
        # Cubic ease-out slide from off-screen left to target pos over 0.30s
        slide_dur = 0.30
        if t < slide_dur:
            p = t / slide_dur
            ease = 1.0 - (1.0 - p) ** 3
            dx = -800.0 * (1.0 - ease)
            return 1.0, 1.0, dx, 0
        else:
            return talk_sx, talk_sy, 0, 0
        
    elif motion == "zoom_punch":
        # Instant 1.25x close-up crop on upper body/face for comedic emphasis
        dy = 160.0
        if is_speaking:
            sy = 1.25 * talk_sy
            sx = 1.25 * talk_sx
        else:
            pulse = 0.008 * math.sin(t * 3.0)
            sy = 1.25 + pulse
            sx = 1.25 + pulse
        return sx, sy, 0, dy
        
    else:
        # Default talking bounce or breathing
        return talk_sx, talk_sy, 0, 0


# ==============================================================================
# SPRITE SLICER & AUTO-TRANSPARENCY HELPER (--slice)
# ==============================================================================
def slice_spritesheet(sheet_path, out_prefix_or_dir):
    """
    Takes a Canva AI sprite sheet with solid gray/uniform background,
    removes background with anti-aliased edge tolerance and unblending,
    detects bounding boxes, and exports cropped transparent PNGs.
    """
    if not os.path.exists(sheet_path):
        print(f"❌ Error: Sprite sheet file '{sheet_path}' does not exist.")
        return False
        
    print(f"\n🎨 [Slicer] Analyzing sprite sheet: {sheet_path}")
    im = Image.open(sheet_path)
    arr = np.array(im, dtype=float)
    h, w, _ = arr.shape
    
    # 1. Background color estimation from border perimeter
    border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
    bg = np.median(border, axis=0)
    bg_std = float(np.std(border, axis=0).max())
    print(f"   Estimated background color: RGB {bg.astype(int)} (noise std: {bg_std:.2f})")
    
    dist = np.linalg.norm(arr - bg, axis=-1)
    low_thresh = max(6.5, bg_std * 3.2)
    high_thresh = max(32.0, low_thresh * 3.2)
    fg_mask = dist > (low_thresh * 1.5)
    
    # 2. Segment individual sprites using projection valleys
    col_sum = np.sum(fg_mask, axis=0)
    c_gaps = col_sum < 6
    col_bands = []
    in_col = False
    start_c = 0
    for c in range(w):
        if not c_gaps[c] and not in_col:
            in_col = True
            start_c = c
        elif c_gaps[c] and in_col:
            in_col = False
            if c - start_c > 35:
                col_bands.append((start_c, c))
    if in_col and w - start_c > 35:
        col_bands.append((start_c, w))
        
    candidate_boxes = []
    for c1, c2 in col_bands:
        col_fg = fg_mask[:, c1:c2]
        r_sum = np.sum(col_fg, axis=1)
        r_gaps = r_sum < 6
        in_r = False
        start_r = 0
        for r in range(h):
            if not r_gaps[r] and not in_r:
                in_r = True
                start_r = r
            elif r_gaps[r] and in_r:
                in_r = False
                if r - start_r > 35:
                    candidate_boxes.append((c1, start_r, c2, r))
        if in_r and h - start_r > 35:
            candidate_boxes.append((c1, start_r, c2, h))
            
    # Sort boxes in natural reading order: top row left-to-right, then bottom row
    top_boxes = [b for b in candidate_boxes if (b[1] + b[3]) / 2.0 < (h / 2.0)]
    bot_boxes = [b for b in candidate_boxes if (b[1] + b[3]) / 2.0 >= (h / 2.0)]
    top_boxes.sort(key=lambda b: b[0])
    bot_boxes.sort(key=lambda b: b[0])
    ordered_boxes = top_boxes + bot_boxes
    
    if not ordered_boxes:
        print("⚠️ Warning: No distinct sprite clusters found. Exporting whole image cleaned.")
        ordered_boxes = [(0, 0, w, h)]
        
    # Output path resolving
    if os.path.isdir(out_prefix_or_dir):
        out_dir = out_prefix_or_dir
        prefix = "sprite"
    else:
        out_dir = os.path.dirname(out_prefix_or_dir) or "."
        prefix = os.path.basename(out_prefix_or_dir)
    os.makedirs(out_dir, exist_ok=True)
    
    print(f"✂️  Found {len(ordered_boxes)} sprite(s). Removing background & exporting transparent PNGs...")
    exported_paths = []
    
    for idx, (bx1, by1, bx2, by2) in enumerate(ordered_boxes, 1):
        cell_arr = arr[by1:by2, bx1:bx2]
        cell_dist = np.linalg.norm(cell_arr - bg, axis=-1)
        
        # Smooth alpha matting
        alpha = np.clip((cell_dist - low_thresh) / (high_thresh - low_thresh), 0.0, 1.0)
        
        # Color unblending (eliminates fringe halo around outlines)
        safe_alpha = np.maximum(alpha, 1e-4)[..., np.newaxis]
        unblended = (cell_arr - (1.0 - alpha[..., np.newaxis]) * bg) / safe_alpha
        unblended = np.clip(unblended, 0, 255).astype(np.uint8)
        
        rgba = np.dstack([unblended, (alpha * 255).astype(np.uint8)])
        
        # Tight bounding box with 12px padding
        vis = alpha > 0.05
        ys, xs = np.where(vis)
        if len(ys) == 0:
            continue
            
        pad = 12
        y1 = max(0, ys.min() - pad)
        y2 = min(cell_arr.shape[0], ys.max() + pad + 1)
        x1 = max(0, xs.min() - pad)
        x2 = min(cell_arr.shape[1], xs.max() + pad + 1)
        
        cropped_sprite = Image.fromarray(rgba[y1:y2, x1:x2], mode="RGBA")
        out_filename = f"{prefix}_{idx}.png"
        out_filepath = os.path.join(out_dir, out_filename)
        cropped_sprite.save(out_filepath, "PNG")
        exported_paths.append(out_filepath)
        print(f"   ✅ Saved {out_filename} ({cropped_sprite.size[0]}x{cropped_sprite.size[1]}) -> file://{out_filepath}")
        
    print(f"🎉 Successfully sliced and exported {len(exported_paths)} transparent sprites!\n")
    return True


# ==============================================================================
# AUDIO PROBE & PIPELINE HELPERS
# ==============================================================================
def get_audio_duration(file_path):
    """Uses ffprobe to return audio duration in seconds."""
    if not file_path or not os.path.exists(file_path):
        return None
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            file_path
        ]
        res = subprocess.check_output(cmd, stderr=subprocess.DEVNULL).decode("utf-8")
        return float(res.strip())
    except Exception:
        return None


def resolve_asset_path(filename, default_dir):
    """Locates an asset file across common directories."""
    if not filename:
        return None
    base = os.path.basename(filename)
    candidates = [
        filename,
        os.path.join(default_dir, filename),
        os.path.join(ASSETS_DIR, filename),
        os.path.join(BASE_DIR, filename),
        os.path.join(default_dir, base),
        os.path.join(AUDIO_DIR, base),
        os.path.join(MUSIC_DIR, base),
        os.path.join(PROPS_DIR, base),
        os.path.join(NARRATOR_DIR, base),
        os.path.join(CHARACTERS_DIR, base),
        os.path.join(BACKGROUNDS_DIR, base),
        os.path.join(SFX_DIR, base),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


# ==============================================================================
# TTS VOICEOVER GENERATOR (edge-tts + silenceremove)
# ==============================================================================
def generate_fresh_tts_voiceover(scenes, voice="en-US-GuyNeural", rate="+22%", padding=0.06, force=False):
    """
    Generates fresh AI voiceover audio directly from each scene's 'vo' or 'subtitle' text.
    Supports SSML prosody tags (<prosody pitch="+6Hz" rate="+10%">) for punchline emphasis.
    Strips dead silence at the start and end via FFmpeg silenceremove for rapid, snappy cuts.
    Automatically syncs each scene's duration to the trimmed audio clip length + padding.
    """
    import asyncio
    import hashlib
    try:
        import edge_tts
    except ImportError:
        print("⚠️ edge_tts not found. Please install via: pip install edge-tts")
        return False

    os.makedirs(AUDIO_DIR, exist_ok=True)
    
    # Auto-detect voice, rate, or script text changes to invalidate stale audio cache
    key_file = os.path.join(AUDIO_DIR, ".tts_cache_key")
    current_key = f"{voice}_{rate}_" + hashlib.md5(json.dumps([s.get("vo") or s.get("subtitle") for s in scenes]).encode()).hexdigest()
    prev_key = ""
    if os.path.exists(key_file):
        try:
            with open(key_file, "r") as kf:
                prev_key = kf.read().strip()
        except Exception:
            pass
    if current_key != prev_key:
        force = True

    print(f"\n🎙️  [TTS Engine] Checking/generating AI voiceovers for scenes...")
    print(f"   Voice: {voice} | Speed: {rate} | Scenes: {len(scenes)} | Force Refresh: {force}")

    async def _generate_all():
        for idx, sc in enumerate(scenes, 1):
            raw_text = (sc.get("vo") or sc.get("narration") or sc.get("subtitle") or "").strip()
            if not raw_text:
                continue
            out_filename = f"scene_{idx:02d}_vo.mp3"
            out_path = os.path.join(AUDIO_DIR, out_filename)
            raw_temp = os.path.join(AUDIO_DIR, f"temp_{idx:02d}_raw.mp3")

            # Reuse existing trimmed audio clip if already generated
            if not force and os.path.exists(out_path) and os.path.getsize(out_path) > 1000 and sc.get("audio_duration"):
                print(f"   ⚡ Scene {idx:02d}: cached zero-silence audio ({sc['audio_duration']:.2f}s) -> duration: {sc['duration']:.2f}s")
                continue

            # Extract prosody pitch and rate attributes if specified for punchline emphasis
            sc_pitch = sc.get("pitch", "+0Hz")
            sc_rate = rate
            m_pitch = re.search(r'pitch=[\'"]([^\'"]+)[\'"]', raw_text)
            if m_pitch:
                sc_pitch = m_pitch.group(1)
            m_rate = re.search(r'rate=[\'"]([^\'"]+)[\'"]', raw_text)
            if m_rate:
                try:
                    base_num = int(rate.replace("%", "").replace("+", ""))
                    add_num = int(m_rate.group(1).replace("%", "").replace("+", ""))
                    sc_rate = f"+{base_num + add_num}%"
                except Exception:
                    sc_rate = "+25%"

            # Clean all XML/SSML tags so speech synthesis pronounces natural words cleanly
            clean_text = re.sub(r'<[^>]+>', '', raw_text).strip()
            if not clean_text:
                continue

            try:
                comm = edge_tts.Communicate(clean_text, voice, rate=sc_rate, pitch=sc_pitch)
                await comm.save(raw_temp)
                
                # FFmpeg silenceremove: strips leading and trailing silence for rapid cuts
                cmd_trim = [
                    "ffmpeg", "-y", "-i", raw_temp,
                    "-af", "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB:detection=peak,areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB:detection=peak,areverse",
                    out_path
                ]
                subprocess.run(cmd_trim, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(raw_temp):
                    try:
                        os.remove(raw_temp)
                    except Exception:
                        pass
                
                dur = get_audio_duration(out_path)
                if dur and dur > 0:
                    # Sync scene duration directly to trimmed audio length + tight padding
                    # Final scene cuts immediately with zero tail padding for seamless loop
                    scene_pad = 0.01 if idx == len(scenes) else padding
                    synced_dur = round(max(1.2, dur + scene_pad), 2)
                    sc["duration"] = synced_dur
                    sc["audio"] = os.path.join("audio", out_filename)
                    sc["audio_duration"] = dur
                    print(f"   ⚡ Scene {idx:02d}: {dur:.2f}s (trimmed zero-silence) -> synced: {synced_dur:.2f}s | Sub: \"{sc.get('subtitle', '')[:28]}\"")
                else:
                    sc["audio"] = os.path.join("audio", out_filename)
            except Exception as e:
                print(f"   ⚠️ Scene {idx:02d} TTS generation error: {e}")

    try:
        asyncio.run(_generate_all())
        total_audio_dur = sum(sc.get("duration", 3.0) for sc in scenes)
        try:
            with open(key_file, "w") as kf:
                kf.write(current_key)
        except Exception:
            pass
        print(f"✨ [TTS Engine] All voiceovers generated, trimmed & synced! New total duration: {total_audio_dur:.2f}s\n")
        return True
    except Exception as e:
        print(f"❌ [TTS Engine] Generation failed: {e}")
        return False


# ==============================================================================
# GEMINI AI SCRIPT GENERATOR
# ==============================================================================
def scan_available_assets():
    """Scans the assets directories and returns relative paths of available sprites, backgrounds, and SFX."""
    init_directories()
    generate_synthetic_sfx()
    generate_procedural_background()
    
    narrator_sprites = []
    if os.path.exists(NARRATOR_DIR):
        narrator_sprites = [f"narrator/{f}" for f in sorted(os.listdir(NARRATOR_DIR)) if f.lower().endswith(".png")]
        
    char_sprites = []
    if os.path.exists(CHARACTERS_DIR):
        char_sprites = [f"characters/{f}" for f in sorted(os.listdir(CHARACTERS_DIR)) if f.lower().endswith(".png")]
        
    bgs = []
    if os.path.exists(BACKGROUNDS_DIR):
        bgs = [f for f in sorted(os.listdir(BACKGROUNDS_DIR)) if f.lower().endswith((".jpg", ".jpeg", ".png", ".mp4", ".webm"))]
        
    sfx_list = []
    if os.path.exists(SFX_DIR):
        sfx_list = [f for f in sorted(os.listdir(SFX_DIR)) if f.lower().endswith((".wav", ".mp3"))]

    props_list = []
    if os.path.exists(PROPS_DIR):
        props_list = [f for f in sorted(os.listdir(PROPS_DIR)) if f.lower().endswith(".png")]
        
    return {
        "narrator": narrator_sprites,
        "characters": char_sprites,
        "backgrounds": bgs,
        "sfx": sfx_list,
        "props": props_list
    }


def generate_script_with_gemini(topic, output_path="script.json", api_key=None, model="gemini-3.5-flash-lite"):
    """Uses the Google Gemini API to write a high-retention JSON scene script for @SketchyTimeline."""
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        print("\n❌ Error: GEMINI_API_KEY not found!")
        print("   Please set your API key in Termux:\n     export GEMINI_API_KEY=\"your-api-key\"\n   Or pass it via the CLI:\n     python sketchy_studio.py -g \"Topic\" --api-key \"your-api-key\"\n")
        return False
        
    assets = scan_available_assets()
    all_chars = assets["narrator"] + assets["characters"]
    if not all_chars:
        all_chars = ["narrator/idle.png", "narrator/explaining.png"]
        
    bg_candidates = assets["backgrounds"] if assets["backgrounds"] else ["default_dark_parchment.jpg"]
    sfx_candidates = assets["sfx"] if assets["sfx"] else ["whoosh.wav", "pop.wav"]
    
    print(f"\n🧠 [Gemini AI] Connecting to Gemini API ({model})...")
    print(f"💡 Topic: \"{topic}\"")
    print(f"📦 Catalog: {len(all_chars)} characters/poses | {len(sfx_candidates)} SFX | {len(bg_candidates)} backgrounds")
    
    system_prompt = f"""You are the head comedy writer and video director for @SketchyTimeline, a wildly popular YouTube Shorts channel that explains absurd, hilarious, and bizarre moments from world history.

YOUR GOAL:
Generate a vertical 9:16 JSON animation script for a 30 to 45 second YouTube Short based on the provided historical topic.
The script MUST contain between 10 and 14 rapid-fire scenes (2.5 to 3.5 seconds each) totaling 30 to 45 seconds.

EXACT 5-STAGE STORY BEAT FORMULA (STRICTLY FOLLOW THIS SEQUENCE):
1. The Hook (0–3s, Scene 1):
   Stickman narrator drops the absurd premise to stop the scroll immediately.
   Use: "char": "narrator/narrator_shocked.png", "motion": "zoom_punch", "sfx": "vine_boom.wav", "bg": "eiffel_tower_sunset.jpg"
2. The Setup (3–10s, Scenes 2–4):
   Stickman explains the historical loophole using his pointer stick and blueprint visuals.
   Use: "char": "narrator/narrator_chalkboard.png" or "narrator/narrator_explaining.png", "bg": "chalkboard_blueprint.jpg", "sfx": "whoosh.wav"
3. Enter the Scammer (10–18s, Scenes 5–7):
   Victor Lustig slides into frame looking smug and charming, while stickman reacts from the corner.
   Use: "char": "characters/lustig_smug.png" or "characters/lustig_gesture.png", with occasional "narrator/narrator_sneaky.png", "bg": "vintage_newspaper_parchment.jpg", "sfx": "pop.wav"
4. The Twist / Execution (18–30s, Scenes 8–10):
   Lustig pulls off the con (taking bribes, sprinting to the train with cash), while stickman facepalms in disbelief.
   Use: "char": "characters/lustig_bribe.png" -> "characters/lustig_running.png", "narrator/narrator_facepalm.png", "motion": "talk_bounce" | "shake", "sfx": "cash.wav" | "whoosh.wav"
5. The Aftermath Punchline (30–45s, Scenes 11–13):
   How he got away with it—or had the audacity to try it a second time.
   Use: "char": "narrator/narrator_shrug.png" or "characters/lustig_triumph.png", "motion": "shake" | "zoom_punch", "sfx": "pop.wav" | "vine_boom.wav"

AVAILABLE ASSETS (STRICTLY USE ONLY FROM THIS LIST):
- Character Poses ("char"): {json.dumps(all_chars)}
- Backgrounds ("bg"): {json.dumps(bg_candidates)}
- Sound Effects ("sfx"): {json.dumps(sfx_candidates)} + [null]
- Motion Presets ("motion"): ["pop_in", "talk_bounce", "shake", "slide_left", "slide_right", "zoom_punch"]
- Positions ("pos"): ["center", "left", "right", "bottom_center"]

JSON SCHEMA SPECIFICATION:
Return a JSON array of 10 to 14 scene objects. Each object MUST contain:
- "duration": float (will be auto-synced to audio length, typically 3.0 to 4.5s)
- "bg": string (one from available backgrounds)
- "char": string (one from available character poses)
- "pos": "center" | "left" | "right" | "bottom_center"
- "flip": boolean (true to face opposite direction)
- "secondary_char": optional string (e.g. "narrator/narrator_sneaky.png" to react in corner)
- "secondary_pos": "bottom_left" | "bottom_right" (default: "bottom_left")
- "motion": "pop_in" | "talk_bounce" | "shake" | "slide_left" | "slide_right" | "zoom_punch"
- "subtitle": string (short, punchy 1-sentence on-screen caption, bold hook, under 8 words)
- "vo": string (1-2 sentences of funny, witty, conversational narrative explanation spoken by the voiceover)
- "sfx": string or null (optional sound effect to trigger at scene start)

OUTPUT REQUIREMENT:
Return ONLY the raw JSON array. Do not wrap in markdown or include conversational text."""

    payload = {
        "contents": [{"parts": [{"text": f"{system_prompt}\n\nTOPIC TO SCRIPT: {topic}"}]}],
        "generationConfig": {
            "temperature": 0.75,
            "responseMimeType": "application/json"
        }
    }
    
    models_to_try = [model, "gemini-flash-latest", "gemini-3.1-flash-lite"]
    success = False
    data = None
    
    for m in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}"
        try:
            resp = requests.post(url, json=payload, timeout=25, headers={"Content-Type": "application/json"})
            if resp.status_code == 200:
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                # Strip potential markdown fences if returned
                if raw_text.startswith("```"):
                    raw_text = raw_text.split("\n", 1)[1]
                    if raw_text.endswith("```"):
                        raw_text = raw_text.rsplit("\n", 1)[0]
                data = json.loads(raw_text)
                success = True
                break
            else:
                print(f"⚠️ Model {m} returned status {resp.status_code}, trying next...")
        except Exception as e:
            print(f"⚠️ Request to {m} failed: {e}")
            
    if not success or not data:
        print("❌ Error: Failed to generate script via Gemini API.")
        return False
        
    # Validate and write script
    if not isinstance(data, list) or len(data) == 0:
        print("❌ Error: Gemini returned invalid JSON structure (not a list).")
        return False
        
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        
    total_dur = sum(s.get("duration", 2.5) for s in data)
    print(f"\n✨ [Gemini AI] Script generated successfully ({len(data)} scenes, ~{total_dur:.1f}s)!")
    print(f"📝 Saved to: file://{os.path.abspath(output_path)}\n")
    print("=" * 70)
    for i, s in enumerate(data, 1):
        char_name = os.path.basename(s.get("char", "none"))
        print(f"  Scene {i:02d} ({s.get('duration', 2.5):.1f}s) | [{s.get('motion','idle'):<11}] | {char_name:<16} | SFX: {s.get('sfx') or 'None'}")
        print(f"    💬 \"{s.get('subtitle', '')}\"")
    print("=" * 70 + "\n")
    return True


# ==============================================================================
# BACKGROUND LOADER (Images + Looped Video Clips with Blur & Dark Overlay)
# ==============================================================================
class BackgroundLoader:
    """
    Loads and caches real image (.jpg, .png) and video clip (.mp4, .webm) backgrounds.
    Applies light blur (GaussianBlur radius=4) and 35% dark overlay (brightness=0.65)
    so historical settings remain clearly recognizable without distracting from characters.
    """
    def __init__(self, target_w=CANVAS_W, target_h=CANVAS_H, cache_dir=None):
        self.target_w = target_w
        self.target_h = target_h
        self.cache_dir = cache_dir or os.path.join(OUTPUT_DIR, ".bg_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.image_cache = {}
        self.video_cache = {}

    def load_background(self, bg_path, query_hint=None, media_type=None):
        if not bg_path or not os.path.exists(bg_path):
            if bg_path:
                try:
                    from commons_fetcher import CommonsFetcher
                    fetcher = CommonsFetcher(BACKGROUNDS_DIR)
                    fetched = fetcher.ensure_asset(os.path.basename(bg_path), query=query_hint, media_type=media_type)
                    if fetched and os.path.exists(fetched):
                        bg_path = fetched
                except Exception as e:
                    print(f"⚠️ Commons auto-fetch failed: {e}")
        if not bg_path or not os.path.exists(bg_path):
            return None
        ext = os.path.splitext(bg_path)[1].lower()
        if ext in (".mp4", ".webm", ".mkv", ".mov"):
            return self._load_video(bg_path)
        else:
            return self._load_image(bg_path)

    def _load_image(self, img_path):
        if img_path in self.image_cache:
            return {"type": "image", "image": self.image_cache[img_path]}
        try:
            raw = Image.open(img_path).convert("RGB")
            bg_ratio = raw.width / raw.height
            canvas_ratio = self.target_w / self.target_h
            if bg_ratio > canvas_ratio:
                new_h = int(self.target_h * 1.12)
                new_w = int(new_h * bg_ratio)
            else:
                new_w = int(self.target_w * 1.12)
                new_h = int(new_w / bg_ratio)
            resized = raw.resize((new_w, new_h), Image.Resampling.BILINEAR)
            # Light blur (radius=4)
            blurred = resized.filter(ImageFilter.GaussianBlur(radius=4))
            # 35% dark overlay (brightness=0.65)
            darkened = ImageEnhance.Brightness(blurred).enhance(0.65)
            self.image_cache[img_path] = darkened
            return {"type": "image", "image": darkened}
        except Exception as e:
            print(f"⚠️ Error loading background image '{img_path}': {e}")
            return None

    def _load_video(self, video_path):
        if video_path in self.video_cache:
            return {"type": "video", "frames": self.video_cache[video_path]}
        import hashlib
        v_hash = hashlib.md5(video_path.encode()).hexdigest()[:8]
        v_name = os.path.splitext(os.path.basename(video_path))[0]
        v_cache_dir = os.path.join(self.cache_dir, f"{v_name}_{v_hash}")
        os.makedirs(v_cache_dir, exist_ok=True)

        frame_files = sorted([
            os.path.join(v_cache_dir, f) for f in os.listdir(v_cache_dir)
            if f.endswith(".jpg")
        ])

        if not frame_files:
            print(f"   🎬 [Background] Decoding video clip: {os.path.basename(video_path)}...")
            cmd = [
                "ffmpeg", "-y", "-i", video_path,
                "-vf", f"fps=24,scale={self.target_w}:{self.target_h}:force_original_aspect_ratio=increase,crop={self.target_w}:{self.target_h},boxblur=2,eq=brightness=-0.15:contrast=0.85",
                "-q:v", "3",
                os.path.join(v_cache_dir, "frame_%05d.jpg")
            ]
            try:
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                frame_files = sorted([
                    os.path.join(v_cache_dir, f) for f in os.listdir(v_cache_dir)
                    if f.endswith(".jpg")
                ])
                print(f"   ✅ [Background] Cached {len(frame_files)} frames for {os.path.basename(video_path)}")
            except Exception as e:
                print(f"⚠️ Error extracting video frames for '{video_path}': {e}")
                return None

        if frame_files:
            self.video_cache[video_path] = frame_files
            return {"type": "video", "frames": frame_files}
        return None


# ==============================================================================
# MAIN RENDERER (Pillow -> FFmpeg rawvideo Pipe)
# ==============================================================================
def render_video(script_path, output_mp4, bgm_path=None, bgm_vol_db="-12dB", tts=True, voice="en-US-GuyNeural", rate="+22%"):
    """
    Renders 1080x1920 @ 24 FPS video by streaming raw RGB frames directly to FFmpeg.
    Mixes audio (fresh TTS voiceovers, SFX, BGM) in a high-speed copy pass.
    """
    init_directories()
    generate_synthetic_sfx()
    generate_synthetic_bgm()
    default_bg_path = generate_procedural_background()
    
    if not os.path.exists(script_path):
        create_demo_script_if_needed(script_path)
        
    with open(script_path, "r", encoding="utf-8") as f:
        scenes = json.load(f)
        
    if not scenes or not isinstance(scenes, list):
        print("❌ Error: script.json must contain a non-empty array of scene objects.")
        return False
        
    # Generate fresh TTS voiceovers directly from subtitles and sync scene durations
    if tts:
        tts_ok = generate_fresh_tts_voiceover(scenes, voice=voice, rate=rate)
        if tts_ok:
            try:
                with open(script_path, "w", encoding="utf-8") as f:
                    json.dump(scenes, f, indent=2)
                print(f"📝 Synced script.json saved with audio durations: file://{os.path.abspath(script_path)}")
            except Exception:
                pass

    # Pre-parse scenes, resolve assets and durations
    prepared_scenes = []
    total_duration = 0.0
    timeline_audio_events = []
    
    print("\n🎬 [Planner] Parsing script and verifying timeline assets...")
    for idx, sc in enumerate(scenes, 1):
        audio_file = resolve_asset_path(sc.get("audio"), os.path.join(ASSETS_DIR, "audio"))
        duration = sc.get("duration")
        if duration is None and audio_file:
            duration = get_audio_duration(audio_file)
        if duration is None or duration <= 0:
            duration = 3.0  # Safe default duration
            
        start_time = total_duration
        end_time = total_duration + duration
        
        # Character sprite
        char_raw = sc.get("char")
        char_file = resolve_asset_path(char_raw, CHARACTERS_DIR)
        if not char_file:
            char_file = resolve_asset_path(char_raw, NARRATOR_DIR)
            
        # Secondary character sprite
        sec_raw = sc.get("secondary_char")
        sec_file = None
        if sec_raw:
            sec_file = resolve_asset_path(sec_raw, NARRATOR_DIR)
            if not sec_file:
                sec_file = resolve_asset_path(sec_raw, CHARACTERS_DIR)
            
        # Prop sprite (mid-scene pop-in)
        prop_raw = sc.get("prop")
        prop_file = resolve_asset_path(prop_raw, PROPS_DIR) if prop_raw else None
        prop_pos = sc.get("prop_pos", "upper_center")
        prop_time = float(sc.get("prop_time", 0.30))

        # Background
        bg_raw = sc.get("bg")
        bg_file = resolve_asset_path(bg_raw, BACKGROUNDS_DIR)
        if not bg_file and bg_raw:
            try:
                from commons_fetcher import CommonsFetcher
                fetcher = CommonsFetcher(BACKGROUNDS_DIR)
                fetched = fetcher.ensure_asset(bg_raw, query=sc.get("bg_query"), media_type=sc.get("bg_type"))
                if fetched and os.path.exists(fetched):
                    bg_file = fetched
            except Exception as e:
                print(f"⚠️ Commons auto-fetch failed for scene {idx}: {e}")
        if not bg_file:
            bg_file = default_bg_path
            
        # SFX
        sfx_raw = sc.get("sfx")
        sfx_file = resolve_asset_path(sfx_raw, SFX_DIR)

        # Audio duration for talking bounce tracking
        sc_audio_dur = sc.get("audio_duration")
        if sc_audio_dur is None and audio_file:
            sc_audio_dur = get_audio_duration(audio_file)
        if sc_audio_dur is None:
            sc_audio_dur = duration - 0.1
        
        prep = {
            "index": idx,
            "duration": duration,
            "start_time": start_time,
            "end_time": end_time,
            "char_path": char_file,
            "secondary_char_path": sec_file,
            "prop_path": prop_file,
            "prop_pos": prop_pos,
            "prop_time": prop_time,
            "bg_path": bg_file,
            "pos": sc.get("pos", "center"),
            "secondary_pos": sc.get("secondary_pos", "bottom_left"),
            "flip": bool(sc.get("flip", False)),
            "secondary_flip": bool(sc.get("secondary_flip", False)),
            "motion": sc.get("motion", "pop_in"),
            "subtitle": sc.get("subtitle", ""),
            "audio_duration": sc_audio_dur,
            "scale": float(sc.get("scale", sc.get("char_scale", 0.85 if (char_file and "napoleon_proud" in char_file and sc.get("pos") == "right") else 1.0))),
            "x_offset": int(sc.get("x_offset", sc.get("pos_offset", -50 if (char_file and "napoleon_proud" in char_file and sc.get("pos") == "right") else 0)))
        }
        prepared_scenes.append(prep)
        
        if audio_file:
            timeline_audio_events.append({"type": "vo", "file": audio_file, "time": start_time, "vol": 1.0})
        if sfx_file:
            timeline_audio_events.append({"type": "sfx", "file": sfx_file, "time": start_time, "vol": 0.70})
            
        sec_desc = f"+ Sec: {os.path.basename(sec_file)}" if sec_file else ""
        prop_desc = f"+ Prop: {os.path.basename(prop_file)}" if prop_file else ""
        print(f"   Scene {idx:02d}: {duration:.2f}s | Motion: {prep['motion']:<12} | Char: {os.path.basename(char_file) if char_file else 'None':<18} {sec_desc} {prop_desc} | SFX: {os.path.basename(sfx_file) if sfx_file else 'None'}")
        total_duration += duration
        
    total_frames = int(round(total_duration * FPS))
    print(f"\n📊 Total Timeline: {total_duration:.2f}s ({total_frames} frames @ {FPS} FPS)")
    
    # Preload and cache character, background, & prop images
    bg_loader = BackgroundLoader(CANVAS_W, CANVAS_H)
    loaded_chars = {}
    loaded_props = {}
    for sc in prepared_scenes:
        for cp in [sc["char_path"], sc["secondary_char_path"]]:
            if cp and cp not in loaded_chars:
                try:
                    loaded_chars[cp] = Image.open(cp).convert("RGBA")
                except Exception as e:
                    print(f"⚠️ Warning loading character '{cp}': {e}")
                    loaded_chars[cp] = None

        pp = sc.get("prop_path")
        if pp and pp not in loaded_props:
            try:
                loaded_props[pp] = Image.open(pp).convert("RGBA")
            except Exception as e:
                print(f"⚠️ Warning loading prop '{pp}': {e}")
                loaded_props[pp] = None
                
        sc["bg_data"] = bg_loader.load_background(sc["bg_path"])
                
    font = get_subtitle_font(56)
    # Pre-render subtitle layers for each scene for 4x faster rendering & zero per-frame text CPU overhead
    for sc in prepared_scenes:
        sc["sub_layer"], sc["sub_pos"] = create_subtitle_layer(sc.get("subtitle", ""), font)

    temp_video_mp4 = os.path.join(OUTPUT_DIR, "temp_render_stream.mp4")
    
    # Start FFmpeg rawvideo encoder pipe
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{CANVAS_W}x{CANVAS_H}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-threads", "4",
        "-pix_fmt", "yuv420p",
        "-crf", "23",
        temp_video_mp4
    ]
    
    print(f"🚀 [Engine] Spawning FFmpeg rawvideo pipe ({CANVAS_W}x{CANVAS_H} @ {FPS}fps)...")
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    
    render_start_time = time.time()
    current_scene_idx = 0
    cached_bg_frame = None
    cached_bg_frame_idx = -1
    
    # Main Render Loop
    try:
        for frame_idx in range(total_frames):
            t_global = frame_idx * FRAME_DURATION
            
            # Identify current scene
            while current_scene_idx < len(prepared_scenes) - 1:
                if t_global >= prepared_scenes[current_scene_idx]["end_time"]:
                    current_scene_idx += 1
                    cached_bg_frame = None  # Reset background cache on scene transition
                else:
                    break
                    
            sc = prepared_scenes[current_scene_idx]
            t_scene = max(0.0, t_global - sc["start_time"])
            sc_dur = sc["duration"]

            # Camera zoom & screen shake calculations
            cam_shake_x = 0
            cam_shake_y = 0
            if current_scene_idx == 0:
                # Scene 1 Hook: Immediate zoom punch on frame 0 (0.0s) with zero dead air
                shake_dur = 0.35
                if t_scene < shake_dur:
                    p_shake = t_scene / shake_dur
                    decay = (1.0 - p_shake) ** 2
                    cam_shake_x = int(22.0 * math.sin(t_scene * 75.0) * decay)
                    cam_shake_y = int(16.0 * math.cos(t_scene * 90.0) * decay)
                    cam_zoom = 1.20 - 0.12 * math.sin(p_shake * math.pi * 0.5)
                else:
                    cam_zoom = 1.08 + 0.08 * min(1.0, (t_scene - shake_dur) / max(0.1, sc_dur - shake_dur))
            else:
                cam_zoom = 1.0 + 0.05 * min(1.0, t_scene / max(0.1, sc_dur))

            # Subtle talking bounce active while audio clip is playing
            is_speaking = t_scene < sc.get("audio_duration", sc_dur - 0.1)
            
            # 1. Background (Real image with Ken Burns slow zoom, or video clip looped frame-by-frame)
            bg_data = sc.get("bg_data")
            if bg_data:
                if bg_data["type"] == "video":
                    v_frames = bg_data["frames"]
                    v_idx = int(round(t_scene * FPS)) % len(v_frames)
                    try:
                        frame_bg = Image.open(v_frames[v_idx]).convert("RGB")
                    except Exception:
                        frame_bg = Image.new("RGB", (CANVAS_W, CANVAS_H), (32, 28, 25))
                    if cam_shake_x != 0 or cam_shake_y != 0:
                        shaken_bg = Image.new("RGB", (CANVAS_W, CANVAS_H), (24, 22, 20))
                        shaken_bg.paste(frame_bg, (cam_shake_x, cam_shake_y))
                        frame_bg = shaken_bg
                else:
                    bg_im = bg_data["image"]
                    if cached_bg_frame is None or (frame_idx % 3 == 0) or cam_shake_x != 0 or cam_shake_y != 0:
                        zoom_prog = min(1.0, t_scene / max(0.1, sc_dur))
                        target_w = int(CANVAS_W * (1.10 - 0.08 * zoom_prog))
                        target_h = int(CANVAS_H * (1.10 - 0.08 * zoom_prog))
                        crop_x = max(0, min(bg_im.width - target_w, (bg_im.width - target_w) // 2 + cam_shake_x))
                        crop_y = max(0, min(bg_im.height - target_h, (bg_im.height - target_h) // 2 + cam_shake_y))
                        cached_bg_frame = bg_im.resize(
                            (CANVAS_W, CANVAS_H),
                            box=(crop_x, crop_y, crop_x + target_w, crop_y + target_h),
                            resample=Image.Resampling.BILINEAR
                        )
                    frame_bg = cached_bg_frame.copy()
            else:
                frame_bg = Image.new("RGB", (CANVAS_W, CANVAS_H), (32, 28, 25))
                
            # 2a. Optional Prop Sprite (mid-scene elastic pop-in, rendered BEHIND character layer)
            # Anchored inside dedicated safe zone (y = 220 to 430, centered at x = 540, max width 380px)
            prop_im = loaded_props.get(sc.get("prop_path"))
            if prop_im and t_scene >= sc.get("prop_time", 0.30):
                t_prop = t_scene - sc.get("prop_time", 0.30)
                pop_dur = 0.22
                if t_prop < pop_dur:
                    # Elastic overshoot (0.0 -> 1.25 -> 1.0)
                    p = t_prop / pop_dur
                    if p < 0.65:
                        q = p / 0.65
                        p_scale = 1.25 * math.sin(q * math.pi * 0.5)
                    else:
                        q = (p - 0.65) / 0.35
                        p_scale = 1.25 - 0.25 * math.sin(q * math.pi * 0.5)
                    p_dy = 0.0
                else:
                    # Subtle comedy float/hover after popping in
                    hover_t = t_prop - pop_dur
                    p_scale = 1.0 + 0.02 * math.sin(hover_t * 3.5)
                    p_dy = 6.0 * math.sin(hover_t * 3.0)

                # Constrain prop inside max width 380px and max height 210px (safe zone y=220..430)
                prop_w_scale = PROP_MAX_WIDTH / float(prop_im.width)
                prop_h_scale = PROP_MAX_HEIGHT / float(prop_im.height)
                base_prop_scale = min(prop_w_scale, prop_h_scale)
                prop_w = max(1, int(prop_im.width * base_prop_scale * p_scale * cam_zoom))
                prop_h = max(1, int(prop_im.height * base_prop_scale * p_scale * cam_zoom))
                prop_resized = prop_im.resize((prop_w, prop_h), Image.Resampling.BILINEAR)

                prop_coord = PROP_POSITIONS.get(sc.get("prop_pos", "upper_center"), (540, 325))
                paste_px = int(prop_coord[0] + cam_shake_x - (prop_w // 2))
                paste_py = int(prop_coord[1] + cam_shake_y + p_dy - (prop_h // 2))
                # Clamp within safe zone y=220 to y=430
                paste_py = max(PROP_SAFE_ZONE_Y_MIN, min(PROP_SAFE_ZONE_Y_MAX - prop_h, paste_py))
                frame_bg.paste(prop_resized, (paste_px, paste_py), prop_resized)

            # 2b. Secondary Character Sprite (e.g. reacting stickman narrator in corner)
            sec_im = loaded_chars.get(sc["secondary_char_path"])
            if sec_im:
                # Subtle organic breathing for corner reaction (grounded, no fast bouncing)
                sec_sy = 1.0 + 0.008 * math.sin(t_scene * 2.8)
                sec_sx = 1.0 - 0.004 * math.sin(t_scene * 2.8)
                sec_target_h = int(CHAR_TARGET_HEIGHT * 0.70)
                sec_scale = sec_target_h / float(sec_im.height)
                sec_w = max(1, int(sec_im.width * sec_scale * sec_sx * cam_zoom))
                sec_h = max(1, int(sec_im.height * sec_scale * sec_sy * cam_zoom))
                
                sec_sprite = sec_im
                if sc["secondary_flip"]:
                    sec_sprite = sec_sprite.transpose(Image.FLIP_LEFT_RIGHT)
                sec_resized = sec_sprite.resize((sec_w, sec_h), Image.Resampling.BILINEAR)
                
                sec_anchor_x = POSITIONS.get(sc["secondary_pos"], 270) + cam_shake_x
                sec_anchor_y = (GROUND_Y_LOW if sc["secondary_pos"] in ("bottom_center", "bottom_left", "bottom_right") else GROUND_Y) + cam_shake_y
                sec_paste_x = int(sec_anchor_x - (sec_w // 2))
                sec_paste_y = int(sec_anchor_y - sec_h)
                frame_bg.paste(sec_resized, (sec_paste_x, sec_paste_y), sec_resized)

            # 2c. Primary Character Sprite Motion Transform
            char_im = loaded_chars.get(sc["char_path"])
            if char_im:
                sx, sy, dx, dy = calculate_motion_transform(sc["motion"], t_scene, sc_dur, sc["pos"], is_speaking=is_speaking)
                
                # Base scale to target screen height + camera push-in
                base_scale = CHAR_TARGET_HEIGHT / float(char_im.height)
                char_scale = sc.get("scale", 1.0)
                render_w = max(1, int(char_im.width * base_scale * char_scale * sx * cam_zoom))
                render_h = max(1, int(char_im.height * base_scale * char_scale * sy * cam_zoom))
                
                sprite_to_paste = char_im
                if sc["flip"]:
                    sprite_to_paste = sprite_to_paste.transpose(Image.FLIP_LEFT_RIGHT)
                    
                sprite_resized = sprite_to_paste.resize((render_w, render_h), Image.Resampling.BILINEAR)
                
                # Anchored to bottom-center of the sprite
                anchor_x = POSITIONS.get(sc["pos"], 540) + sc.get("x_offset", 0) + dx + cam_shake_x
                anchor_y = (GROUND_Y_LOW if sc["pos"] in ("bottom_center", "bottom_left", "bottom_right") else GROUND_Y) + dy + cam_shake_y
                paste_x = int(anchor_x - (render_w // 2))
                paste_y = int(anchor_y - render_h)
                
                frame_bg.paste(sprite_resized, (paste_x, paste_y), sprite_resized)
                
            # 3. Subtitles (Rendered from cached layer in safe zone below characters)
            if sc.get("sub_layer"):
                sub_x, sub_y = sc["sub_pos"]
                frame_bg.paste(sc["sub_layer"], (sub_x + cam_shake_x, sub_y + cam_shake_y), sc["sub_layer"])
                
            # 4. Stream RGB bytes to FFmpeg stdin
            proc.stdin.write(frame_bg.tobytes())
            del frame_bg
            if frame_idx % 120 == 0:
                import gc
                gc.collect()
            
            # Live Terminal Progress Bar & Telemetry
            if frame_idx % 6 == 0 or frame_idx == total_frames - 1:
                elapsed = time.time() - render_start_time
                fps_rate = (frame_idx + 1) / max(0.001, elapsed)
                pct = ((frame_idx + 1) / total_frames) * 100.0
                eta = (total_frames - (frame_idx + 1)) / max(0.1, fps_rate)
                bar_len = 24
                filled = int(bar_len * (frame_idx + 1) / total_frames)
                bar = "█" * filled + "░" * (bar_len - filled)
                sys.stdout.write(f"\r⚡ [{bar}] {pct:5.1f}% | Frame {frame_idx+1:4d}/{total_frames} | {fps_rate:4.1f} FPS | ETA: {eta:4.1f}s ")
                sys.stdout.flush()
                sys.stdout.flush()
                
    except BrokenPipeError:
        print("\n❌ FFmpeg pipe terminated unexpectedly.")
    finally:
        proc.stdin.close()
        proc.wait()
        
    print("\n✅ Visual video track rendered cleanly!")
    
    # ==========================================================================
    # AUDIO MUXING PASS (Voiceovers, SFX, BGM)
    # ==========================================================================
    # Locate background music file (assets/music/ or assets/)
    bgm_file = resolve_asset_path(bgm_path, MUSIC_DIR) if bgm_path else None
    if not bgm_file and os.path.exists(MUSIC_DIR):
        music_candidates = [
            os.path.join(MUSIC_DIR, f) for f in sorted(os.listdir(MUSIC_DIR))
            if f.lower().endswith((".wav", ".mp3", ".ogg"))
        ]
        if music_candidates:
            bgm_file = music_candidates[0]
    if not bgm_file:
        for b_name in ["bgm.mp3", "bgm.wav", "music.mp3", "sneaky_comedy_heist.wav"]:
            candidate = os.path.join(ASSETS_DIR, b_name)
            if os.path.exists(candidate):
                bgm_file = candidate
                break

    if bgm_file:
        print(f"🎵 [BGM] Mixed track: {os.path.basename(bgm_file)} ({bgm_vol_db})")
                
    # Always include a base silent audio stream matching exact video duration
    # This guarantees amix duration=first ends precisely at total_duration
    audio_inputs = ["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={total_duration:.3f}"]
    filter_complex_parts = ["[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[base_a]"]
    amix_labels = ["[base_a]"]
    input_idx = 2
    
    # Process VO & SFX events
    for ev in timeline_audio_events:
        audio_inputs.extend(["-i", ev["file"]])
        delay_ms = int(round(ev["time"] * 1000.0))
        vol = ev["vol"]
        lbl = f"a{input_idx}"
        filter_complex_parts.append(
            f"[{input_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},volume={vol:.2f}[{lbl}]"
        )
        amix_labels.append(f"[{lbl}]")
        input_idx += 1
        
    # Process BGM track with looping and ducking (-20dB)
    if bgm_file:
        audio_inputs.extend(["-stream_loop", "-1", "-i", bgm_file])
        lbl = f"a{input_idx}"
        filter_complex_parts.append(
            f"[{input_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"volume={bgm_vol_db}[{lbl}]"
        )
        amix_labels.append(f"[{lbl}]")
        input_idx += 1
        
    print("🎵 [Mixer] Assembling final audio mix and muxing container...")
                
    # Always include a base silent audio stream matching exact video duration
    # This guarantees amix duration=first ends precisely at total_duration
    audio_inputs = ["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo:d={total_duration:.3f}"]
    filter_complex_parts = ["[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[base_a]"]
    amix_labels = ["[base_a]"]
    input_idx = 2
    
    # Process VO & SFX events
    for ev in timeline_audio_events:
        audio_inputs.extend(["-i", ev["file"]])
        delay_ms = int(round(ev["time"] * 1000.0))
        vol = ev["vol"]
        lbl = f"a{input_idx}"
        filter_complex_parts.append(
            f"[{input_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},volume={vol:.2f}[{lbl}]"
        )
        amix_labels.append(f"[{lbl}]")
        input_idx += 1
        
    # Process BGM track with looping and ducking
    if bgm_file:
        audio_inputs.extend(["-stream_loop", "-1", "-i", bgm_file])
        lbl = f"a{input_idx}"
        filter_complex_parts.append(
            f"[{input_idx}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo,"
            f"volume={bgm_vol_db}[{lbl}]"
        )
        amix_labels.append(f"[{lbl}]")
        input_idx += 1
        
    print("🎵 [Mixer] Assembling final audio mix and muxing container...")
    
    filter_complex_parts.append(
        f"{''.join(amix_labels)}amix=inputs={len(amix_labels)}:duration=first:dropout_transition=0:normalize=0[aout]"
    )
    mux_cmd = [
        "ffmpeg", "-y",
        "-i", temp_video_mp4,
        *audio_inputs,
        "-filter_complex", ";".join(filter_complex_parts),
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-t", f"{total_duration:.3f}",
        output_mp4
    ]
        
    subprocess.run(mux_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # Cleanup temp video stream
    if os.path.exists(temp_video_mp4):
        try:
            os.remove(temp_video_mp4)
        except Exception:
            pass
            
    # Auto-copy to /sdcard/Download/Sketchy_Studio/
    download_dest = os.path.join(DOWNLOAD_EXPORT_DIR, os.path.basename(output_mp4))
    try:
        shutil.copy2(output_mp4, download_dest)
        print(f"📱 Copied export to Downloads: file://{download_dest}")
    except Exception as e:
        print(f"⚠️ Could not copy to /sdcard/Download: {e}")
        
    total_render_sec = time.time() - render_start_time
    print(f"\n🎉 [Complete] YouTube Short rendered in {total_render_sec:.1f}s!")
    print(f"📁 Local Output   : file://{os.path.abspath(output_mp4)}")
    print(f"📥 Download Export: file://{download_dest}\n")
    return True


# ==============================================================================
# CLI ENTRYPOINT
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Sketchy Studio - Standalone 2.5D Video Automation for @SketchyTimeline"
    )
    parser.add_argument(
        "--slice", nargs="+", metavar=("SHEET", "PREFIX"),
        help="Slices a Canva sprite sheet, removes background, and exports transparent PNGs. Usage: --slice sheet.png prefix_name"
    )
    parser.add_argument(
        "--generate", "-g", metavar="TOPIC",
        help="Connects to Gemini API to generate an absurd history script.json for @SketchyTimeline from a topic"
    )
    parser.add_argument(
        "--render", "-r", action="store_true",
        help="Automatically renders the video after script generation (or with existing script)"
    )
    parser.add_argument(
        "--tts", action="store_true", default=True,
        help="Generate fresh TTS voiceover directly from subtitles and sync scene durations (default: True)"
    )
    parser.add_argument(
        "--no-tts", action="store_false", dest="tts",
        help="Disable automatic TTS voiceover generation"
    )
    parser.add_argument(
        "--tts-only", action="store_true",
        help="Generate fresh TTS voiceovers and sync script durations without rendering video"
    )
    parser.add_argument(
        "--voice", default="en-US-GuyNeural",
        help="TTS Voice name (default: en-US-GuyNeural)"
    )
    parser.add_argument(
        "--rate", default="+22%",
        help="TTS speaking rate (default: +22%%)"
    )
    parser.add_argument(
        "--script", "-s", default="script.json",
        help="Path to JSON scene script (default: script.json)"
    )
    parser.add_argument(
        "--output", "-o", default=os.path.join(OUTPUT_DIR, "brooklyn_bridge_short.mp4"),
        help="Output MP4 path (default: output/brooklyn_bridge_short.mp4)"
    )
    parser.add_argument(
        "--bgm", help="Path to background music audio file"
    )
    parser.add_argument(
        "--bgm-vol", default="-12dB", help="BGM volume level in dB (default: -12dB)"
    )
    parser.add_argument(
        "--api-key", help="Google Gemini API key (defaults to GEMINI_API_KEY env var)"
    )
    parser.add_argument(
        "--model", default="gemini-3.5-flash-lite", help="Gemini model to use (default: gemini-3.5-flash-lite)"
    )
    
    args = parser.parse_args()
    
    # 1. Sprite sheet slicer mode
    if args.slice:
        sheet_path = args.slice[0]
        prefix = args.slice[1] if len(args.slice) > 1 else "sprite"
        success = slice_spritesheet(sheet_path, prefix)
        sys.exit(0 if success else 1)
        
    # 2. Gemini Script Generation mode
    if args.generate:
        success = generate_script_with_gemini(
            topic=args.generate,
            output_path=args.script,
            api_key=args.api_key,
            model=args.model
        )
        if not success:
            sys.exit(1)
            
        if not args.render:
            print("💡 Tip: To immediately render this generated script into a video, run:")
            print(f"   python sketchy_studio.py -s {args.script} -o {args.output}")
            print("   or add the '--render' flag: python sketchy_studio.py -g \"Topic\" --render")
            sys.exit(0)

    # 3. TTS-only mode
    if args.tts_only:
        with open(args.script, "r", encoding="utf-8") as f:
            scenes = json.load(f)
        success = generate_fresh_tts_voiceover(scenes, voice=args.voice, rate=args.rate)
        if success:
            with open(args.script, "w", encoding="utf-8") as f:
                json.dump(scenes, f, indent=2)
            print(f"✅ TTS voiceovers generated and durations synced in {args.script}")
        sys.exit(0 if success else 1)
            
    # 4. Video rendering mode
    success = render_video(
        script_path=args.script,
        output_mp4=args.output,
        bgm_path=args.bgm,
        bgm_vol_db=args.bgm_vol,
        tts=args.tts,
        voice=args.voice,
        rate=args.rate
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
