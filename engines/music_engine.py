"""
RABBiT PRODUCTIONS — HD Cyber-Punk Video & Playlist Engine (v13.1)
Locks razor-sharp, high-contrast beat-reactive Python visuals strictly inside the
recessed pitch-black screen bays of `assets/rabbit player.jpg` (1280x320 exact 4:1),
keeping the 2K outer punk-rabbit HUD chassis bit-for-bit static so H.264 spends
nearly 100% of the bitrate on crisp, smear-free visuals strictly under 10MB.

v13.1 Update (Targeted One-Time Upgrade for Track 2 — Down the Rabbit Hole):
  - Adds clean minimalist `mist_battery_wave` style (crisp segmented battery-bar
    wave + rolling atmospheric neon mist) assigned ONLY to Down the Rabbit Hole.
  - Tightens VBV bitrate ceiling + adds automatic <9.3 MB hard size guard so no
    track can ever overshoot GitHub's 10 MB upload cap.
  - Keeps ENGINE_VERSION unchanged so already-rendered Tracks 1 & 3 are untouched.
"""

import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys

ENGINE_VERSION = "v13-hd-deck"

# Exact 4:1 video resolution (divisible by 16 for optimal H.264 macroblocks)
VIDEO_W = 1280
VIDEO_H = 320

# Pixel-exact safe inner screen bays measured on assets/rabbit player.jpg at 1280x320
HDR_X0, HDR_Y0, HDR_X1, HDR_Y1 = 354, 44, 1232, 82     # 878 x 38 header trough
VIZ_X0, VIZ_Y0, VIZ_X1, VIZ_Y1 = 342, 126, 1242, 284   # 900 x 158 main OLED bay
VIZ_W = VIZ_X1 - VIZ_X0
VIZ_H = VIZ_Y1 - VIZ_Y0

# Standard pool used when randomizing future uploaded tracks
VISUAL_STYLES = [
    "reactor_core",
    "dual_turbine",
    "radar_intercept",
    "plasma_grid",
    "seismic_vault",
    "monolith_rack",
]

# Includes one-off custom styles so sync_playlist_config preserves them
VALID_VISUAL_STYLES = VISUAL_STYLES + ["mist_battery_wave"]

# GitHub free-tier attachment limit is 10.0 MB; enforce safe ceiling
MAX_ALLOWED_MB = 9.35

DEFAULT_THEMES = {
    "grunge-pink": {
        "label": "GRUNGE PINK",
        "primary": "#ff006e",
        "secondary": "#00f0ff",
        "tertiary": "#39ff14",
        "bg_a": "#09090f",
        "bg_b": "#1b0819",
        "bg_c": "#07161f",
        "video_main": "#ff006e",
        "video_hot": "#ffd6ea",
        "video_dim": "#6e0032",
        "video_accent": "#ff2a85",
    },
    "cyber-cyan": {
        "label": "CYBER CYAN",
        "primary": "#00e5ff",
        "secondary": "#ff006e",
        "tertiary": "#b366ff",
        "bg_a": "#070b12",
        "bg_b": "#08202b",
        "bg_c": "#180a29",
        "video_main": "#00e5ff",
        "video_hot": "#d8fbff",
        "video_dim": "#00586b",
        "video_accent": "#38f0ff",
    },
    "toxic-green": {
        "label": "TOXIC GREEN",
        "primary": "#39ff14",
        "secondary": "#00e5ff",
        "tertiary": "#ff006e",
        "bg_a": "#070e08",
        "bg_b": "#0d2410",
        "bg_c": "#081c24",
        "video_main": "#39ff14",
        "video_hot": "#dcffd4",
        "video_dim": "#146608",
        "video_accent": "#76ff4d",
    },
    "overdrive-red": {
        "label": "OVERDRIVE RED",
        "primary": "#ff1138",
        "secondary": "#ffae00",
        "tertiary": "#00e5ff",
        "bg_a": "#0f0709",
        "bg_b": "#29090f",
        "bg_c": "#211406",
        "video_main": "#ff1138",
        "video_hot": "#ffd4dc",
        "video_dim": "#6b0718",
        "video_accent": "#ff3b5c",
    },
}


def clip(text, max_len):
    s = str(text)
    return s if len(s) <= max_len else s[: max_len - 3].rstrip() + "..."


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def slugify(text):
    base = os.path.splitext(os.path.basename(str(text)))[0].lower()
    slug = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return slug or "track"


def prettify_title(filename):
    stem = os.path.splitext(os.path.basename(filename))[0]
    cleaned = re.sub(r"[_\-]+", " ", stem)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.upper() if cleaned else "UNTITLED TRACK"


def norm_path(p):
    return str(p).replace("\\", "/").lstrip("./")


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


def _is_down_the_rabbit_hole(tr):
    hay = _norm_key(tr.get("title", "")) + " " + _norm_key(tr.get("mp3_file", ""))
    return ("rabbithole" in hay) or (tr.get("id") == "track_02" and "down" in hay)


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def load_font(paths, size):
    from PIL import ImageFont

    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def find_player_deck_image(cfg=None):
    """Locate the uploaded 2K player chassis image (assets/rabbit player.jpg)."""
    explicit = ""
    if isinstance(cfg, dict):
        explicit = (cfg.get("music", {}).get("player_image") or "").strip()

    candidates = []
    if explicit:
        candidates.append(explicit)
    candidates.extend(
        [
            "rabbit player.jpg",
            "rabbit player.png",
            "rabbit player.jpeg",
            "rabbit_player.jpg",
            "rabbit_player.png",
            "rabbitplayer.jpg",
            "player_deck.jpg",
            "player_deck.png",
        ]
    )

    valid_exts = (".jpg", ".jpeg", ".png", ".webp")
    for cand in candidates:
        for base_dir in ("assets/source/player", "assets/source/branding", "assets", "."):
            p = os.path.join(base_dir, cand) if base_dir != "." else cand
            if os.path.isfile(p):
                return norm_path(p)

    for folder in ("assets/source/player", "assets/source/branding", "assets", "."):
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            ext = os.path.splitext(fname.lower())[1]
            if ext not in valid_exts:
                continue
            nk = _norm_key(fname)
            if ("rabbit" in nk and "player" in nk) or nk in ("playerdeck", "musicplayer", "audiodeck"):
                full = os.path.join(folder, fname) if folder != "." else fname
                if os.path.isfile(full):
                    return norm_path(full)

    return None


def get_deck_hash(cfg=None):
    p = find_player_deck_image(cfg)
    if p and os.path.isfile(p):
        return file_sha256(p)[:16]
    return "procedural"


def pick_unique_visual_style(used_styles, seed_key):
    """Pick a dark-industrial style never duplicated until all 6 archetypes are used."""
    counts = {s: 0 for s in VISUAL_STYLES}
    for s in used_styles:
        if s in counts:
            counts[s] += 1
    min_count = min(counts.values())
    candidates = [s for s in VISUAL_STYLES if counts[s] == min_count]
    seed_int = int(hashlib.sha256(seed_key.encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed_int)
    return rng.choice(candidates), seed_int % 999983


def sync_playlist_config(cfg_path="profile_config.json"):
    """
    Scans assets/music/ (and legacy root theme.mp3) for MP3 tracks.
    Preserves all existing titles, links, and styles.
    Applies the one-time `mist_battery_wave` upgrade specifically to Track 2
    (Down the Rabbit Hole) without disturbing any other track.
    """
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    changed = False
    music_cfg = cfg.setdefault("music", {})
    music_dir = norm_path(music_cfg.get("music_dir", "assets/music"))
    video_dir = norm_path(music_cfg.get("video_dir", "assets/music_videos"))
    default_artist = music_cfg.get("artist") or cfg.get("brand_name", "RABBiT PRODUCTIONS")

    if music_cfg.get("music_dir") != music_dir:
        music_cfg["music_dir"] = music_dir
        changed = True
    if music_cfg.get("video_dir") != video_dir:
        music_cfg["video_dir"] = video_dir
        changed = True

    os.makedirs(music_dir, exist_ok=True)
    os.makedirs(video_dir, exist_ok=True)

    playlist = cfg.get("playlist")
    if not isinstance(playlist, list):
        playlist = []
        changed = True

    legacy_mp3 = norm_path(music_cfg.get("mp3_file", "theme.mp3"))
    legacy_url = (music_cfg.get("inline_video_url") or "").strip()
    if not playlist and (os.path.isfile(legacy_mp3) or legacy_url):
        playlist.append(
            {
                "id": "track_01",
                "title": music_cfg.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"),
                "artist": default_artist,
                "mp3_file": legacy_mp3,
                "mp4_file": "assets/profile_track.mp4",
                "visual_style": "reactor_core",
                "visual_seed": 1337,
                "inline_video_url": legacy_url,
            }
        )
        changed = True

    known_mp3s = set()
    used_styles = []
    used_ids = set()

    for idx, tr in enumerate(playlist):
        mp3_norm = norm_path(tr.get("mp3_file", ""))
        if tr.get("mp3_file") != mp3_norm:
            tr["mp3_file"] = mp3_norm
            changed = True
        if mp3_norm:
            known_mp3s.add(mp3_norm.lower())
            known_mp3s.add(os.path.basename(mp3_norm).lower())

        tid = tr.get("id") or f"track_{idx + 1:02d}"
        if tr.get("id") != tid:
            tr["id"] = tid
            changed = True
        used_ids.add(tid)

        if not tr.get("artist"):
            tr["artist"] = default_artist
            changed = True

        if not tr.get("mp4_file"):
            slug = slugify(mp3_norm or tid)
            tr["mp4_file"] = f"{video_dir}/{tid}_{slug}.mp4"
            changed = True

        # One-time custom style override specifically for Down the Rabbit Hole
        if _is_down_the_rabbit_hole(tr):
            if tr.get("visual_style") != "mist_battery_wave":
                tr["visual_style"] = "mist_battery_wave"
                changed = True

        if tr.get("visual_style") not in VALID_VISUAL_STYLES:
            style, seed = pick_unique_visual_style(used_styles, f"{tid}|{mp3_norm}")
            tr["visual_style"] = style
            tr["visual_seed"] = seed
            changed = True
        elif "visual_seed" not in tr:
            seed_int = int(hashlib.sha256(f"{tid}|{mp3_norm}".encode("utf-8")).hexdigest()[:8], 16)
            tr["visual_seed"] = seed_int % 999983
            changed = True

        if "inline_video_url" not in tr:
            tr["inline_video_url"] = ""
            changed = True

        if tr["visual_style"] in VISUAL_STYLES:
            used_styles.append(tr["visual_style"])

    discovered = []
    if os.path.isdir(music_dir):
        for fname in sorted(os.listdir(music_dir)):
            if fname.lower().endswith(".mp3"):
                rel = norm_path(os.path.join(music_dir, fname))
                if rel.lower() not in known_mp3s and fname.lower() not in known_mp3s:
                    discovered.append(rel)

    if os.path.isfile("theme.mp3") and "theme.mp3" not in known_mp3s:
        discovered.insert(0, "theme.mp3")

    for rel_mp3 in discovered:
        next_num = len(playlist) + 1
        while f"track_{next_num:02d}" in used_ids:
            next_num += 1
        tid = f"track_{next_num:02d}"
        used_ids.add(tid)

        slug = slugify(rel_mp3)
        style, seed = pick_unique_visual_style(used_styles, f"{tid}|{rel_mp3}")
        used_styles.append(style)

        new_entry = {
            "id": tid,
            "title": prettify_title(rel_mp3),
            "artist": default_artist,
            "mp3_file": rel_mp3,
            "mp4_file": f"{video_dir}/{tid}_{slug}.mp4",
            "visual_style": style,
            "visual_seed": seed,
            "inline_video_url": "",
        }
        if _is_down_the_rabbit_hole(new_entry):
            new_entry["visual_style"] = "mist_battery_wave"

        playlist.append(new_entry)
        changed = True
        print(
            f"[NEW TRACK DETECTED] {rel_mp3} -> slot '{tid}' "
            f"(style={new_entry['visual_style']}, mp4={new_entry['mp4_file']}, inline_video_url='')"
        )

    cfg["playlist"] = playlist

    if playlist:
        first = playlist[0]
        if first.get("inline_video_url") and music_cfg.get("inline_video_url") != first["inline_video_url"]:
            music_cfg["inline_video_url"] = first["inline_video_url"]
            changed = True

    if changed:
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
            f.write("\n")

    return cfg, changed


def build_hd_deck_backdrop(style, track, theme, cfg=None):
    """
    Loads the crisp 2K `assets/rabbit player.jpg` chassis at exact 1280x320 (4:1),
    bakes the crisp track title + archetype tag + subtle OLED tactical grid ONCE
    into the recessed pitch-black screens, and leaves the outer artwork untouched.
    """
    from PIL import Image, ImageDraw, ImageEnhance

    W, H = VIDEO_W, VIDEO_H
    resample = getattr(Image, "Resampling", Image).LANCZOS

    c_main = hex_to_rgb(theme["video_main"])
    c_sec = hex_to_rgb(theme["secondary"])

    deck_path = find_player_deck_image(cfg)
    if deck_path and os.path.isfile(deck_path):
        src = Image.open(deck_path).convert("RGB")
        sw, sh = src.size
        target_ratio = W / float(H)
        cur_ratio = sw / float(sh)
        if abs(cur_ratio - target_ratio) > 0.015:
            if cur_ratio > target_ratio:
                new_w = int(round(sh * target_ratio))
                x0 = max(0, (sw - new_w) // 2)
                src = src.crop((x0, 0, x0 + new_w, sh))
            else:
                new_h = int(round(sw / target_ratio))
                y0 = max(0, (sh - new_h) // 2)
                src = src.crop((0, y0, sw, y0 + new_h))
        base = src.resize((W, H), resample)
        base = ImageEnhance.Sharpness(base).enhance(1.12)
        base = ImageEnhance.Contrast(base).enhance(1.04)
        print(f"HD Deck Chassis: loaded {deck_path} -> {W}x{H}")
    else:
        base = Image.new("RGB", (W, H), (7, 8, 13))
        d0 = ImageDraw.Draw(base)
        d0.rectangle((HDR_X0 - 4, HDR_Y0 - 4, HDR_X1 + 4, HDR_Y1 + 4), fill=(4, 5, 8), outline=c_sec, width=2)
        d0.rectangle((VIZ_X0 - 4, VIZ_Y0 - 4, VIZ_X1 + 4, VIZ_Y1 + 4), fill=(4, 5, 8), outline=c_main, width=2)

    draw = ImageDraw.Draw(base)

    # Pure near-black OLED glass inside both screen bays for maximum contrast
    draw.rectangle((HDR_X0, HDR_Y0, HDR_X1, HDR_Y1), fill=(4, 5, 9))
    draw.rectangle((VIZ_X0, VIZ_Y0, VIZ_X1, VIZ_Y1), fill=(4, 5, 9))

    # Subtle crisp engineering grid inside the main visualizer screen bay
    grid_col = (12, 15, 22) if style == "mist_battery_wave" else (14, 18, 27)
    for gx in range(VIZ_X0 + 24, VIZ_X1, 36):
        draw.line([(gx, VIZ_Y0 + 2), (gx, VIZ_Y1 - 2)], fill=grid_col, width=1)
    for gy in range(VIZ_Y0 + 22, VIZ_Y1, 26):
        draw.line([(VIZ_X0 + 2, gy), (VIZ_X1 - 2, gy)], fill=grid_col, width=1)

    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    bold_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    f_title = load_font(bold_paths, 21)
    f_meta = load_font(mono_paths, 11)
    f_tiny = load_font(mono_paths, 10)

    if style == "mist_battery_wave":
        # Ultra-clean dark OLED glass with one subtle floor baseline — zero extra clutter
        draw.line([(VIZ_X0 + 10, VIZ_Y1 - 18), (VIZ_X1 - 10, VIZ_Y1 - 18)], fill=(26, 36, 52), width=1)

    elif style == "reactor_core":
        draw.line([(VIZ_X0 + 8, VIZ_Y0 + 50), (VIZ_X1 - 8, VIZ_Y0 + 50)], fill=(24, 30, 44), width=1)
        draw.line([(VIZ_X0 + 8, VIZ_Y0 + 25), (VIZ_X1 - 8, VIZ_Y0 + 25)], fill=(18, 24, 36), width=1)
        draw.line([(VIZ_X0 + 8, VIZ_Y1 - 24), (VIZ_X1 - 8, VIZ_Y1 - 24)], fill=(34, 42, 60), width=1)
        draw.text((VIZ_X0 + 10, VIZ_Y0 + 4), "OSC // LIVE", font=f_tiny, fill=(74, 86, 112))
        draw.text((VIZ_X0 + 10, VIZ_Y0 + 54), "SPECTRUM // 48-CH", font=f_tiny, fill=(74, 86, 112))

    elif style == "dual_turbine":
        cy = (VIZ_Y0 + VIZ_Y1) // 2
        draw.line([(VIZ_X0 + 150, cy), (VIZ_X1 - 150, cy)], fill=(32, 40, 56), width=1)
        for cx in (VIZ_X0 + 74, VIZ_X1 - 74):
            draw.ellipse((cx - 66, cy - 66, cx + 66, cy + 66), outline=(26, 32, 46), width=1)
            draw.ellipse((cx - 56, cy - 56, cx + 56, cy + 56), outline=(20, 26, 38), width=1)

    elif style == "radar_intercept":
        cx = VIZ_X0 + 82
        cy = (VIZ_Y0 + VIZ_Y1) // 2
        for r in (22, 44, 66):
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(20, 36, 46), width=1)
        draw.line([(cx - 68, cy), (cx + 68, cy)], fill=(20, 34, 44), width=1)
        draw.line([(cx, cy - 68), (cx, cy + 68)], fill=(20, 34, 44), width=1)
        draw.line([(VIZ_X0 + 164, VIZ_Y0 + 4), (VIZ_X0 + 164, VIZ_Y1 - 4)], fill=(30, 38, 54), width=1)
        draw.line([(VIZ_X0 + 174, VIZ_Y0 + 62), (VIZ_X1 - 8, VIZ_Y0 + 62)], fill=(24, 32, 46), width=1)
        draw.text((VIZ_X0 + 176, VIZ_Y0 + 4), "PHASE_LOCK // INTERCEPT", font=f_tiny, fill=(74, 88, 112))

    elif style == "plasma_grid":
        hy = VIZ_Y0 + 96
        draw.line([(VIZ_X0 + 4, hy), (VIZ_X1 - 4, hy)], fill=(34, 44, 62), width=1)
        mid_x = (VIZ_X0 + VIZ_X1) // 2
        for k in range(-9, 10):
            draw.line([(mid_x + k * 34, hy), (mid_x + k * 96, VIZ_Y1 - 2)], fill=(18, 22, 34), width=1)

    elif style == "seismic_vault":
        div_x = VIZ_X1 - 166
        draw.line([(div_x, VIZ_Y0 + 4), (div_x, VIZ_Y1 - 4)], fill=(30, 38, 54), width=1)
        band_info = [
            ("CH_01 // SUB_BASS", VIZ_Y0 + 26),
            ("CH_02 // MID_CORE", VIZ_Y0 + 78),
            ("CH_03 // HI_TREBLE", VIZ_Y0 + 130),
        ]
        for lbl, cy_b in band_info:
            draw.line([(VIZ_X0 + 8, cy_b), (div_x - 10, cy_b)], fill=(20, 26, 38), width=1)
            draw.text((VIZ_X0 + 10, cy_b - 22), lbl, font=f_tiny, fill=(76, 88, 112))
        rcx, rcy = div_x + 83, (VIZ_Y0 + VIZ_Y1) // 2
        draw.ellipse((rcx - 66, rcy - 66, rcx + 66, rcy + 66), outline=(24, 30, 44), width=1)

    else:
        for py in range(VIZ_Y0 + 18, VIZ_Y1 - 10, 18):
            draw.line([(VIZ_X0 + 8, py), (VIZ_X1 - 8, py)], fill=(16, 20, 30), width=1)
        draw.text((VIZ_X0 + 10, VIZ_Y0 + 3), "36-CH MATRIX // MASTER_BUS", font=f_tiny, fill=(76, 88, 112))

    # Static crisp Track Title & Tag inside the TOP HEADER TROUGH
    tid = str(track.get("id", "TRACK_01")).upper()
    title = clip(track.get("title", "RABBiT TRACK"), 34).upper()
    style_tag = "MIST_WAVE" if style == "mist_battery_wave" else style.upper()

    draw.text((HDR_X0 + 10, HDR_Y0 + 2), title, font=f_title, fill=c_main)
    draw.text((HDR_X0 + 8, HDR_Y0 + 1), title, font=f_title, fill=(246, 249, 255))
    draw.text((HDR_X1 - 246, HDR_Y0 + 7), f"{tid} // {style_tag}", font=f_meta, fill=(122, 138, 168), anchor="ra")

    # Timeline progress track trough at bottom of header bay
    draw.rectangle((HDR_X0 + 8, HDR_Y1 - 9, HDR_X1 - 166, HDR_Y1 - 3), fill=(16, 20, 32), outline=(36, 44, 64), width=1)

    return base


def _build_mist_layer(W, H, i, bass, c_main, c_sec):
    """Generates a smooth, dark rolling atmospheric neon mist layer along the screen floor."""
    import numpy as np
    from PIL import Image

    # Compute on 1/2 grid for silky smooth fog gradients and minimal CPU overhead
    mw, mh = W // 2, H // 2
    yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
    xn = xx / float(mw)
    yn = yy / float(mh)

    t = i * 0.045
    # Two counter-drifting volumetric mist banks hugging the lower 58% of the screen
    w1 = 0.5 + 0.5 * np.sin(xn * 6.4 - t + np.sin(yn * 3.2 + t * 0.5) * 0.7)
    w2 = 0.5 + 0.5 * np.cos(xn * 9.8 + t * 0.72 + np.cos(yn * 4.0 - t * 0.4) * 0.6)

    # Vertical rise rises gently with bass while keeping top sky clean pitch-black
    rise_a = np.clip((yn - (0.36 - bass * 0.10)) / 0.64, 0.0, 1.0) ** 1.75
    rise_b = np.clip((yn - (0.48 - bass * 0.08)) / 0.52, 0.0, 1.0) ** 1.55

    # Soft side edge fade so mist never clips abruptly against bezel
    edge_x = np.sin(np.clip(xn, 0.0, 1.0) * math.pi) ** 0.35

    dens_main = rise_a * (0.35 + 0.65 * w1) * edge_x * (0.20 + 0.20 * bass)
    dens_sec = rise_b * (0.30 + 0.70 * w2) * edge_x * (0.14 + 0.16 * bass)

    rgb = np.zeros((mh, mw, 3), dtype=np.float32)
    for ch in range(3):
        rgb[:, :, ch] = dens_main * c_main[ch] + dens_sec * c_sec[ch]

    mist_small = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")
    return mist_small.resize((W, H), getattr(Image, "Resampling", Image).BILINEAR)


def _render_viz_overlay(
    style,
    i,
    fps,
    sr,
    samples,
    smooth,
    peaks,
    frame_rms,
    sparks,
    prng,
    c_main,
    c_hot,
    c_dim,
    c_acc,
    c_sec,
):
    """
    Renders the dynamic visualizer ONLY inside the 900x158 screen bay at razor-sharp
    native pixel crispness (with 2x supersampling for curved arcs/waveforms so lines
    never look jagged or blotchy). Returns an RGB image of size (VIZ_W, VIZ_H).
    """
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    W, H = VIZ_W, VIZ_H
    n_bands = len(smooth)
    bass = float(np.mean(smooth[0:5]))
    mids = float(np.mean(smooth[10:24]))
    highs = float(np.mean(smooth[28:]))

    center_s = int((i / float(fps)) * sr)
    w_start = max(0, center_s - 256)
    w_chunk = samples[w_start : w_start + 512]
    if len(w_chunk) < 512:
        w_chunk = np.pad(w_chunk, (0, 512 - len(w_chunk)))
    w_sub = w_chunk[::4]
    amp_norm = max(0.06, float(np.max(np.abs(w_sub))))
    gain_unit = min(1.0, frame_rms[i] * 5.2)

    # Sharp native 1x layer for crisp integer-aligned bars/LEDs
    sharp = Image.new("RGB", (W, H), (0, 0, 0))
    sd = ImageDraw.Draw(sharp)

    # 2x supersampled layer for silky anti-aliased curves, rings, radar & waveforms
    aa = Image.new("RGB", (W * 2, H * 2), (0, 0, 0))
    ad = ImageDraw.Draw(aa)
    has_aa = False

    if style == "mist_battery_wave":
        # Ultra-clean, minimalist rolling battery-bar wave over dark atmospheric mist
        has_aa = True
        mist_img = _build_mist_layer(W, H, i, bass, c_main, c_sec)

        cols = 44
        base_y = H - 19
        n_cells = 14
        cell_h = 5
        cell_pitch = 8  # 5px glowing cell + 3px crisp black gap

        # Smooth neighboring levels so the battery bars roll like a clean liquid wave
        wave_lvls = np.zeros(cols, dtype=np.float32)
        wave_pks = np.zeros(cols, dtype=np.float32)
        for c in range(cols):
            b0 = max(0, c - 1)
            b1 = min(n_bands - 1, c)
            b2 = min(n_bands - 1, c + 1)
            wave_lvls[c] = 0.22 * smooth[b0] + 0.56 * smooth[b1] + 0.22 * smooth[b2]
            wave_pks[c] = 0.18 * peaks[b0] + 0.64 * peaks[b1] + 0.18 * peaks[b2]

        crest_pts = []
        for c in range(cols):
            bx = 14 + c * 20
            lvl = float(wave_lvls[c])
            pk = float(wave_pks[c])
            lit = max(1, min(n_cells, int(round(lvl * n_cells))))
            pk_cell = max(1, min(n_cells, int(round(pk * n_cells))))

            # Subtle dark unlit battery rack cells (very faint ghost outlines)
            for s in range(lit, n_cells):
                sy1 = base_y - s * cell_pitch
                sy0 = sy1 - cell_h
                sd.rectangle((bx, sy0, bx + 13, sy1), fill=(11, 15, 22))

            # Lit glowing high-contrast battery cells
            for s in range(lit):
                sy1 = base_y - s * cell_pitch
                sy0 = sy1 - cell_h
                frac = s / float(max(1, n_cells - 1))
                if s >= n_cells - 3:
                    col_cell = c_hot
                elif s >= n_cells - 6:
                    col_cell = c_sec
                else:
                    # Smooth energy transition up the battery stack
                    col_cell = (
                        int(c_main[0] * (1.0 - frac * 0.35) + c_sec[0] * (frac * 0.35)),
                        int(c_main[1] * (1.0 - frac * 0.35) + c_sec[1] * (frac * 0.35)),
                        int(c_main[2] * (1.0 - frac * 0.35) + c_sec[2] * (frac * 0.35)),
                    )
                sd.rectangle((bx, sy0, bx + 13, sy1), fill=col_cell)

            # Crisp white floating peak cell cap
            py1 = base_y - (pk_cell - 1) * cell_pitch
            sd.rectangle((bx, py1 - cell_h, bx + 13, py1 - cell_h + 2), fill=(255, 255, 255))

            # Soft mist-floor reflection cells underneath baseline
            ref_cells = min(2, max(1, lit // 4))
            for rs in range(ref_cells):
                ry0 = base_y + 4 + rs * 6
                sd.rectangle((bx, ry0, bx + 13, min(H - 2, ry0 + 3)), fill=c_dim)

            top_y = base_y - lit * cell_pitch - 3
            crest_pts.append(((bx + 6.5) * 2.0, max(10.0, float(top_y)) * 2.0))

        # Smooth anti-aliased energy wave ribbon riding across the crests of the battery bars
        if len(crest_pts) >= 2:
            ad.line(crest_pts, fill=c_sec, width=5)
            ad.line(crest_pts, fill=(255, 255, 255), width=2)

        aa_down = aa.resize((W, H), getattr(Image, "Resampling", Image).LANCZOS)
        bars_and_wave = ImageChops.add(sharp, aa_down)
        tight_halo = bars_and_wave.filter(ImageFilter.GaussianBlur(radius=1.8))
        out = ImageChops.add(mist_img, tight_halo)
        return ImageChops.add(out, bars_and_wave)

    elif style == "reactor_core":
        has_aa = True
        pts = []
        for idx_p in range(128):
            px = (12 + idx_p * 6.90) * 2.0
            py = max(6.0, min(46.0, 26.0 - (float(w_sub[idx_p]) / amp_norm) * gain_unit * 20.0)) * 2.0
            pts.append((px, py))
        ad.line(pts, fill=c_sec, width=6)
        ad.line(pts, fill=(255, 255, 255), width=2)

        n_bars = 48
        base_y = H - 25
        max_h = 74
        for b in range(n_bars):
            src_b = min(n_bands - 1, int(b * (n_bands / float(n_bars))))
            lvl = float(smooth[src_b])
            pk = float(peaks[src_b])
            bx = 16 + b * 18
            bh = max(3, int(lvl * max_h))
            y_top = base_y - bh

            sd.rectangle((bx, y_top, bx + 12, base_y), fill=c_main)
            if lvl > 0.56:
                hot_h = max(4, int((lvl - 0.48) * 38))
                sd.rectangle((bx + 2, y_top, bx + 10, min(base_y, y_top + hot_h)), fill=c_hot)

            for sy in range(base_y - 5, y_top, -6):
                sd.line([(bx, sy), (bx + 12, sy)], fill=(0, 0, 0), width=2)

            pk_y = max(56, base_y - int(pk * max_h))
            sd.rectangle((bx, pk_y - 2, bx + 12, pk_y), fill=(255, 255, 255))

            ref_h = max(2, int(bh * 0.24))
            sd.rectangle((bx, base_y + 4, bx + 12, min(H - 3, base_y + 4 + ref_h)), fill=c_dim)

            if lvl > 0.78 and prng.random() < 0.12 and len(sparks) < 28:
                sparks.append([float(bx + 6), float(y_top - 2), prng.uniform(-1.3, 1.3), prng.uniform(-3.6, -1.4), prng.randint(7, 13)])

    elif style == "dual_turbine":
        has_aa = True
        cy = H // 2
        rot_l = (i * 3.2) % 360
        rot_r = (-i * 3.2) % 360
        for cx, rot, col in ((74, rot_l, c_main), (W - 74, rot_r, c_sec)):
            rw = 8 if bass > 0.56 else 4
            for seg in range(0, 360, 90):
                ad.arc(((cx - 58) * 2, (cy - 58) * 2, (cx + 58) * 2, (cy + 58) * 2), start=rot + seg, end=rot + seg + 54, fill=col, width=rw)
            br = int(16 + bass * 30)
            ad.ellipse(((cx - br) * 2, (cy - br) * 2, (cx + br) * 2, (cy + br) * 2), outline=c_hot if bass > 0.6 else col, width=4)
            for k in range(6):
                ang = math.radians(rot * 1.4 + k * 60)
                ad.line(
                    [((cx + math.cos(ang) * 12) * 2, (cy + math.sin(ang) * 12) * 2), ((cx + math.cos(ang) * 48) * 2, (cy + math.sin(ang) * 48) * 2)],
                    fill=col,
                    width=3,
                )
            ad.ellipse(((cx - 8) * 2, (cy - 8) * 2, (cx + 8) * 2, (cy + 8) * 2), fill=c_hot if bass > 0.55 else col)

        n_use = 36
        for b in range(n_use):
            src_b = min(n_bands - 1, int(b * (n_bands / float(n_use))))
            lvl = float(smooth[src_b])
            pk = float(peaks[src_b])
            bx = 160 + b * 16
            bh = max(3, int(lvl * 66))
            col_b = c_main if b < n_use // 2 else c_sec
            sd.rectangle((bx, cy - bh, bx + 11, cy - 1), fill=col_b)
            sd.rectangle((bx, cy + 2, bx + 11, min(H - 6, cy + 2 + int(bh * 0.82))), fill=c_dim)
            if lvl > 0.56:
                hh = max(4, int((lvl - 0.45) * 34))
                sd.rectangle((bx + 2, cy - bh, bx + 9, min(cy - 1, cy - bh + hh)), fill=c_hot)
            for sy in range(cy - 5, cy - bh, -6):
                sd.line([(bx, sy), (bx + 11, sy)], fill=(0, 0, 0), width=2)
            pk_y = max(8, cy - int(pk * 66))
            sd.rectangle((bx, pk_y - 2, bx + 11, pk_y), fill=(255, 255, 255))

    elif style == "radar_intercept":
        has_aa = True
        cx, cy = 82, H // 2
        sweep_deg = (i * 4.5) % 360
        for trail in range(6):
            tr_rad = math.radians(sweep_deg - trail * 4.5)
            col_t = (255, 255, 255) if trail == 0 else (c_sec if trail < 3 else c_dim)
            ad.line(
                [(cx * 2, cy * 2), ((cx + math.cos(tr_rad) * 65) * 2, (cy + math.sin(tr_rad) * 65) * 2)],
                fill=col_t,
                width=5 if trail == 0 else 2,
            )
        for b in range(0, n_bands, 3):
            lvl = float(smooth[b])
            if lvl > 0.36:
                ang = math.radians((b * 29 + i * 0.8) % 360)
                dist = 14 + lvl * 48
                bx = cx + math.cos(ang) * dist
                by = cy + math.sin(ang) * dist
                sz = 3 if lvl > 0.7 else 2
                sd.rectangle((bx - sz, by - sz, bx + sz, by + sz), fill=(255, 255, 255) if lvl > 0.72 else c_main)

        pulse_r = int(12 + ((i * 3) % 54))
        ad.ellipse(((cx - pulse_r) * 2, (cy - pulse_r) * 2, (cx + pulse_r) * 2, (cy + pulse_r) * 2), outline=c_dim, width=2)

        pts_a, pts_b = [], []
        for idx_p in range(128):
            px = (176 + idx_p * 5.58) * 2.0
            val = (float(w_sub[idx_p]) / amp_norm) * gain_unit * 24.0
            pts_a.append((px, max(10.0, min(58.0, 34.0 - val)) * 2.0))
            pts_b.append((px, max(10.0, min(58.0, 34.0 + val * 0.55)) * 2.0))
        ad.line(pts_b, fill=c_sec, width=4)
        ad.line(pts_a, fill=c_main, width=5)
        ad.line(pts_a, fill=(255, 255, 255), width=2)

        n_use = 40
        for b in range(n_use):
            src_b = min(n_bands - 1, int(b * (n_bands / float(n_use))))
            lvl = float(smooth[src_b])
            pk = float(peaks[src_b])
            bx = 178 + b * 17
            bh = max(4, int(lvl * 78))
            y_top = H - 8 - bh
            sd.rectangle((bx, y_top, bx + 12, H - 8), fill=c_sec if b % 4 == 0 else c_main)
            for sy in range(H - 13, y_top, -6):
                sd.line([(bx, sy), (bx + 12, sy)], fill=(0, 0, 0), width=2)
            pk_y = max(68, H - 8 - int(pk * 78))
            sd.rectangle((bx, pk_y - 2, bx + 12, pk_y), fill=(255, 255, 255))

    elif style == "plasma_grid":
        has_aa = True
        hy = 96
        scroll = (i * 0.08) % 1.0
        for row_k in range(5):
            t = ((row_k + scroll) / 5.0) ** 1.6
            ry = int(hy + t * (H - hy - 4))
            sd.line([(6, ry), (W - 6, ry)], fill=c_main if row_k >= 3 else c_dim, width=2 if bass > 0.6 else 1)

        n_use = 44
        for b in range(n_use):
            lvl = float(smooth[b])
            pk = float(peaks[b])
            bx = 12 + b * 20
            bh = max(4, int(lvl * 78))
            fh = int(bh * 0.62)
            sd.rectangle((bx, 6, bx + 14, 6 + fh), fill=c_sec if b % 3 == 0 else c_dim)
            sd.rectangle((bx, 6 + fh, bx + 14, 8 + fh), fill=c_hot)
            y_top = hy - bh
            sd.rectangle((bx, y_top, bx + 14, hy - 1), fill=c_main)
            if lvl > 0.58:
                sd.rectangle((bx + 3, y_top, bx + 11, min(hy - 1, y_top + 16)), fill=c_hot)
            pk_y = max(10, hy - int(pk * 78))
            sd.rectangle((bx, pk_y - 2, bx + 14, pk_y), fill=(255, 255, 255))

        pts = []
        for idx_p in range(128):
            px = (10 + idx_p * 6.92) * 2.0
            py = max(36.0, min(148.0, hy - (float(w_sub[idx_p]) / amp_norm) * gain_unit * 34.0)) * 2.0
            pts.append((px, py))
        ad.line(pts, fill=c_sec, width=6)
        ad.line(pts, fill=(255, 255, 255), width=2)

    elif style == "seismic_vault":
        has_aa = True
        div_x = W - 166
        channels = [
            (26.0, bass, c_main, 1.0, 0),
            (78.0, mids, c_sec, 1.8, 3),
            (130.0, highs, c_acc, 2.9, 6),
        ]
        for cy_ch, lvl_ch, col_ch, freq_mul, phase_off in channels:
            pts = []
            for idx_p in range(106):
                px = (12 + idx_p * 6.72) * 2.0
                raw_v = float(w_sub[min(127, idx_p)]) / amp_norm
                mod = math.sin(idx_p * 0.24 * freq_mul + i * 0.45 + phase_off)
                amp = (raw_v * 0.62 + mod * 0.38) * (4.0 + lvl_ch * 16.0)
                py = max(cy_ch - 19.0, min(cy_ch + 19.0, cy_ch - amp)) * 2.0
                pts.append((px, py))
            ad.line(pts, fill=col_ch, width=5)
            ad.line(pts, fill=(255, 255, 255), width=2)

        rcx, rcy = div_x + 83, H // 2
        for b in range(n_bands):
            ang = math.radians((b / float(n_bands)) * 360.0 + i * 1.1)
            r0 = 24
            r1 = 27 + float(smooth[b]) * 38.0
            col_r = (255, 255, 255) if smooth[b] > 0.72 else (c_hot if smooth[b] > 0.55 else c_main)
            ad.line(
                [((rcx + math.cos(ang) * r0) * 2, (rcy + math.sin(ang) * r0) * 2), ((rcx + math.cos(ang) * r1) * 2, (rcy + math.sin(ang) * r1) * 2)],
                fill=col_r,
                width=5,
            )
        ad.ellipse(((rcx - 20) * 2, (rcy - 20) * 2, (rcx + 20) * 2, (rcy + 20) * 2), outline=c_sec, width=4)

    else:
        cols = 36
        for b in range(cols):
            src_b = min(n_bands - 1, int(b * (n_bands / float(cols))))
            lvl = float(smooth[src_b])
            pk = float(peaks[src_b])
            bx = 14 + b * 24 + 4
            n_segs = 17
            lit = max(1, int(round(lvl * n_segs)))
            pk_seg = max(1, min(n_segs, int(round(pk * n_segs))))
            for s in range(lit):
                sy1 = H - 8 - s * 8
                sy0 = sy1 - 5
                if s >= 13:
                    col_s = c_hot
                elif s >= 9:
                    col_s = c_sec
                else:
                    col_s = c_main
                sd.rectangle((bx, sy0, bx + 17, sy1), fill=col_s)
            py1 = H - 8 - (pk_seg - 1) * 8
            sd.rectangle((bx, py1 - 5, bx + 17, py1 - 2), fill=(255, 255, 255))

    next_sparks = []
    for sp in sparks:
        sp[0] += sp[2]
        sp[1] += sp[3]
        sp[3] += 0.24
        sp[4] -= 1
        if sp[4] > 0 and 8 < sp[0] < W - 8 and 8 < sp[1] < H - 10:
            col_s = (255, 255, 255) if sp[4] > 5 else c_main
            sd.rectangle((sp[0] - 1, sp[1] - 1, sp[0] + 1, sp[1] + 1), fill=col_s)
            next_sparks.append(sp)
    sparks[:] = next_sparks

    if has_aa:
        aa_down = aa.resize((W, H), getattr(Image, "Resampling", Image).LANCZOS)
        combined = ImageChops.add(sharp, aa_down)
    else:
        combined = sharp

    tight_halo = combined.filter(ImageFilter.GaussianBlur(radius=2.2))
    return ImageChops.add(tight_halo, combined)


def _compute_bitrates(duration, target_mb=7.4, audio_kbps=96):
    """Calculate strict VBV video/audio bitrates guaranteed to stay under 10 MB."""
    total_kbps = (target_mb * 8192.0) / max(1.0, float(duration))
    if total_kbps < 190:
        audio_kbps = 80
    video_kbps = int(max(85, min(950, total_kbps - audio_kbps)))
    maxrate_kbps = int(max(video_kbps + 12, video_kbps * 1.12))
    bufsize_kbps = int(max(video_kbps + 24, video_kbps * 1.25))
    return video_kbps, maxrate_kbps, bufsize_kbps, audio_kbps


def _enforce_size_limit(out_path, duration):
    """Hard safety guard: if encoded MP4 ever exceeds MAX_ALLOWED_MB, tightly re-encode."""
    size_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    if size_mb <= MAX_ALLOWED_MB:
        return size_mb

    print(
        f"[SIZE GUARD] {out_path} landed at {size_mb:.2f} MB (> {MAX_ALLOWED_MB:.2f} MB). "
        f"Running tight VBV pass to guarantee GitHub <10MB upload..."
    )
    tmp_path = out_path + ".tight.mp4"
    tight_audio = 80
    target_mb = 7.2
    tight_video = int(max(70, ((target_mb * 8192.0) / max(1.0, float(duration))) - tight_audio))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            out_path,
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-profile:v",
            "high",
            "-g",
            "120",
            "-b:v",
            f"{tight_video}k",
            "-maxrate",
            f"{tight_video}k",
            "-bufsize",
            f"{int(tight_video * 1.15)}k",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            f"{tight_audio}k",
            "-movflags",
            "+faststart",
            tmp_path,
        ],
        check=True,
    )
    os.replace(tmp_path, out_path)
    new_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    print(f"[SIZE GUARD] Tightened {out_path} -> {new_mb:.2f} MB")
    return new_mb


def render_single_track_video(track, theme, cfg=None):
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw

    mp3_path = track.get("mp3_file", "")
    out_path = track.get("mp4_file", "")
    style = track.get("visual_style", "reactor_core")
    seed = int(track.get("visual_seed", 1337))

    if not mp3_path or not os.path.isfile(mp3_path):
        print(f"Skipping {track.get('id')}: MP3 missing ({mp3_path})")
        return False

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    W, H = VIDEO_W, VIDEO_H
    fps = 20
    sr = 22050

    c_main = hex_to_rgb(theme["video_main"])
    c_hot = hex_to_rgb(theme["video_hot"])
    c_dim = hex_to_rgb(theme["video_dim"])
    c_acc = hex_to_rgb(theme["video_accent"])
    c_sec = hex_to_rgb(theme["secondary"])

    decode = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", mp3_path, "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
        capture_output=True,
        check=True,
    )
    samples = np.frombuffer(decode.stdout, dtype=np.float32)
    n_samples = len(samples)
    duration = max(1.0, n_samples / float(sr))
    n_frames = max(1, int(duration * fps))

    n_bands = 44
    win_size = 2048
    window = np.hanning(win_size).astype(np.float32)
    bin_edges = np.geomspace(3, win_size // 2 - 2, n_bands + 1)
    band_slices = []
    for b in range(n_bands):
        lo = int(bin_edges[b])
        hi = max(lo + 1, int(bin_edges[b + 1]))
        band_slices.append((lo, min(hi, win_size // 2)))

    raw_levels = np.zeros((n_frames, n_bands), dtype=np.float32)
    frame_rms = np.zeros(n_frames, dtype=np.float32)

    for i in range(n_frames):
        center = int((i / float(fps)) * sr)
        start = max(0, center - win_size // 2)
        chunk = samples[start : start + win_size]
        if len(chunk) < win_size:
            chunk = np.pad(chunk, (0, win_size - len(chunk)))
        frame_rms[i] = float(np.sqrt(np.mean(chunk * chunk) + 1e-10))
        mag = np.abs(np.fft.rfft(chunk * window))
        for b, (lo, hi) in enumerate(band_slices):
            raw_levels[i, b] = float(np.mean(mag[lo:hi]))

    for b in range(n_bands):
        p95 = float(np.percentile(raw_levels[:, b], 95))
        scale = p95 if p95 > 1e-6 else 1.0
        raw_levels[:, b] = np.clip((raw_levels[:, b] / scale) ** 0.82, 0.0, 1.0)

    video_kbps, maxrate_kbps, bufsize_kbps, audio_kbps = _compute_bitrates(
        duration, target_mb=7.4, audio_kbps=96
    )
    print(
        f"Rendering HD [{track.get('id')}] style={style} ({duration:.1f}s) -> "
        f"{out_path} ({W}x{H} @ {fps}fps, {video_kbps}k video + {audio_kbps}k audio)"
    )

    base_img = build_hd_deck_backdrop(style, track, theme, cfg=cfg)
    base_viz_crop = base_img.crop((VIZ_X0, VIZ_Y0, VIZ_X1, VIZ_Y1))

    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    f_hud = load_font(mono_paths, 13)
    f_db = load_font(mono_paths, 15)

    enc = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{W}x{H}",
            "-r",
            str(fps),
            "-i",
            "-",
            "-i",
            mp3_path,
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-profile:v",
            "high",
            "-g",
            "120",
            "-aq-mode",
            "2",
            "-deblock",
            "-1:-1",
            "-b:v",
            f"{video_kbps}k",
            "-maxrate",
            f"{maxrate_kbps}k",
            "-bufsize",
            f"{bufsize_kbps}k",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            f"{audio_kbps}k",
            "-movflags",
            "+faststart",
            "-shortest",
            out_path,
        ],
        stdin=subprocess.PIPE,
    )

    smooth = np.full(n_bands, 0.06, dtype=np.float32)
    peaks = np.full(n_bands, 0.06, dtype=np.float32)
    sparks = []
    prng = random.Random(seed)
    total_m, total_s = divmod(duration, 60.0)
    total_str = f"{int(total_m):02d}:{int(total_s):02d}"

    bar_x0 = HDR_X0 + 9
    bar_x1 = HDR_X1 - 167
    bar_span = bar_x1 - bar_x0

    for i in range(n_frames):
        target = raw_levels[i]
        for b in range(n_bands):
            if target[b] >= smooth[b]:
                smooth[b] = 0.74 * target[b] + 0.26 * smooth[b]
            else:
                smooth[b] = max(0.04, smooth[b] * 0.76)
            if smooth[b] >= peaks[b]:
                peaks[b] = smooth[b]
            else:
                peaks[b] = max(smooth[b], peaks[b] - 0.026)

        frame = base_img.copy()

        viz_glow = _render_viz_overlay(
            style,
            i,
            fps,
            sr,
            samples,
            smooth,
            peaks,
            frame_rms,
            sparks,
            prng,
            c_main,
            c_hot,
            c_dim,
            c_acc,
            c_sec,
        )
        screen_comp = ImageChops.add(base_viz_crop, viz_glow)
        frame.paste(screen_comp, (VIZ_X0, VIZ_Y0))

        fd = ImageDraw.Draw(frame)
        db_val = max(-48.0, min(0.0, 20.0 * math.log10(frame_rms[i] + 1e-6) + 6.0))
        fd.text(
            (HDR_X1 - 10, HDR_Y0 + 3),
            f"{db_val:+.1f} dB",
            font=f_db,
            fill=c_hot if db_val > -4.0 else c_sec,
            anchor="ra",
        )

        db_ratio = max(0.0, min(1.0, (db_val + 42.0) / 42.0))
        db_w = int(db_ratio * 104)
        fd.rectangle((HDR_X1 - 114, HDR_Y0 + 21, HDR_X1 - 10, HDR_Y0 + 25), fill=(18, 22, 34))
        if db_w > 1:
            fd.rectangle((HDR_X1 - 114, HDR_Y0 + 21, HDR_X1 - 114 + db_w, HDR_Y0 + 25), fill=c_main)
            if db_w > 82:
                fd.rectangle((HDR_X1 - 114 + 82, HDR_Y0 + 21, HDR_X1 - 114 + db_w, HDR_Y0 + 25), fill=(255, 255, 255))

        cur_sec = i / float(fps)
        cm, cs = divmod(cur_sec, 60.0)
        fd.text(
            (HDR_X1 - 10, HDR_Y1 - 13),
            f"{int(cm):02d}:{int(cs):02d} / {total_str}",
            font=f_hud,
            fill=(228, 236, 255),
            anchor="ra",
        )

        prog = i / float(max(1, n_frames - 1))
        px_end = bar_x0 + max(4, int(prog * bar_span))
        fd.rectangle((bar_x0, HDR_Y1 - 8, px_end, HDR_Y1 - 4), fill=c_main)
        fd.rectangle((max(bar_x0, px_end - 7), HDR_Y1 - 8, px_end, HDR_Y1 - 4), fill=(255, 255, 255))

        enc.stdin.write(frame.tobytes())

    enc.stdin.close()
    rc = enc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed for {out_path} (exit {rc})")

    size_mb = _enforce_size_limit(out_path, duration)
    print(f"Rendered HD {out_path} ({size_mb:.2f} MB, {n_frames} frames, style={style})")
    return True


def _load_active_theme(cfg, themes_dict):
    default_t = cfg.get("default_theme", "grunge-pink")
    active = default_t
    if os.path.exists("state.json"):
        try:
            with open("state.json", "r", encoding="utf-8") as f:
                st = json.load(f)
                if st.get("active_theme") in themes_dict:
                    active = st["active_theme"]
        except Exception:
            pass
    return active, themes_dict.get(active, themes_dict["grunge-pink"])


def track_needs_render(tr, prev_record, cur_deck_hash, active_key, force_all=False):
    mp3_path = tr.get("mp3_file", "")
    mp4_path = tr.get("mp4_file", "")
    if not mp3_path or not os.path.isfile(mp3_path):
        return False, ""

    mp3_hash = file_sha256(mp3_path)
    mp4_exists = os.path.isfile(mp4_path)
    prev = prev_record or {}

    if force_all:
        return True, mp3_hash
    if not mp4_exists:
        return True, mp3_hash
    # Auto-re-render any MP4 that overshot GitHub's 10MB cap
    if os.path.getsize(mp4_path) > int(MAX_ALLOWED_MB * 1024 * 1024):
        return True, mp3_hash
    if prev.get("mp3_hash") != mp3_hash:
        return True, mp3_hash
    if prev.get("engine_version") != ENGINE_VERSION:
        return True, mp3_hash
    if prev.get("deck_hash") != cur_deck_hash:
        return True, mp3_hash
    if prev.get("visual_style") != tr.get("visual_style"):
        return True, mp3_hash

    has_hosted_link = bool((tr.get("inline_video_url") or "").strip())
    sig = (
        f"{ENGINE_VERSION}|{cur_deck_hash}|{mp3_hash}|{active_key}|"
        f"{tr.get('visual_style')}|{tr.get('visual_seed')}|"
        f"{tr.get('title')}|{tr.get('artist')}"
    )
    sig_hash = hashlib.sha256(sig.encode("utf-8")).hexdigest()
    if not has_hosted_link and prev.get("sig_hash") != sig_hash:
        return True, mp3_hash

    return False, mp3_hash


def render_new_or_changed_tracks(
    cfg_path="profile_config.json",
    hashes_path="assets/music_hashes.json",
    themes_dict=None,
    force_all=False,
):
    """
    Syncs assets/music/ -> profile_config.json and renders MP4s ONLY for tracks that
    are new, changed, oversized (>9.35 MB), or switched to a new visual style.
    """
    themes = themes_dict or DEFAULT_THEMES
    cfg, _ = sync_playlist_config(cfg_path)
    active_key, theme = _load_active_theme(cfg, themes)
    cur_deck_hash = get_deck_hash(cfg)

    hashes = {}
    if os.path.isfile(hashes_path):
        try:
            with open(hashes_path, "r", encoding="utf-8") as f:
                hashes = json.load(f)
        except Exception:
            hashes = {}

    rendered_info = []
    for tr in cfg.get("playlist", []):
        tid = tr.get("id", "track")
        mp3_path = tr.get("mp3_file", "")
        mp4_path = tr.get("mp4_file", "")
        if not mp3_path or not os.path.isfile(mp3_path):
            continue

        needs, mp3_hash = track_needs_render(
            tr, hashes.get(tid), cur_deck_hash, active_key, force_all=force_all
        )
        sig = (
            f"{ENGINE_VERSION}|{cur_deck_hash}|{mp3_hash}|{active_key}|"
            f"{tr.get('visual_style')}|{tr.get('visual_seed')}|"
            f"{tr.get('title')}|{tr.get('artist')}"
        )
        sig_hash = hashlib.sha256(sig.encode("utf-8")).hexdigest()

        if needs:
            ok = render_single_track_video(tr, theme, cfg=cfg)
            if ok:
                hashes[tid] = {
                    "mp3_file": mp3_path,
                    "mp4_file": mp4_path,
                    "mp3_hash": mp3_hash,
                    "sig_hash": sig_hash,
                    "engine_version": ENGINE_VERSION,
                    "deck_hash": cur_deck_hash,
                    "visual_style": tr.get("visual_style"),
                }
                rendered_info.append(
                    {
                        "id": tid,
                        "title": tr.get("title", ""),
                        "visual_style": tr.get("visual_style", ""),
                        "mp4_file": mp4_path,
                        "has_link": bool((tr.get("inline_video_url") or "").strip()),
                    }
                )
        else:
            print(f"Up-to-date HD [{tid}] ({tr.get('visual_style')}) — skipping render.")

    os.makedirs(os.path.dirname(hashes_path) or ".", exist_ok=True)
    with open(hashes_path, "w", encoding="utf-8") as f:
        json.dump(hashes, f, indent=2)
        f.write("\n")

    with open("assets/last_rendered_tracks.json", "w", encoding="utf-8") as f:
        json.dump(rendered_info, f, indent=2)
        f.write("\n")

    return [r["mp4_file"] for r in rendered_info]


if __name__ == "__main__":
    if "--sync-only" in sys.argv:
        sync_playlist_config()
    elif "--force-all" in sys.argv:
        render_new_or_changed_tracks(force_all=True)
    else:
        render_new_or_changed_tracks(force_all=False)
