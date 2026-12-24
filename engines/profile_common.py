"""RABBiT PRODUCTIONS — Shared Theme Palette, Asset Lookup & Neon Glow Helpers."""

import base64
import html
import io
import os
import re

THEMES = {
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

CANVAS_BG = "#09090f"


def esc(text):
    return html.escape(str(text), quote=True)


def clip(text, max_len):
    s = str(text)
    return s if len(s) <= max_len else s[: max_len - 3].rstrip() + "..."


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def wrap_lines(text, width, max_lines=3):
    words = str(text).split()
    lines = []
    cur = ""
    for w in words:
        test = f"{cur} {w}".strip()
        if len(test) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
        if len(lines) == max_lines:
            break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    while len(lines) < max_lines:
        lines.append("")
    return lines


def _has_word(hay, keywords):
    """Word-boundary matcher so 'modular' never matches 'mod' and 'JavaScript' never matches 'script'."""
    for kw in keywords:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", hay):
            return True
    return False


def get_playlist(cfg):
    pl = cfg.get("playlist")
    if isinstance(pl, list) and pl:
        return pl
    music = cfg.get("music", {})
    mp3 = music.get("mp3_file", "theme.mp3")
    url = (music.get("inline_video_url") or "").strip()
    if os.path.isfile(mp3) or url:
        return [
            {
                "id": "track_01",
                "title": music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"),
                "artist": music.get("artist", cfg.get("brand_name", "RABBiT PRODUCTIONS")),
                "mp3_file": mp3,
                "mp4_file": "assets/profile_track.mp4",
                "visual_style": "reactor_core",
                "visual_seed": 1337,
                "inline_video_url": url,
            }
        ]
    return []


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


ASSET_SEARCH_DIRS = (
    "assets/source/cards",
    "assets/source/branding",
    "assets/source/header",
    "assets/source/hud",
    "assets/source/player",
    "assets/source/misc",
    "assets",
    ".",
)


def find_asset_file(filename):
    if not filename:
        return None
    if os.path.isfile(filename):
        return filename
    for folder in ASSET_SEARCH_DIRS:
        direct = os.path.join(folder, os.path.basename(filename)) if folder != "." else os.path.basename(filename)
        if os.path.isfile(direct):
            return direct

    target_low = os.path.basename(filename).lower()
    target_stem = os.path.splitext(target_low)[0]
    target_norm = _norm_key(target_low)

    for folder in ASSET_SEARCH_DIRS:
        if not os.path.isdir(folder):
            continue
        entries = sorted(os.listdir(folder))
        for fname in entries:
            full = os.path.join(folder, fname)
            if not os.path.isfile(full):
                continue
            if fname.lower() == target_low:
                return full
        for fname in entries:
            full = os.path.join(folder, fname)
            if not os.path.isfile(full):
                continue
            stem, ext = os.path.splitext(fname.lower())
            if ext in (".jpg", ".jpeg", ".png", ".webp", "") and (
                stem == target_stem or _norm_key(fname) == target_norm
            ):
                if ext == "" and fname.lower() in ("readme", "license"):
                    continue
                return full
    return None


def extract_neon_glow_b64(base_rgb, out_size, blur_radius=3.0):
    """
    Shared NumPy pixel-level neon energy extractor for 2K cyber-industrial HUD plates.
    Returns a base64-encoded transparent PNG glow overlay, or None if NumPy/Pillow unavailable.
    """
    try:
        import numpy as np
        from PIL import Image, ImageFilter
    except ImportError:
        return None

    try:
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
        arr = np.array(base_rgb, dtype=np.float32)
        h2, w2, _ = arr.shape
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        cmax = np.maximum(np.maximum(r, g), b)
        cmin = np.minimum(np.minimum(r, g), b)
        chroma = cmax - cmin
        neon_mask = np.clip((chroma - 42.0) / 85.0, 0.0, 1.0) * np.clip(
            (cmax - 75.0) / 110.0, 0.0, 1.0
        )
        glow_rgba = np.zeros((h2, w2, 4), dtype=np.uint8)
        glow_rgba[:, :, 0] = np.clip(r * 1.18, 0, 255).astype(np.uint8)
        glow_rgba[:, :, 1] = np.clip(g * 1.18, 0, 255).astype(np.uint8)
        glow_rgba[:, :, 2] = np.clip(b * 1.18, 0, 255).astype(np.uint8)
        glow_rgba[:, :, 3] = np.clip(neon_mask * 235.0, 0, 255).astype(np.uint8)
        glow_img = Image.fromarray(glow_rgba, mode="RGBA").filter(
            ImageFilter.GaussianBlur(radius=blur_radius)
        )
        glow_img = glow_img.resize(out_size, resample=resample)
        buf_glow = io.BytesIO()
        glow_img.save(buf_glow, format="PNG", optimize=True)
        return base64.b64encode(buf_glow.getvalue()).decode("ascii")
    except Exception:
        return None
