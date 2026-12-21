"""
RABBiT PRODUCTIONS — Underground Industrial Music & Video Engine (v11)
Scans assets/music/ (plus root theme.mp3), auto-registers new tracks into
profile_config.json with blank inline_video_url slots ready for GitHub links,
and renders deterministic, non-repeating 1280x360 dark-industrial MP4 decks.
"""

import hashlib
import json
import math
import os
import random
import re
import subprocess
import sys

ENGINE_VERSION = "v11-industrial-multi"

VISUAL_STYLES = [
    "reactor_core",
    "dual_turbine",
    "radar_intercept",
    "plasma_grid",
    "seismic_vault",
    "monolith_rack",
]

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


def chamfer_poly(x0, y0, x1, y1, cut):
    return [
        (x0 + cut, y0),
        (x1 - cut, y0),
        (x1, y0 + cut),
        (x1, y1 - cut),
        (x1 - cut, y1),
        (x0 + cut, y1),
        (x0, y1 - cut),
        (x0, y0 + cut),
    ]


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
    For any newly uploaded MP3, appends a track slot with:
      - clean auto-generated title
      - unique non-repeating visual_style & visual_seed
      - target mp4_file path inside assets/music_videos/
      - blank "inline_video_url": "" ready for user paste
    Returns (cfg, changed_bool).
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

    # Seed Track 01 from legacy music block if playlist is empty and theme.mp3 exists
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

    # Normalize existing entries and collect known MP3 paths & used visual styles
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

        if tr.get("visual_style") not in VISUAL_STYLES:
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

        used_styles.append(tr["visual_style"])

    # Scan assets/music/ for any newly uploaded .mp3 files
    discovered = []
    if os.path.isdir(music_dir):
        for fname in sorted(os.listdir(music_dir)):
            if fname.lower().endswith(".mp3"):
                rel = norm_path(os.path.join(music_dir, fname))
                if rel.lower() not in known_mp3s and fname.lower() not in known_mp3s:
                    discovered.append(rel)

    # Also check root for theme.mp3 if somehow not registered yet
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
        playlist.append(new_entry)
        changed = True
        print(
            f"[NEW TRACK DETECTED] {rel_mp3} -> slot '{tid}' "
            f"(style={style}, mp4={new_entry['mp4_file']}, inline_video_url='')"
        )

    cfg["playlist"] = playlist

    # Keep legacy music block synchronized with Track 01 for backward compatibility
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


def _build_steel_canvas(W, H, c_main, c_sec, c_dim, seed, glow_spots):
    """Shared ultra-detailed dark brushed gunmetal chassis used across all 6 archetypes."""
    import numpy as np
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:, :, 0] = 6.5
    arr[:, :, 1] = 7.5
    arr[:, :, 2] = 10.5

    # Horizontal brushed gunmetal streaks + fine micro-grit
    arr += rng.normal(0.0, 3.0, (H, 1, 1)).astype(np.float32)
    arr += rng.normal(0.0, 2.2, (H, W, 1)).astype(np.float32)

    # Ambient glowing hotspots tuned to the archetype
    for gx, gy, rx, ry, col, strength in glow_spots:
        d = np.sqrt(((xx - gx) / rx) ** 2 + ((yy - gy) / ry) ** 2)
        field = (np.clip(1.0 - d, 0.0, 1.0) ** 2.1) * strength
        for ch in range(3):
            arr[:, :, ch] += field * col[ch]

    # Subtle industrial CRT scanlines
    arr[0::3, :, :] *= 0.87

    # Deep cinema vignette
    vx = (xx - W * 0.5) / (W * 0.52)
    vy = (yy - H * 0.5) / (H * 0.55)
    vignette = np.clip(1.0 - 0.36 * (vx * vx + vy * vy), 0.50, 1.0)
    arr *= vignette[:, :, None]

    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(base)

    # Subtle tactical engineering grid
    for gx in range(28, W - 20, 36):
        draw.line([(gx, 24), (gx, H - 24)], fill=(14, 16, 22), width=1)
    for gy in range(32, H - 24, 36):
        draw.line([(20, gy), (W - 20, gy)], fill=(14, 16, 22), width=1)

    # Weathered metal surface scratches
    for _ in range(42):
        sx = int(rng.integers(24, W - 90))
        sy = int(rng.integers(20, H - 20))
        slen = int(rng.integers(22, 130))
        dy = int(rng.integers(-6, 7))
        shade = int(rng.integers(19, 42))
        draw.line([(sx, sy), (sx + slen, sy + dy)], fill=(shade, shade + 2, shade + 6), width=1)

    # Heavy chamfered outer & inner armor frame
    outer = chamfer_poly(8, 8, W - 9, H - 9, 20)
    inner = chamfer_poly(13, 13, W - 14, H - 14, 17)
    draw.line(outer + [outer[0]], fill=(54, 58, 74), width=2)
    draw.line(inner + [inner[0]], fill=c_dim, width=2)

    # Top & bottom hazard rail stripes
    for stripe_x in range(44, W - 56, 22):
        col_top = c_dim if (stripe_x < 106 or stripe_x > W - 120) else (24, 27, 36)
        draw.polygon(
            [(stripe_x, 14), (stripe_x + 10, 14), (stripe_x + 4, 21), (stripe_x - 6, 21)],
            fill=col_top,
        )
        draw.polygon(
            [(stripe_x, H - 21), (stripe_x + 10, H - 21), (stripe_x + 4, H - 14), (stripe_x - 6, H - 14)],
            fill=col_top,
        )

    # Corner machined hex bolts
    for bx, by in [(30, 34), (W - 31, 34), (30, H - 35), (W - 31, H - 35)]:
        draw.ellipse((bx - 6, by - 6, bx + 6, by + 6), fill=(16, 18, 25), outline=(66, 72, 88), width=1)
        draw.line([(bx - 3, by - 3), (bx + 3, by + 3)], fill=(96, 104, 122), width=1)

    return base, draw


def _draw_cyber_rabbit_emblem(draw, sn, cx, cy, scale, c_main):
    """Razor-sharp armored cyber-rabbit skull emblem (adult dark industrial geometry)."""

    def pt(dx, dy):
        return (cx + dx * scale, cy + dy * scale)

    ear_l = [pt(-21, -28), pt(-46, -98), pt(-28, -104), pt(-20, -84), pt(-15, -92), pt(-6, -35)]
    ear_r = [pt(6, -35), pt(20, -98), pt(40, -102), pt(48, -72), pt(30, -78), pt(21, -28)]
    skull = [
        pt(-42, -12),
        pt(-23, -34),
        pt(23, -34),
        pt(42, -12),
        pt(34, 26),
        pt(16, 52),
        pt(-16, 52),
        pt(-34, 26),
    ]
    jaw = [pt(-20, 26), pt(20, 26), pt(12, 46), pt(-12, 46)]

    draw.polygon(ear_l, fill=(13, 15, 22), outline=(92, 98, 118))
    draw.polygon(ear_r, fill=(13, 15, 22), outline=(92, 98, 118))
    draw.polygon(skull, fill=(16, 18, 26), outline=(108, 115, 138))
    draw.polygon(jaw, fill=(7, 8, 13), outline=(58, 62, 78))

    draw.line([pt(-34, -15), pt(0, -4), pt(34, -15)], fill=(72, 78, 96), width=2)
    for vx in (-10, 0, 10):
        draw.line([pt(vx, 30), pt(vx, 43)], fill=(88, 94, 114), width=2)
    draw.polygon([pt(-5, 14), pt(5, 14), pt(0, 22)], fill=c_main)

    sn.line(ear_l + [ear_l[0]], fill=c_main, width=2)
    sn.line(ear_r + [ear_r[0]], fill=c_main, width=2)
    sn.line(skull + [skull[0]], fill=c_main, width=2)

    eye_l = [pt(-29, -9), pt(-6, -1), pt(-10, 8), pt(-27, 2)]
    eye_r = [pt(29, -9), pt(6, -1), pt(10, 8), pt(27, 2)]
    return eye_l, eye_r


def build_style_backdrop(W, H, style, track, theme):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    c_main = hex_to_rgb(theme["video_main"])
    c_sec = hex_to_rgb(theme["secondary"])
    c_dim = hex_to_rgb(theme["video_dim"])

    title = clip(track.get("title", "RABBiT TRACK"), 30).upper()
    artist = clip(track.get("artist", "RABBiT PRODUCTIONS"), 22).upper()
    tid = str(track.get("id", "TRACK")).upper()
    seed = int(track.get("visual_seed", 777))

    bold_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    f_title = load_font(bold_paths, 31)
    f_sub = load_font(mono_paths, 13)
    f_tiny = load_font(mono_paths, 11)

    glow_map = {
        "reactor_core": [(166.0, 180.0, 190.0, 160.0, c_main, 0.17), (790.0, 240.0, 460.0, 140.0, c_main, 0.10)],
        "dual_turbine": [(142.0, 195.0, 170.0, 150.0, c_main, 0.15), (1138.0, 195.0, 170.0, 150.0, c_sec, 0.15), (640.0, 195.0, 380.0, 130.0, c_main, 0.09)],
        "radar_intercept": [(185.0, 188.0, 210.0, 170.0, c_sec, 0.16), (820.0, 195.0, 440.0, 145.0, c_main, 0.11)],
        "plasma_grid": [(640.0, 225.0, 620.0, 150.0, c_main, 0.16), (640.0, 120.0, 420.0, 110.0, c_sec, 0.09)],
        "seismic_vault": [(1088.0, 184.0, 210.0, 170.0, c_main, 0.18), (470.0, 195.0, 420.0, 150.0, c_sec, 0.10)],
        "monolith_rack": [(640.0, 210.0, 580.0, 155.0, c_main, 0.15), (260.0, 95.0, 240.0, 90.0, c_sec, 0.09)],
    }
    base, draw = _build_steel_canvas(W, H, c_main, c_sec, c_dim, seed, glow_map.get(style, glow_map["reactor_core"]))
    static_neon = Image.new("RGB", (W, H), (0, 0, 0))
    sn = ImageDraw.Draw(static_neon)
    meta = {"style": style}

    if style == "reactor_core":
        draw.line([(314, 42), (314, H - 42)], fill=(40, 44, 58), width=2)
        draw.line([(317, 52), (317, H - 52)], fill=c_dim, width=1)
        draw.ellipse((46, 60, 286, 300), fill=(5, 6, 9), outline=(44, 48, 62), width=2)
        draw.ellipse((54, 68, 278, 292), outline=c_dim, width=1)
        for deg in range(0, 360, 15):
            rad = math.radians(deg)
            r0 = 114 if deg % 45 == 0 else 117
            r1 = 123
            col = c_main if deg % 90 == 0 else (58, 62, 76)
            draw.line(
                [(166 + math.cos(rad) * r0, 180 + math.sin(rad) * r0), (166 + math.cos(rad) * r1, 180 + math.sin(rad) * r1)],
                fill=col,
                width=2 if deg % 90 == 0 else 1,
            )
        eye_l, eye_r = _draw_cyber_rabbit_emblem(draw, sn, 166, 180, 1.0, c_main)
        meta["eye_l"], meta["eye_r"] = eye_l, eye_r

        osc_poly = chamfer_poly(334, 114, 1252, 186, 10)
        spec_poly = chamfer_poly(334, 194, 1252, 304, 10)
        db_poly = chamfer_poly(1078, 60, 1252, 106, 8)
        for p in (osc_poly, spec_poly, db_poly):
            draw.polygon(p, fill=(3, 4, 7), outline=(52, 56, 72))
            draw.line(p + [p[0]], fill=(58, 62, 78), width=2)
        draw.line([(342, 150), (1244, 150)], fill=(18, 21, 30), width=1)
        draw.line([(342, 280), (1244, 280)], fill=(38, 42, 56), width=1)
        draw.rectangle((514, 314, 1252, 326), fill=(4, 5, 8), outline=(46, 50, 64), width=1)

        draw.text((336, 33), f"// {tid} :: {artist} :: REACTOR_CORE", font=f_sub, fill=(144, 152, 176))
        draw.text((1250, 33), "44.1KHZ // OVERDRIVE", font=f_sub, fill=(104, 112, 134), anchor="ra")
        draw.text((166, 309), "REACTOR // LIVE", font=f_tiny, fill=(122, 130, 154), anchor="ma")
        draw.text((339, 66), title, font=f_title, fill=c_main)
        draw.text((334, 64), title, font=f_title, fill=(244, 246, 255))
        sn.text((336, 65), title, font=f_title, fill=c_dim)

    elif style == "dual_turbine":
        # Left & right armored turbine pods + center mirrored butterfly spectrum bay
        for cx in (142, 1138):
            draw.ellipse((cx - 106, 94, cx + 106, 306), fill=(4, 5, 8), outline=(50, 54, 68), width=2)
            draw.ellipse((cx - 96, 104, cx + 96, 296), outline=c_dim, width=1)
            for deg in range(0, 360, 20):
                rad = math.radians(deg)
                draw.line(
                    [(cx + math.cos(rad) * 98, 200 + math.sin(rad) * 98), (cx + math.cos(rad) * 105, 200 + math.sin(rad) * 105)],
                    fill=c_sec if cx > 640 else c_main,
                    width=1,
                )
        bay = chamfer_poly(268, 108, 1012, 302, 12)
        draw.polygon(bay, fill=(3, 4, 7), outline=(54, 58, 74))
        draw.line(bay + [bay[0]], fill=(64, 70, 88), width=2)
        draw.line([(278, 205), (1002, 205)], fill=(42, 46, 62), width=1)
        sn.line([(278, 205), (1002, 205)], fill=c_dim, width=1)
        draw.rectangle((454, 314, 1012, 326), fill=(4, 5, 8), outline=(48, 52, 68), width=1)

        draw.text((640, 33), f"// {tid} :: {artist} :: DUAL_TURBINE", font=f_sub, fill=(144, 152, 176), anchor="ma")
        draw.text((643, 62), title, font=f_title, fill=c_main, anchor="ma")
        draw.text((640, 60), title, font=f_title, fill=(244, 246, 255), anchor="ma")
        sn.text((640, 61), title, font=f_title, fill=c_dim, anchor="ma")
        draw.text((142, 313), "L_TURBINE", font=f_tiny, fill=(120, 128, 152), anchor="ma")
        draw.text((1138, 313), "R_TURBINE", font=f_tiny, fill=(120, 128, 152), anchor="ma")

    elif style == "radar_intercept":
        # Left tactical sonar/radar scope + right triple-tier intercept analyzer
        draw.line([(348, 42), (348, H - 42)], fill=(40, 44, 58), width=2)
        cx, cy = 182, 186
        draw.ellipse((cx - 122, cy - 122, cx + 122, cy + 122), fill=(3, 5, 8), outline=(52, 58, 74), width=2)
        for r in (40, 80, 114):
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(22, 36, 44), width=1)
        draw.line([(cx - 120, cy), (cx + 120, cy)], fill=(24, 38, 46), width=1)
        draw.line([(cx, cy - 120), (cx, cy + 120)], fill=(24, 38, 46), width=1)
        sn.ellipse((cx - 122, cy - 122, cx + 122, cy + 122), outline=c_sec, width=2)

        top_bay = chamfer_poly(368, 112, 1252, 198, 10)
        bot_bay = chamfer_poly(368, 206, 1252, 304, 10)
        for p in (top_bay, bot_bay):
            draw.polygon(p, fill=(3, 4, 7), outline=(52, 58, 74))
            draw.line(p + [p[0]], fill=(60, 66, 84), width=2)
        draw.line([(378, 155), (1242, 155)], fill=(20, 26, 36), width=1)
        draw.rectangle((554, 314, 1252, 326), fill=(4, 5, 8), outline=(48, 52, 68), width=1)

        draw.text((370, 33), f"// {tid} :: {artist} :: RADAR_INTERCEPT", font=f_sub, fill=(144, 152, 176))
        draw.text((1250, 33), "LOCK_ON // ENCRYPTED", font=f_sub, fill=(104, 112, 134), anchor="ra")
        draw.text((373, 66), title, font=f_title, fill=c_sec)
        draw.text((368, 64), title, font=f_title, fill=(244, 246, 255))
        sn.text((370, 65), title, font=f_title, fill=c_dim)
        draw.text((182, 314), "RADAR // LOCKED", font=f_tiny, fill=(120, 128, 152), anchor="ma")

    elif style == "plasma_grid":
        # Wide subterranean blast-door chamber with perspective neon floor grid & jaw equalizer
        chamber = chamfer_poly(34, 106, 1246, 304, 14)
        draw.polygon(chamber, fill=(3, 4, 7), outline=(54, 58, 74))
        draw.line(chamber + [chamber[0]], fill=(64, 70, 88), width=2)
        # Perspective horizon lines on floor
        hy = 205
        draw.line([(42, hy), (1238, hy)], fill=c_dim, width=2)
        sn.line([(42, hy), (1238, hy)], fill=c_main, width=1)
        for k in range(-9, 10):
            x_top = 640 + k * 42
            x_bot = 640 + k * 115
            draw.line([(x_top, hy), (x_bot, 302)], fill=(22, 24, 34), width=1)
        for ry in (220, 240, 266, 294):
            draw.line([(42, ry), (1238, ry)], fill=(20, 22, 32), width=1)

        draw.rectangle((230, 314, 1246, 326), fill=(4, 5, 8), outline=(48, 52, 68), width=1)
        draw.text((36, 33), f"// {tid} :: {artist} :: PLASMA_GRID", font=f_sub, fill=(144, 152, 176))
        draw.text((1244, 33), "GRID_SYNC // 8K_SHADER", font=f_sub, fill=(104, 112, 134), anchor="ra")
        draw.text((39, 64), title, font=f_title, fill=c_main)
        draw.text((34, 62), title, font=f_title, fill=(244, 246, 255))
        sn.text((36, 63), title, font=f_title, fill=c_dim)

    elif style == "seismic_vault":
        # Left 3-band seismic oscilloscope stack + right radial burst cyber-rabbit core
        draw.line([(920, 42), (920, H - 42)], fill=(40, 44, 58), width=2)
        cx, cy = 1096, 184
        draw.ellipse((cx - 122, cy - 122, cx + 122, cy + 122), fill=(4, 5, 8), outline=(50, 54, 68), width=2)
        draw.ellipse((cx - 112, cy - 112, cx + 112, cy + 112), outline=c_dim, width=1)
        eye_l, eye_r = _draw_cyber_rabbit_emblem(draw, sn, cx, cy, 0.72, c_main)
        meta["eye_l"], meta["eye_r"] = eye_l, eye_r

        band_labels = [("CH_01 // SUB_BASS", 112, 168), ("CH_02 // MID_CORE", 176, 234), ("CH_03 // HI_TREBLE", 242, 302)]
        for lbl, y0, y1 in band_labels:
            p = chamfer_poly(34, y0, 902, y1, 8)
            draw.polygon(p, fill=(3, 4, 7), outline=(48, 52, 68))
            draw.line(p + [p[0]], fill=(56, 60, 78), width=2)
            mid_y = (y0 + y1) // 2
            draw.line([(44, mid_y), (892, mid_y)], fill=(18, 22, 30), width=1)
            draw.text((46, y0 + 5), lbl, font=f_tiny, fill=(104, 114, 138))

        draw.rectangle((226, 314, 902, 326), fill=(4, 5, 8), outline=(48, 52, 68), width=1)
        draw.text((36, 33), f"// {tid} :: {artist} :: SEISMIC_VAULT", font=f_sub, fill=(144, 152, 176))
        draw.text((900, 33), "TRI_BAND // ISOLATED", font=f_sub, fill=(104, 112, 134), anchor="ra")
        draw.text((39, 64), title, font=f_title, fill=c_main)
        draw.text((34, 62), title, font=f_title, fill=(244, 246, 255))
        sn.text((36, 63), title, font=f_title, fill=c_dim)
        draw.text((1096, 313), "RADIAL // CORE", font=f_tiny, fill=(120, 128, 152), anchor="ma")

    else:
        # monolith_rack: 19-inch armored server-rack VU wall + dual header dB gauges
        rack = chamfer_poly(34, 116, 1246, 302, 10)
        draw.polygon(rack, fill=(3, 4, 6), outline=(54, 58, 74))
        draw.line(rack + [rack[0]], fill=(64, 70, 88), width=2)
        # Rack mounting ears & screw holes
        for rx in (44, 1236):
            for ry in (136, 174, 246, 284):
                draw.ellipse((rx - 4, ry - 4, rx + 4, ry + 4), fill=(22, 25, 34), outline=(72, 78, 96), width=1)
        # Twin upper meter recesses
        for gx0, gx1 in ((930, 1084), (1094, 1246)):
            p = chamfer_poly(gx0, 56, gx1, 106, 7)
            draw.polygon(p, fill=(4, 5, 8), outline=(52, 56, 72))
            draw.line(p + [p[0]], fill=c_dim, width=2)

        draw.rectangle((230, 314, 1246, 326), fill=(4, 5, 8), outline=(48, 52, 68), width=1)
        draw.text((36, 33), f"// {tid} :: {artist} :: MONOLITH_RACK", font=f_sub, fill=(144, 152, 176))
        draw.text((1244, 33), "32_CH_MATRIX // RACK_UNIT", font=f_sub, fill=(104, 112, 134), anchor="ra")
        draw.text((39, 64), title, font=f_title, fill=c_main)
        draw.text((34, 62), title, font=f_title, fill=(244, 246, 255))
        sn.text((36, 63), title, font=f_title, fill=c_dim)

    s_glow = (
        static_neon.resize((320, 90), getattr(Image, "Resampling", Image).BILINEAR)
        .filter(ImageFilter.GaussianBlur(radius=4))
        .resize((W, H), getattr(Image, "Resampling", Image).BILINEAR)
    )
    base = ImageChops.add(base, s_glow)
    base = ImageChops.add(base, static_neon)
    return base, meta


def draw_style_frame(
    nd,
    style,
    meta,
    i,
    n_frames,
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
    f_hud,
    f_db,
    total_str,
):
    """Draws the live beat-reactive neon overlay for the selected archetype."""
    import numpy as np

    n_bands = len(smooth)
    bass = float(np.mean(smooth[0:5]))
    mids = float(np.mean(smooth[10:24]))
    highs = float(np.mean(smooth[28:]))
    db_val = max(-48.0, min(0.0, 20.0 * math.log10(frame_rms[i] + 1e-6) + 6.0))
    cur_sec = i / float(fps)
    cm, cs = divmod(cur_sec, 60.0)
    time_txt = f"{int(cm):02d}:{cs:04.1f} / {total_str}"
    prog = i / float(max(1, n_frames - 1))

    center_s = int((i / float(fps)) * sr)
    w_start = max(0, center_s - 256)
    w_chunk = samples[w_start : w_start + 512]
    if len(w_chunk) < 512:
        w_chunk = np.pad(w_chunk, (0, 512 - len(w_chunk)))
    w_sub = w_chunk[::4]
    amp_norm = max(0.06, float(np.max(np.abs(w_sub))))
    gain_unit = min(1.0, frame_rms[i] * 5.2)

    if style == "reactor_core":
        rot1 = (i * 2.4) % 360
        rot2 = (-i * 1.7) % 360
        ring_w = 4 if bass > 0.58 else 2
        nd.arc((56, 70, 276, 290), start=rot1, end=rot1 + 78, fill=c_main, width=ring_w)
        nd.arc((56, 70, 276, 290), start=rot1 + 180, end=rot1 + 258, fill=c_main, width=ring_w)
        nd.arc((68, 82, 264, 278), start=rot2, end=rot2 + 54, fill=c_acc, width=2)
        nd.arc((68, 82, 264, 278), start=rot2 + 180, end=rot2 + 234, fill=c_acc, width=2)

        eye_col = (255, 255, 255) if bass > 0.52 else c_hot
        nd.polygon(meta["eye_l"], fill=eye_col, outline=c_main)
        nd.polygon(meta["eye_r"], fill=eye_col, outline=c_main)
        if bass > 0.62:
            nd.line([(126, 179), (206, 179)], fill=c_main, width=2)

        pts = []
        for idx_p in range(128):
            px = 344 + idx_p * 7.05
            py = max(120.0, min(180.0, 150.0 - (float(w_sub[idx_p]) / amp_norm) * gain_unit * 26.0))
            pts.append((px, py))
        nd.line(pts, fill=c_main, width=3)
        nd.line(pts, fill=c_hot, width=1)

        for b in range(n_bands):
            bx = 353 + b * 20
            lvl = float(smooth[b])
            bh = max(4, int(lvl * 76))
            y_top = 278 - bh
            nd.rectangle((bx, y_top, bx + 13, 278), fill=c_main)
            if lvl > 0.55:
                hot_h = max(4, int((lvl - 0.45) * 42))
                nd.rectangle((bx + 2, y_top, bx + 11, min(278, y_top + hot_h)), fill=c_hot)
            pk_y = max(200, 278 - int(float(peaks[b]) * 76))
            nd.rectangle((bx, pk_y - 2, bx + 13, pk_y), fill=(255, 255, 255))
            nd.rectangle((bx, 282, bx + 13, min(300, 282 + max(2, int(bh * 0.24)))), fill=c_dim)
            if lvl > 0.78 and prng.random() < 0.14 and len(sparks) < 36:
                sparks.append([float(bx + 6), float(y_top - 2), prng.uniform(-1.6, 1.6), prng.uniform(-4.2, -1.6), prng.randint(8, 16)])

        for slit_y in range(204, 278, 6):
            nd.line([(342, slit_y), (1244, slit_y)], fill=(0, 0, 0), width=2)

        nd.text((1242, 65), f"{db_val:+.1f} dB", font=f_db, fill=c_hot if db_val > -4.0 else c_main, anchor="ra")
        m_fill = int(max(0.0, min(1.0, (db_val + 42.0) / 42.0)) * 156)
        if m_fill > 2:
            nd.rectangle((1088, 90, 1088 + m_fill, 98), fill=c_main)
            if m_fill > 125:
                nd.rectangle((1088 + 125, 90, 1088 + m_fill, 98), fill=(255, 255, 255))

        nd.text((336, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 516 + max(6, int(prog * 734))
        nd.rectangle((516, 316, px_end, 324), fill=c_main)
        nd.rectangle((max(516, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    elif style == "dual_turbine":
        # Twin counter-spinning plasma turbines flanking mirrored butterfly spectrum
        rot_l = (i * 3.1) % 360
        rot_r = (-i * 3.1) % 360
        for cx, rot, col in ((142, rot_l, c_main), (1138, rot_r, c_sec)):
            rw = 4 if bass > 0.56 else 2
            for seg in range(0, 360, 90):
                nd.arc((cx - 90, 110, cx + 90, 290), start=rot + seg, end=rot + seg + 50, fill=col, width=rw)
            # Dynamic inner bass shock ring
            br = int(28 + bass * 44)
            nd.ellipse((cx - br, 200 - br, cx + br, 200 + br), outline=c_hot if bass > 0.6 else col, width=2)
            # Turbine blades
            for k in range(6):
                ang = math.radians(rot * 1.4 + k * 60)
                nd.line(
                    [(cx + math.cos(ang) * 18, 200 + math.sin(ang) * 18), (cx + math.cos(ang) * 76, 200 + math.sin(ang) * 76)],
                    fill=col,
                    width=2,
                )
            nd.ellipse((cx - 12, 188, cx + 12, 212), fill=c_hot if bass > 0.55 else col)

        # Center 40-band mirrored butterfly equalizer
        n_use = min(40, n_bands)
        for b in range(n_use):
            bx = 286 + b * 18
            lvl = float(smooth[b])
            bh = max(3, int(lvl * 86))
            col_b = c_main if b < n_use // 2 else c_sec
            nd.rectangle((bx, 205 - bh, bx + 12, 204), fill=col_b)
            nd.rectangle((bx, 207, bx + 12, 207 + int(bh * 0.85)), fill=c_dim)
            if lvl > 0.56:
                hh = max(4, int((lvl - 0.45) * 44))
                nd.rectangle((bx + 2, 205 - bh, bx + 10, min(204, 205 - bh + hh)), fill=c_hot)
            pk_y = max(116, 205 - int(float(peaks[b]) * 86))
            nd.rectangle((bx, pk_y - 2, bx + 12, pk_y), fill=(255, 255, 255))
            if lvl > 0.78 and prng.random() < 0.12 and len(sparks) < 34:
                sparks.append([float(bx + 6), float(205 - bh), prng.uniform(-1.5, 1.5), prng.uniform(-3.8, -1.5), prng.randint(8, 15)])

        for slit_y in range(118, 294, 7):
            nd.line([(278, slit_y), (1002, slit_y)], fill=(0, 0, 0), width=2)

        nd.text((270, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 456 + max(6, int(prog * 554))
        nd.rectangle((456, 316, px_end, 324), fill=c_main)
        nd.rectangle((max(456, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    elif style == "radar_intercept":
        # Left sweeping tactical sonar radar with frequency target blips
        cx, cy = 182, 186
        sweep_deg = (i * 4.5) % 360
        sweep_rad = math.radians(sweep_deg)
        for trail in range(6):
            tr_rad = math.radians(sweep_deg - trail * 4.5)
            col_t = c_hot if trail == 0 else (c_sec if trail < 3 else c_dim)
            nd.line([(cx, cy), (cx + math.cos(tr_rad) * 116, cy + math.sin(tr_rad) * 116)], fill=col_t, width=3 if trail == 0 else 1)

        # Frequency lock-on blips around radar
        for b in range(0, n_bands, 3):
            lvl = float(smooth[b])
            if lvl > 0.38:
                ang = math.radians((b * 29 + i * 0.8) % 360)
                dist = 24 + lvl * 84
                bx = cx + math.cos(ang) * dist
                by = cy + math.sin(ang) * dist
                sz = 4 if lvl > 0.7 else 2
                nd.rectangle((bx - sz, by - sz, bx + sz, by + sz), fill=(255, 255, 255) if lvl > 0.72 else c_main)

        pulse_r = int(20 + ((i * 5) % 94))
        nd.ellipse((cx - pulse_r, cy - pulse_r, cx + pulse_r, cy + pulse_r), outline=c_dim, width=1)

        # Right upper dual-trace oscilloscope
        pts_a, pts_b = [], []
        for idx_p in range(128):
            px = 378 + idx_p * 6.80
            val = (float(w_sub[idx_p]) / amp_norm) * gain_unit * 34.0
            pts_a.append((px, max(118.0, min(192.0, 155.0 - val))))
            pts_b.append((px, max(118.0, min(192.0, 155.0 + val * 0.55))))
        nd.line(pts_b, fill=c_sec, width=2)
        nd.line(pts_a, fill=c_main, width=3)
        nd.line(pts_a, fill=c_hot, width=1)

        # Right lower 42-band intercept columns
        for b in range(min(42, n_bands)):
            bx = 384 + b * 20
            lvl = float(smooth[b])
            bh = max(4, int(lvl * 80))
            y_top = 296 - bh
            nd.rectangle((bx, y_top, bx + 13, 296), fill=c_sec if b % 4 == 0 else c_main)
            pk_y = max(212, 296 - int(float(peaks[b]) * 80))
            nd.rectangle((bx, pk_y - 2, bx + 13, pk_y), fill=(255, 255, 255))

        for slit_y in range(214, 296, 6):
            nd.line([(378, slit_y), (1242, slit_y)], fill=(0, 0, 0), width=2)

        nd.text((1242, 64), f"{db_val:+.1f} dB", font=f_db, fill=c_hot if db_val > -4.0 else c_sec, anchor="ra")
        nd.text((370, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 556 + max(6, int(prog * 694))
        nd.rectangle((556, 316, px_end, 324), fill=c_sec)
        nd.rectangle((max(556, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    elif style == "plasma_grid":
        # Animated scrolling neon perspective floor + interlocking jaw spectrum + center lightning waveform
        scroll = (i * 0.08) % 1.0
        for row_k in range(5):
            t = ((row_k + scroll) / 5.0) ** 1.6
            ry = int(206 + t * 94)
            nd.line([(44, ry), (1236, ry)], fill=c_main if row_k >= 3 else c_dim, width=2 if bass > 0.6 else 1)

        # 44-band jaw equalizer (top fangs hanging down + bottom towers rising up)
        for b in range(n_bands):
            bx = 62 + b * 26
            lvl = float(smooth[b])
            bh = max(4, int(lvl * 78))
            # Upper hanging fang
            nd.rectangle((bx, 114, bx + 16, 114 + int(bh * 0.72)), fill=c_sec if b % 3 == 0 else c_dim)
            nd.rectangle((bx, 114 + int(bh * 0.72), bx + 16, 116 + int(bh * 0.72)), fill=c_hot)
            # Lower tower rising from horizon
            y_top = 205 - bh
            nd.rectangle((bx, y_top, bx + 16, 205), fill=c_main)
            if lvl > 0.58:
                nd.rectangle((bx + 3, y_top, bx + 13, min(205, y_top + 18)), fill=c_hot)
            pk_y = max(116, 205 - int(float(peaks[b]) * 78))
            nd.rectangle((bx, pk_y - 2, bx + 16, pk_y), fill=(255, 255, 255))

        # High-voltage center horizon waveform
        pts = []
        for idx_p in range(128):
            px = 46 + idx_p * 9.35
            py = max(140.0, min(270.0, 205.0 - (float(w_sub[idx_p]) / amp_norm) * gain_unit * 38.0))
            pts.append((px, py))
        nd.line(pts, fill=c_sec, width=3)
        nd.line(pts, fill=(255, 255, 255), width=1)

        nd.text((1242, 64), f"{db_val:+.1f} dB", font=f_db, fill=c_hot if db_val > -4.0 else c_main, anchor="ra")
        nd.text((36, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 232 + max(6, int(prog * 1012))
        nd.rectangle((232, 316, px_end, 324), fill=c_main)
        nd.rectangle((max(232, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    elif style == "seismic_vault":
        # Left 3 isolated frequency channel seismic traces + right 44-spoke radial core around cyber-rabbit
        channels = [
            (140.0, bass, c_main, 1.0, 0),
            (205.0, mids, c_sec, 1.8, 3),
            (272.0, highs, c_acc, 2.9, 6),
        ]
        for cy_ch, lvl_ch, col_ch, freq_mul, phase_off in channels:
            pts = []
            for idx_p in range(110):
                px = 48 + idx_p * 7.68
                raw_v = float(w_sub[min(127, idx_p)]) / amp_norm
                mod = math.sin(idx_p * 0.24 * freq_mul + i * 0.45 + phase_off)
                amp = (raw_v * 0.62 + mod * 0.38) * (6.0 + lvl_ch * 19.0)
                pts.append((px, max(cy_ch - 22.0, min(cy_ch + 22.0, cy_ch - amp))))
            nd.line(pts, fill=col_ch, width=3)
            nd.line(pts, fill=c_hot, width=1)

        # Right radial 44-spoke burst around armored cyber-rabbit emblem
        cx, cy = 1096, 184
        for b in range(n_bands):
            ang = math.radians((b / float(n_bands)) * 360.0 + i * 1.1)
            r0 = 66
            r1 = 68 + float(smooth[b]) * 48.0
            x0, y0 = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0
            x1, y1 = cx + math.cos(ang) * r1, cy + math.sin(ang) * r1
            nd.line([(x0, y0), (x1, y1)], fill=c_hot if smooth[b] > 0.68 else c_main, width=3)

        eye_col = (255, 255, 255) if bass > 0.52 else c_hot
        nd.polygon(meta["eye_l"], fill=eye_col, outline=c_main)
        nd.polygon(meta["eye_r"], fill=eye_col, outline=c_main)

        nd.text((898, 64), f"{db_val:+.1f} dB", font=f_db, fill=c_hot if db_val > -4.0 else c_main, anchor="ra")
        nd.text((36, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 228 + max(6, int(prog * 672))
        nd.rectangle((228, 316, px_end, 324), fill=c_main)
        nd.rectangle((max(228, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    else:
        # monolith_rack: 32 thick segmented industrial LED rack columns + twin top dB meters
        cols = 32
        for b in range(cols):
            src_b = min(n_bands - 1, int(b * (n_bands / float(cols))))
            lvl = float(smooth[src_b])
            pk = float(peaks[src_b])
            bx = 68 + b * 36
            n_segs = 18
            lit = max(1, int(round(lvl * n_segs)))
            pk_seg = max(1, min(n_segs, int(round(pk * n_segs))))
            for s in range(lit):
                sy1 = 290 - s * 9
                sy0 = sy1 - 6
                if s >= 14:
                    col_s = c_hot
                elif s >= 10:
                    col_s = c_sec
                else:
                    col_s = c_main
                nd.rectangle((bx, sy0, bx + 26, sy1), fill=col_s)
            py1 = 290 - (pk_seg - 1) * 9
            nd.rectangle((bx, py1 - 6, bx + 26, py1 - 3), fill=(255, 255, 255))

        # Twin upper gauges (BASS DRIVE & MASTER dB)
        nd.text((1076, 62), f"SUB {int(bass * 100):02d}%", font=f_hud, fill=c_sec, anchor="ra")
        b_fill = int(max(0.0, min(1.0, bass)) * 136)
        if b_fill > 2:
            nd.rectangle((940, 86, 940 + b_fill, 95), fill=c_sec)

        nd.text((1238, 62), f"{db_val:+.1f} dB", font=f_hud, fill=c_hot if db_val > -4.0 else c_main, anchor="ra")
        m_fill = int(max(0.0, min(1.0, (db_val + 42.0) / 42.0)) * 136)
        if m_fill > 2:
            nd.rectangle((1102, 86, 1102 + m_fill, 95), fill=c_main)

        nd.text((36, 311), time_txt, font=f_hud, fill=c_hot)
        px_end = 232 + max(6, int(prog * 1012))
        nd.rectangle((232, 316, px_end, 324), fill=c_main)
        nd.rectangle((max(232, px_end - 8), 315, px_end, 325), fill=(255, 255, 255))

    # Update floating metallic plasma sparks (shared across archetypes that emit them)
    next_sparks = []
    for sp in sparks:
        sp[0] += sp[2]
        sp[1] += sp[3]
        sp[3] += 0.24
        sp[4] -= 1
        if sp[4] > 0 and 40 < sp[0] < 1245 and 100 < sp[1] < 296:
            col_s = (255, 255, 255) if sp[4] > 6 else c_main
            nd.rectangle((sp[0] - 1, sp[1] - 1, sp[0] + 1, sp[1] + 1), fill=col_s)
            next_sparks.append(sp)
    sparks[:] = next_sparks


def render_single_track_video(track, theme):
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    mp3_path = track.get("mp3_file", "")
    out_path = track.get("mp4_file", "")
    style = track.get("visual_style", "reactor_core")
    seed = int(track.get("visual_seed", 1337))

    if not mp3_path or not os.path.isfile(mp3_path):
        print(f"Skipping {track.get('id')}: MP3 missing ({mp3_path})")
        return False

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    W, H = 1280, 360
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

    # Keep every rendered MP4 safely under GitHub's 10MB issue attachment cap
    audio_kbps = 112
    target_mb = 8.2
    video_kbps = int(max(150, min(900, (target_mb * 8192.0 / duration) - audio_kbps)))
    maxrate_kbps = int(video_kbps * 1.35)
    bufsize_kbps = int(video_kbps * 2.5)
    print(
        f"Rendering [{track.get('id')}] style={style} ({duration:.1f}s) -> "
        f"{out_path} ({video_kbps}k video + {audio_kbps}k audio)"
    )

    base_img, meta = build_style_backdrop(W, H, style, track, theme)
    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    f_hud = load_font(mono_paths, 14)
    f_db = load_font(mono_paths, 16)
    resample_bilinear = getattr(Image, "Resampling", Image).BILINEAR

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
            "medium",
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
    prev_bass = 0.0
    total_m, total_s = divmod(duration, 60.0)
    total_str = f"{int(total_m):02d}:{total_s:04.1f}"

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

        bass = float(np.mean(smooth[0:5]))
        bass_jump = bass - prev_bass
        prev_bass = bass

        neon = Image.new("RGB", (W, H), (0, 0, 0))
        nd = ImageDraw.Draw(neon)

        draw_style_frame(
            nd,
            style,
            meta,
            i,
            n_frames,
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
            f_hud,
            f_db,
            total_str,
        )

        glow_wide = (
            neon.resize((320, 90), resample_bilinear)
            .filter(ImageFilter.GaussianBlur(radius=4))
            .resize((W, H), resample_bilinear)
        )
        glow_tight = (
            neon.resize((640, 180), resample_bilinear)
            .filter(ImageFilter.GaussianBlur(radius=2))
            .resize((W, H), resample_bilinear)
        )

        frame = ImageChops.add(base_img, glow_wide)
        frame = ImageChops.add(frame, glow_tight)
        frame = ImageChops.add(frame, neon)

        # Beat-synced hard industrial glitch tear on heavy bass drops
        if bass_jump > 0.14 and bass > 0.62:
            for _ in range(2):
                gy = prng.randint(52, H - 72)
                gh = prng.randint(10, 20)
                shift = prng.choice([-16, -12, 12, 16])
                strip = frame.crop((0, gy, W, gy + gh))
                frame.paste(strip, (shift, gy))

        enc.stdin.write(frame.tobytes())

    enc.stdin.close()
    rc = enc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed for {out_path} (exit {rc})")
    size_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    print(f"Rendered {out_path} ({size_mb:.2f} MB, {n_frames} frames, style={style})")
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


def render_new_or_changed_tracks(
    cfg_path="profile_config.json",
    hashes_path="assets/music_hashes.json",
    themes_dict=None,
    force_all=False,
):
    """
    Syncs assets/music/ -> profile_config.json and renders MP4s ONLY for:
      - brand new MP3 tracks (mp4 doesn't exist yet)
      - tracks whose MP3 file, title, style, or active theme changed
    Skips already-rendered tracks that already have an inline_video_url when only
    adding a new song (unless --force-all is passed or the MP3 itself changed).
    """
    themes = themes_dict or DEFAULT_THEMES
    cfg, _ = sync_playlist_config(cfg_path)
    active_key, theme = _load_active_theme(cfg, themes)

    hashes = {}
    if os.path.isfile(hashes_path):
        try:
            with open(hashes_path, "r", encoding="utf-8") as f:
                hashes = json.load(f)
        except Exception:
            hashes = {}

    rendered = []
    for tr in cfg.get("playlist", []):
        tid = tr.get("id", "track")
        mp3_path = tr.get("mp3_file", "")
        mp4_path = tr.get("mp4_file", "")
        if not mp3_path or not os.path.isfile(mp3_path):
            continue

        mp3_hash = file_sha256(mp3_path)
        sig = (
            f"{ENGINE_VERSION}|{mp3_hash}|{active_key}|"
            f"{tr.get('visual_style')}|{tr.get('visual_seed')}|"
            f"{tr.get('title')}|{tr.get('artist')}"
        )
        sig_hash = hashlib.sha256(sig.encode("utf-8")).hexdigest()
        prev_record = hashes.get(tid) or {}

        # Avoid pointless re-renders of tracks already hosted on GitHub unless MP3 changed or forced
        has_hosted_link = bool((tr.get("inline_video_url") or "").strip())
        mp3_unchanged = prev_record.get("mp3_hash") == mp3_hash
        mp4_exists = os.path.isfile(mp4_path)

        needs_render = force_all or (not mp4_exists) or (not mp3_unchanged)
        if not has_hosted_link and prev_record.get("sig_hash") != sig_hash:
            needs_render = True

        if needs_render:
            ok = render_single_track_video(tr, theme)
            if ok:
                hashes[tid] = {
                    "mp3_file": mp3_path,
                    "mp4_file": mp4_path,
                    "mp3_hash": mp3_hash,
                    "sig_hash": sig_hash,
                    "visual_style": tr.get("visual_style"),
                }
                rendered.append(mp4_path)
        else:
            print(f"Up-to-date [{tid}] ({tr.get('visual_style')}) — skipping render.")

    os.makedirs(os.path.dirname(hashes_path) or ".", exist_ok=True)
    with open(hashes_path, "w", encoding="utf-8") as f:
        json.dump(hashes, f, indent=2)
        f.write("\n")

    return rendered


if __name__ == "__main__":
    if "--sync-only" in sys.argv:
        sync_playlist_config()
    elif "--force-all" in sys.argv:
        render_new_or_changed_tracks(force_all=True)
    else:
        render_new_or_changed_tracks(force_all=False)
