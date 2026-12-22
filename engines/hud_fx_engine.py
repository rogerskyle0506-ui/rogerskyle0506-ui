"""
RABBiT PRODUCTIONS — Living 2K HUD & Button Shader Engine (v12)
Brings the 7 custom dark-industrial HUD banners and color switcher buttons to life
using NumPy pixel-level neon energy extraction, seamless grid-cloned dynamic status
updates, and artwork-locked SVG plasma/laser/thruster animations.

Supported assets (auto-detected in assets/ or repo root):
  - NeonControlBanner.jpg  (4:1 -> 800x200)
  - GrungePink.jpg         (3:1 -> 400x134)
  - CyberCyan.jpg          (3:1 -> 400x134)
  - ToxicGreen.jpg         (3:1 -> 400x134)
  - OverdriveRed.jpg       (3:1 -> 400x134)
  - DJDeckBanner.jpg       (4:1 -> 800x200)
  - FlagshipBanner.jpg     (4:1 -> 800x200)
"""

import base64
import html
import io
import os

CANVAS_BG = "#09090f"
CANVAS_RGB = (9.0, 9.0, 15.0)

BUTTON_ASSET_MAP = {
    "grunge-pink": "GrungePink.jpg",
    "cyber-cyan": "CyberCyan.jpg",
    "toxic-green": "ToxicGreen.jpg",
    "overdrive-red": "OverdriveRed.jpg",
}

# Exact orb centers measured on the 400x134 button coordinate grid
BUTTON_ORB_COORDS = {
    "grunge-pink": (52.7, 67.1),
    "cyber-cyan": (53.6, 66.9),
    "toxic-green": (55.5, 68.2),
    "overdrive-red": (53.7, 67.4),
}

# CyberCyan.jpg has "CURRENTLY ACTIVE" baked in; the other 3 have "CLICK TO SWITCH LIVE"
BAKED_ACTIVE_KEY = "cyber-cyan"


def _esc(text):
    return html.escape(str(text), quote=True)


def _hex_to_rgb(h):
    h = h.strip().lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


def find_hud_asset(filename):
    """Locate a HUD banner or button image in assets/ or root (case/ext flexible)."""
    if not filename:
        return None
    direct = os.path.join("assets", filename)
    if os.path.isfile(direct):
        return direct
    if os.path.isfile(filename):
        return filename

    target_low = os.path.basename(filename).lower()
    target_norm = _norm_key(target_low)
    valid_exts = (".jpg", ".jpeg", ".png", ".webp")

    for folder in ("assets/source/hud", "assets/source/header", "assets/source/branding", "assets/source/cards", "assets/source/player", "assets", "."):
        if not os.path.isdir(folder):
            continue
        entries = sorted(os.listdir(folder))
        for fname in entries:
            full = os.path.join(folder, fname)
            if os.path.isfile(full) and fname.lower() == target_low:
                return full
        for fname in entries:
            full = os.path.join(folder, fname)
            ext = os.path.splitext(fname.lower())[1]
            if os.path.isfile(full) and ext in valid_exts and _norm_key(fname) == target_norm:
                return full
    return None


def _clone_clean_patch(arr, x0, y0, x1, y1, src_y_offset):
    """
    Seamlessly erases a small baked text region by cloning the matching dark grid
    texture just below/above it with feathered alpha edges so no flat box appears.
    """
    import numpy as np

    H, W, _ = arr.shape
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    y0, y1 = max(0, int(y0)), min(H, int(y1))
    ph = y1 - y0
    pw = x1 - x0
    if ph <= 2 or pw <= 2:
        return arr

    sy0 = max(0, min(H - ph, y0 + int(src_y_offset)))
    patch = arr[sy0 : sy0 + ph, x0:x1, :].copy()

    # Soft feathered mask (6px vertical, 8px horizontal) so the cloned grid melts in
    wy = np.ones(ph, dtype=np.float32)
    wx = np.ones(pw, dtype=np.float32)
    fy = min(6, ph // 3)
    fx = min(8, pw // 4)
    if fy > 0:
        ramp_y = np.linspace(0.0, 1.0, fy, dtype=np.float32)
        wy[:fy] = ramp_y
        wy[-fy:] = ramp_y[::-1]
    if fx > 0:
        ramp_x = np.linspace(0.0, 1.0, fx, dtype=np.float32)
        wx[:fx] = ramp_x
        wx[-fx:] = ramp_x[::-1]

    mask = (wy[:, None] * wx[None, :])[:, :, None]
    out = arr.copy()
    out[y0:y1, x0:x1, :] = out[y0:y1, x0:x1, :] * (1.0 - mask) + patch * mask
    return out


def prepare_hud_layers(
    img_path,
    target_w,
    target_h,
    theme_accent_hex=None,
    erase_box_norm=None,
    erase_y_shift_norm=0.09,
    dim_inactive=False,
    edge_blend_px=12,
):
    """
    Prepares two synchronized layers from a high-definition HUD image:
      1. base_b64 (JPEG at 2x resolution): crisp 2K artwork with seamless outer fade
         into CANVAS_BG (#09090f) and optional grid-cloned text patch erasure.
      2. glow_b64 (transparent PNG at 1x resolution): NumPy pixel-extracted neon
         tubes, orbs, chevrons & thrusters with optical bloom (excludes white text
         so typography stays razor-sharp while neon pulses organically).
    """
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter

    W = int(target_w)
    H = int(target_h)
    GW = max(1, W // 2)
    GH = max(1, H // 2)
    resample = getattr(Image, "Resampling", Image).LANCZOS

    src = Image.open(img_path).convert("RGB")
    sw, sh = src.size
    target_ratio = W / float(H)
    cur_ratio = sw / float(sh)

    # Center-crop only if ratio differs noticeably; exact 4:1 and 3:1 pass straight through
    if abs(cur_ratio - target_ratio) > 0.015:
        if cur_ratio > target_ratio:
            new_w = int(round(sh * target_ratio))
            x0 = max(0, (sw - new_w) // 2)
            src = src.crop((x0, 0, x0 + new_w, sh))
        else:
            new_h = int(round(sw / target_ratio))
            y0 = max(0, (sh - new_h) // 2)
            src = src.crop((0, y0, sw, y0 + new_h))

    hi = src.resize((W, H), resample)
    hi = ImageEnhance.Contrast(hi).enhance(1.06)
    hi = ImageEnhance.Color(hi).enhance(1.08)

    arr = np.array(hi, dtype=np.float32)

    # Optional seamless background-grid erasure for dynamic text replacement
    if erase_box_norm is not None:
        nx0, ny0, nx1, ny1 = erase_box_norm
        arr = _clone_clean_patch(
            arr,
            int(round(nx0 * W)),
            int(round(ny0 * H)),
            int(round(nx1 * W)),
            int(round(ny1 * H)),
            int(round(erase_y_shift_norm * H)),
        )

    # Slight contrast pull-down on inactive theme buttons so the active rig commands focus
    if dim_inactive:
        arr *= 0.84

    # Ultra-subtle active-theme ambient rim whisper on the far outer chassis edge
    if theme_accent_hex:
        ac = np.array(_hex_to_rgb(theme_accent_hex), dtype=np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        xn = xx / float(W)
        yn = yy / float(H)
        rim = np.maximum(
            np.clip(1.0 - np.minimum(xn, 1.0 - xn) / 0.045, 0.0, 1.0),
            np.clip(1.0 - np.minimum(yn, 1.0 - yn) / 0.08, 0.0, 1.0),
        )
        arr += (rim ** 2.6 * 0.07)[:, :, None] * ac[None, None, :]

    # Seamless outer edge dissolve into CANVAS_BG (#09090f) so zero hard seams appear
    if edge_blend_px > 0:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        dist_edge = np.minimum(
            np.minimum(xx, (W - 1) - xx),
            np.minimum(yy, (H - 1) - yy),
        )
        edge_a = np.clip(dist_edge / float(edge_blend_px), 0.0, 1.0)
        edge_a = 0.5 * (1.0 - np.cos(np.pi * edge_a))
        bg_col = np.array(CANVAS_RGB, dtype=np.float32)[None, None, :]
        arr = bg_col * (1.0 - edge_a[:, :, None]) + arr * edge_a[:, :, None]

    # Subtle dark industrial micro-scanlines (keeps 2K crispness intact)
    arr[0::3, :, :] *= 0.955

    base_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf_base = io.BytesIO()
    base_img.save(buf_base, format="JPEG", quality=89, optimize=True)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")

    # Pixel-level Neon Energy Map Extraction (isolates vivid chroma neon, skips pure white text)
    lo = base_img.resize((GW, GH), resample)
    larr = np.array(lo, dtype=np.float32)
    max_c = larr.max(axis=2)
    min_c = larr.min(axis=2)
    chroma = max_c - min_c
    sat = chroma / np.maximum(max_c, 1.0)

    # Only capture real saturated neon tubes, orbs, chevrons, thrusters & circuit traces
    neon_strength = (
        np.clip((chroma - 44.0) / 105.0, 0.0, 1.0)
        * np.clip((max_c - 105.0) / 105.0, 0.0, 1.0)
        * np.clip((sat - 0.24) / 0.36, 0.0, 1.0)
    )

    glow_rgb = np.clip(larr * 1.38 + 14.0, 0, 255)
    glow_alpha = np.clip((neon_strength ** 0.78) * 240.0, 0, 255)
    raw_glow = Image.fromarray(
        np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA"
    )
    halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.4))
    neon_layer = Image.alpha_composite(halo, raw_glow)

    buf_glow = io.BytesIO()
    neon_layer.save(buf_glow, format="PNG", optimize=True)
    glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")

    return base_b64, glow_b64


def make_live_neon_control_svg(theme):
    """
    800x200 Living HUD Header for LIVE NEON CONTROL (NeonControlBanner.jpg).
    Returns None if asset is not found so caller can fall back gracefully.
    """
    img_path = find_hud_asset("NeonControlBanner.jpg")
    if not img_path:
        return None

    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]

    base_b64, glow_b64 = prepare_hud_layers(
        img_path,
        target_w=1600,
        target_h=400,
        theme_accent_hex=v_main,
        edge_blend_px=10,
    )
    print(f"Live HUD Header: wired NeonControlBanner -> {img_path}")

    # Chamfered perimeter matching the outer armor chassis of NeonControlBanner.jpg
    frame_pts = "28,16 772,16 786,30 786,170 772,184 28,184 14,170 14,30"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="200" viewBox="0 0 800 200">
  <defs>
    <linearGradient id="ncSweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{v_main}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{v_main}" stop-opacity="0.24"/>
      <stop offset="100%" stop-color="{v_main}" stop-opacity="0"/>
    </linearGradient>
    <filter id="ncGlowMain" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>
    <filter id="ncGlowSec" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="3" flood-color="{v_sec}" flood-opacity="0.95"/>
    </filter>
    <clipPath id="ncClip">
      <polygon points="{frame_pts}"/>
    </clipPath>
  </defs>

  <rect width="800" height="200" fill="{CANVAS_BG}"/>

  <!-- 2K High-Def Neon Control Artwork -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/jpeg;base64,{base_b64}"
         xlink:href="data:image/jpeg;base64,{base_b64}"/>

  <!-- NumPy-Extracted Live Breathing Neon Layer -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/png;base64,{glow_b64}"
         xlink:href="data:image/png;base64,{glow_b64}">
    <animate attributeName="opacity" values="0.32;0.98;0.48;1;0.24;0.90;0.32" keyTimes="0;0.24;0.44;0.52;0.56;0.80;1" dur="3.9s" repeatCount="indefinite"/>
  </image>

  <!-- Clipped Live HUDFX: Tactical Sweep + Inward Chevron Energy Waves + Lightning Spark -->
  <g clip-path="url(#ncClip)" pointer-events="none">
    <rect x="-150" y="16" width="150" height="168" fill="url(#ncSweep)">
      <animate attributeName="x" values="-150;860" dur="4.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Left Inward Energy Chevrons (>>>>) -->
    <g fill="none" stroke="{v_main}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#ncGlowMain)">
      <polyline points="116,92 126,102 116,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="129,92 139,102 129,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0.22s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="142,92 152,102 142,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0.44s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
    </g>

    <!-- Right Inward Energy Chevrons (<<<<) -->
    <g fill="none" stroke="{v_main}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#ncGlowMain)">
      <polyline points="684,92 674,102 684,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="671,92 661,102 671,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0.22s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="658,92 648,102 658,112" opacity="0.2">
        <animate attributeName="opacity" values="0.15;1;0.15" begin="0.44s" dur="1.4s" repeatCount="indefinite"/>
      </polyline>
    </g>

    <!-- Live Side Voltage Conduit Pulses -->
    <line x1="22" y1="68" x2="22" y2="132" stroke="{v_tert}" stroke-width="3" stroke-dasharray="14 56" filter="url(#ncGlowSec)">
      <animate attributeName="stroke-dashoffset" values="70;0" dur="1.3s" repeatCount="indefinite"/>
    </line>
    <line x1="778" y1="68" x2="778" y2="132" stroke="{v_tert}" stroke-width="3" stroke-dasharray="14 56" filter="url(#ncGlowSec)">
      <animate attributeName="stroke-dashoffset" values="0;70" dur="1.3s" repeatCount="indefinite"/>
    </line>

    <!-- Subtle Electric Bolt Flare Over Lightning Icon -->
    <circle cx="222" cy="75" r="9" fill="{v_main}" opacity="0" filter="url(#ncGlowMain)">
      <animate attributeName="opacity" values="0;0;0.75;0.1;0.9;0;0" keyTimes="0;0.40;0.43;0.45;0.47;0.53;1" dur="3.3s" repeatCount="indefinite"/>
      <animate attributeName="r" values="5;14;6" dur="3.3s" repeatCount="indefinite"/>
    </circle>
  </g>

  <!-- Active-Theme High-Voltage Perimeter Trace (ties header to active profile color!) -->
  <polygon points="{frame_pts}" fill="none" stroke="{v_main}" stroke-width="2.4" stroke-dasharray="110 1760" filter="url(#ncGlowMain)">
    <animate attributeName="stroke-dashoffset" values="1870;0" dur="4.2s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="34 1836">
    <animate attributeName="stroke-dashoffset" values="1870;0" dur="4.2s" repeatCount="indefinite"/>
  </polygon>
</svg>
"""


def make_live_theme_button_svg(theme_key, theme_data, is_active):
    """
    400x134 Living 2K Color Switcher Button (GrungePink / CyberCyan / ToxicGreen / OverdriveRed).
    Dynamically swaps baked subtitle text cleanly via grid-cloning whenever active state differs,
    and layers live pulsing neon tubes, reactor orb shockwaves, active-lock arcs & chevron pulses.
    """
    fname = BUTTON_ASSET_MAP.get(theme_key)
    img_path = find_hud_asset(fname) if fname else None
    if not img_path:
        return None

    color = theme_data["primary"]
    hot = theme_data["video_hot"]
    orb_x, orb_y = BUTTON_ORB_COORDS.get(theme_key, (53.5, 67.3))

    # Determine if baked subtitle matches current state
    baked_is_active = theme_key == BAKED_ACTIVE_KEY
    needs_text_swap = is_active != baked_is_active

    # Normalized subtitle region on 400x134 button (x=76..250, y=73..90)
    erase_box = (0.188, 0.545, 0.625, 0.675) if needs_text_swap else None

    base_b64, glow_b64 = prepare_hud_layers(
        img_path,
        target_w=800,
        target_h=268,
        theme_accent_hex=color if is_active else None,
        erase_box_norm=erase_box,
        erase_y_shift_norm=0.14,
        dim_inactive=not is_active,
        edge_blend_px=10,
    )

    uid = theme_key.replace("-", "")
    frame_pts = "22,12 378,12 388,22 388,112 378,122 22,122 12,112 12,22"

    # Staggered organic surge speeds per button
    dur_map = {
        "grunge-pink": ("3.3s", "3.9s"),
        "cyber-cyan": ("3.7s", "4.3s"),
        "toxic-green": ("3.5s", "4.1s"),
        "overdrive-red": ("3.1s", "3.7s"),
    }
    surge_dur, trace_dur = dur_map.get(theme_key, ("3.5s", "4.0s"))
    if is_active:
        surge_dur = "2.2s"
        trace_dur = "2.6s"

    # Dynamic replacement subtitle when button state flips from baked artwork
    dynamic_sub_svg = ""
    if needs_text_swap:
        if is_active:
            dynamic_sub_svg = f"""
  <g filter="url(#btnGlow{uid})">
    <circle cx="84" cy="81" r="3.6" fill="{hot}">
      <animate attributeName="opacity" values="1;0.35;1" dur="1.1s" repeatCount="indefinite"/>
    </circle>
    <text x="95" y="86" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" letter-spacing="0.8" fill="{color}">CURRENTLY ACTIVE</text>
  </g>"""
        else:
            dynamic_sub_svg = f"""
  <g opacity="0.92">
    <polygon points="80,76 80,86 89,81" fill="{color}"/>
    <text x="96" y="85.5" font-family="'Consolas', monospace" font-size="13" font-weight="bold" letter-spacing="0.7" fill="{color}">CLICK TO SWITCH LIVE</text>
  </g>"""

    # Extra high-voltage active indicator badge + crackling arc when this mode is LIVE
    active_fx_svg = ""
    if is_active:
        active_fx_svg = f"""
  <!-- ACTIVE MODE LOCK: DUAL LASER PERIMETER + REACTOR SHOCKWAVE + LIVE BADGE -->
  <polygon points="{frame_pts}" fill="none" stroke="{color}" stroke-width="2.8" stroke-dasharray="92 860" filter="url(#btnGlow{uid})">
    <animate attributeName="stroke-dashoffset" values="952;0" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="32 920">
    <animate attributeName="stroke-dashoffset" values="952;0" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="{color}" stroke-width="2.2" stroke-dasharray="70 882" filter="url(#btnGlow{uid})">
    <animate attributeName="stroke-dashoffset" values="476;1428" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>

  <!-- Expanding Energy Ripple From Reactor Orb -->
  <circle cx="{orb_x:.1f}" cy="{orb_y:.1f}" r="11" fill="none" stroke="{hot}" stroke-width="2" filter="url(#btnGlow{uid})">
    <animate attributeName="r" values="10;22" dur="1.6s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.9;0" dur="1.6s" repeatCount="indefinite"/>
  </circle>

  <!-- Top-Right Armed ACTIVE Status Pill -->
  <polygon points="292,18 368,18 374,24 374,36 286,36 286,24" fill="#05060b" fill-opacity="0.92" stroke="{color}" stroke-width="1.2"/>
  <circle cx="297" cy="27" r="3" fill="{hot}">
    <animate attributeName="opacity" values="1;0.2;1" dur="0.9s" repeatCount="indefinite"/>
  </circle>
  <text x="334" y="30.5" text-anchor="middle" font-family="'Consolas', monospace" font-size="9.5" font-weight="bold" fill="{hot}">LIVE MODE</text>"""
    else:
        active_fx_svg = f"""
  <!-- Standby Single Laser Perimeter Sweep -->
  <polygon points="{frame_pts}" fill="none" stroke="{color}" stroke-width="1.9" stroke-dasharray="56 896" opacity="0.82" filter="url(#btnGlow{uid})">
    <animate attributeName="stroke-dashoffset" values="952;0" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="400" height="134" viewBox="0 0 400 134">
  <defs>
    <filter id="btnGlow{uid}" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3" flood-color="{color}" flood-opacity="0.95"/>
    </filter>
    <clipPath id="btnClip{uid}">
      <polygon points="{frame_pts}"/>
    </clipPath>
  </defs>

  <rect width="400" height="134" fill="{CANVAS_BG}"/>

  <!-- 2K High-Def Armored Theme Switcher Plate -->
  <image x="0" y="0" width="400" height="134" preserveAspectRatio="xMidYMid slice"
         href="data:image/jpeg;base64,{base_b64}"
         xlink:href="data:image/jpeg;base64,{base_b64}"/>

  <!-- NumPy-Extracted Live Breathing Neon Tubes & Glow -->
  <image x="0" y="0" width="400" height="134" preserveAspectRatio="xMidYMid slice"
         href="data:image/png;base64,{glow_b64}"
         xlink:href="data:image/png;base64,{glow_b64}">
    <animate attributeName="opacity" values="{'0.48;1;0.65;1;0.42;1;0.48' if is_active else '0.18;0.78;0.30;0.85;0.14;0.72;0.18'}" keyTimes="0;0.24;0.45;0.54;0.58;0.82;1" dur="{surge_dur}" repeatCount="indefinite"/>
  </image>

  <!-- Rotating Tactical Halo Locked Around Reactor Orb -->
  <g clip-path="url(#btnClip{uid})" pointer-events="none">
    <circle cx="{orb_x:.1f}" cy="{orb_y:.1f}" r="14.5" fill="none" stroke="{color}" stroke-width="1.5" stroke-dasharray="12 10" opacity="{'0.95' if is_active else '0.55'}" filter="url(#btnGlow{uid})">
      <animateTransform attributeName="transform" type="rotate" from="0 {orb_x:.1f} {orb_y:.1f}" to="360 {orb_x:.1f} {orb_y:.1f}" dur="{'6s' if is_active else '11s'}" repeatCount="indefinite"/>
    </circle>

    <!-- Animated Right-Side Double Chevrons Energy Pulse -->
    <g fill="none" stroke="{hot}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" filter="url(#btnGlow{uid})">
      <polyline points="334,60 342,67 334,74" opacity="0.15">
        <animate attributeName="opacity" values="0.1;0.95;0.1" begin="0s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="346,60 354,67 346,74" opacity="0.15">
        <animate attributeName="opacity" values="0.1;0.95;0.1" begin="0.28s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
    </g>
  </g>

  {dynamic_sub_svg}
  {active_fx_svg}
</svg>
"""


def make_live_dj_deck_banner_svg(theme, total_tracks):
    """
    800x200 Living HUD Launcher Banner for the Full Stereo DJ Deck (DJDeckBanner.jpg).
    Animates the turntable orb, mini spectrum bars, waveform sweep, right chevrons,
    and dynamically updates the track count whenever new MP3s are uploaded.
    """
    img_path = find_hud_asset("DJDeckBanner.jpg")
    if not img_path:
        return None

    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]

    # Erase baked "1 TRACK READY" only when track count != 1 so live count stays accurate
    needs_count_swap = total_tracks != 1
    erase_box = (0.630, 0.648, 0.785, 0.725) if needs_count_swap else None

    base_b64, glow_b64 = prepare_hud_layers(
        img_path,
        target_w=1600,
        target_h=400,
        theme_accent_hex=v_main,
        erase_box_norm=erase_box,
        erase_y_shift_norm=0.085,
        edge_blend_px=10,
    )
    print(f"Live DJ Deck Banner: wired DJDeckBanner -> {img_path} ({total_tracks} tracks)")

    frame_pts = "22,12 778,12 790,24 790,176 778,188 22,188 10,176 10,24"

    # Micro animated spectrum needles over the left & right waveform wings (keeps center title 100% clear)
    wing_bars = []
    for k in range(7):
        lx = 86 + k * 9
        rx = 648 + k * 9
        dur = 0.85 + (k % 4) * 0.22
        h_hi = 22 + (k % 3) * 14
        col_l = v_sec if k % 2 == 0 else v_main
        col_r = v_main if k % 2 == 0 else v_sec
        wing_bars.append(
            f'<rect x="{lx}" y="98" width="3.5" height="8" fill="{col_l}" opacity="0.82">'
            f'<animate attributeName="height" values="6;{h_hi};10;{h_hi - 6};6" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="95;{98 - h_hi // 2};93;{101 - h_hi // 2};95" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
            f'<rect x="{rx}" y="98" width="3.5" height="8" fill="{col_r}" opacity="0.82">'
            f'<animate attributeName="height" values="{h_hi - 4};8;{h_hi};12;{h_hi - 4}" dur="{dur + 0.14:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="{100 - h_hi // 2};94;{98 - h_hi // 2};92;{100 - h_hi // 2}" dur="{dur + 0.14:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    dynamic_count_svg = ""
    if needs_count_swap:
        lbl = f"{total_tracks} TRACKS READY" if total_tracks > 0 else "UPLOAD MP3 READY"
        dynamic_count_svg = (
            f'<text x="508" y="141" font-family="\'Consolas\', monospace" font-size="11.5" '
            f'font-weight="bold" letter-spacing="0.6" fill="#52f2ff" filter="url(#djGlowSec)">{_esc(lbl)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="200" viewBox="0 0 800 200">
  <defs>
    <linearGradient id="djSweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{v_sec}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{v_sec}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{v_sec}" stop-opacity="0"/>
    </linearGradient>
    <filter id="djGlowMain" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>
    <filter id="djGlowSec" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="3" flood-color="{v_sec}" flood-opacity="0.95"/>
    </filter>
    <clipPath id="djClip">
      <polygon points="{frame_pts}"/>
    </clipPath>
  </defs>

  <rect width="800" height="200" fill="{CANVAS_BG}"/>

  <!-- 2K High-Def DJ Deck Launcher Banner -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/jpeg;base64,{base_b64}"
         xlink:href="data:image/jpeg;base64,{base_b64}"/>

  <!-- NumPy-Extracted Live Breathing Neon Equalizer & Rim Layer -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/png;base64,{glow_b64}"
         xlink:href="data:image/png;base64,{glow_b64}">
    <animate attributeName="opacity" values="0.34;1;0.50;0.96;0.26;0.92;0.34" keyTimes="0;0.22;0.42;0.52;0.56;0.78;1" dur="3.4s" repeatCount="indefinite"/>
  </image>

  <g clip-path="url(#djClip)" pointer-events="none">
    <!-- Left Neon Turntable Orb Counter-Spinning Rings + Bass Shockwave -->
    <circle cx="53.5" cy="97.8" r="19" fill="none" stroke="{v_sec}" stroke-width="1.8" stroke-dasharray="18 12" filter="url(#djGlowSec)">
      <animateTransform attributeName="transform" type="rotate" from="0 53.5 97.8" to="360 53.5 97.8" dur="7s" repeatCount="indefinite"/>
    </circle>
    <circle cx="53.5" cy="97.8" r="24" fill="none" stroke="{v_main}" stroke-width="1.4" stroke-dasharray="10 18" filter="url(#djGlowMain)">
      <animateTransform attributeName="transform" type="rotate" from="360 53.5 97.8" to="0 53.5 97.8" dur="10s" repeatCount="indefinite"/>
    </circle>
    <circle cx="53.5" cy="97.8" r="14" fill="none" stroke="#ffffff" stroke-width="1.6">
      <animate attributeName="r" values="14;30" dur="2.1s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.75;0" dur="2.1s" repeatCount="indefinite"/>
    </circle>

    <!-- Live Side Wing Equalizer Needles -->
    <g filter="url(#djGlowSec)">{''.join(wing_bars)}</g>

    <!-- Animated Right-Side Double Launch Chevrons -->
    <g fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#djGlowSec)">
      <polyline points="714,82 729,98 714,114" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0s" dur="1.25s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="733,82 748,98 733,114" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0.28s" dur="1.25s" repeatCount="indefinite"/>
      </polyline>
    </g>

    <!-- Smooth Stereo Laser Scanner Sweep -->
    <rect x="-140" y="12" width="140" height="176" fill="url(#djSweep)">
      <animate attributeName="x" values="-140;860" dur="4.4s" repeatCount="indefinite"/>
    </rect>
  </g>

  {dynamic_count_svg}

  <!-- Dual-Color Active-Theme Perimeter Energy Trace -->
  <polygon points="{frame_pts}" fill="none" stroke="{v_main}" stroke-width="2.4" stroke-dasharray="105 1785" filter="url(#djGlowMain)">
    <animate attributeName="stroke-dashoffset" values="1890;0" dur="4.0s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="{v_tert}" stroke-width="2.0" stroke-dasharray="70 1820" filter="url(#djGlowSec)">
    <animate attributeName="stroke-dashoffset" values="945;2835" dur="4.0s" repeatCount="indefinite"/>
  </polygon>
</svg>
"""


def make_live_flagship_banner_svg(theme):
    """
    800x200 Living HUD Header for CLICKABLE FLAGSHIP BUILDS (FlagshipBanner.jpg).
    Locks live rotating targeting reticle rings, flickering twin ion afterburner flames,
    orbital radar pulse, and chevron wave directly onto the interceptor fighter jet.
    """
    img_path = find_hud_asset("FlagshipBanner.jpg")
    if not img_path:
        return None

    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_hot = theme["video_hot"]

    base_b64, glow_b64 = prepare_hud_layers(
        img_path,
        target_w=1600,
        target_h=400,
        theme_accent_hex=v_main,
        edge_blend_px=10,
    )
    print(f"Live Flagship Header: wired FlagshipBanner -> {img_path}")

    frame_pts = "24,14 776,14 788,26 788,174 776,186 24,186 12,174 12,26"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="200" viewBox="0 0 800 200">
  <defs>
    <linearGradient id="flSweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00f0ff" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#00f0ff" stop-opacity="0"/>
    </linearGradient>
    <filter id="flGlowCyan" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.4" flood-color="#00f0ff" flood-opacity="0.95"/>
    </filter>
    <filter id="flGlowMain" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>
    <clipPath id="flClip">
      <polygon points="{frame_pts}"/>
    </clipPath>
  </defs>

  <rect width="800" height="200" fill="{CANVAS_BG}"/>

  <!-- 2K High-Def Interceptor Jet Flagship Banner -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/jpeg;base64,{base_b64}"
         xlink:href="data:image/jpeg;base64,{base_b64}"/>

  <!-- NumPy-Extracted Live Breathing Electric Cyan Neon Layer -->
  <image x="0" y="0" width="800" height="200" preserveAspectRatio="xMidYMid slice"
         href="data:image/png;base64,{glow_b64}"
         xlink:href="data:image/png;base64,{glow_b64}">
    <animate attributeName="opacity" values="0.30;0.98;0.46;1;0.24;0.92;0.30" keyTimes="0;0.24;0.45;0.53;0.58;0.82;1" dur="3.8s" repeatCount="indefinite"/>
  </image>

  <g clip-path="url(#flClip)" pointer-events="none">
    <!-- Rotating Tactical Targeting Reticle Locked Around Interceptor Jet -->
    <circle cx="171" cy="101" r="56" fill="none" stroke="#00f0ff" stroke-width="1.5" stroke-dasharray="34 22 8 22" opacity="0.82" filter="url(#flGlowCyan)">
      <animateTransform attributeName="transform" type="rotate" from="0 171 101" to="360 171 101" dur="18s" repeatCount="indefinite"/>
    </circle>
    <circle cx="171" cy="101" r="46" fill="none" stroke="{v_main}" stroke-width="1.2" stroke-dasharray="16 32" opacity="0.68" filter="url(#flGlowMain)">
      <animateTransform attributeName="transform" type="rotate" from="360 171 101" to="0 171 101" dur="12s" repeatCount="indefinite"/>
    </circle>

    <!-- Live Flickering Twin Ion-Thruster Afterburner Flares -->
    <g filter="url(#flGlowCyan)">
      <circle cx="130" cy="133" r="10" fill="#ffffff" opacity="0.55">
        <animate attributeName="r" values="6;13;8;14;6" dur="0.72s" repeatCount="indefinite"/>
        <animate attributeName="opacity" values="0.35;0.95;0.5;1;0.35" dur="0.72s" repeatCount="indefinite"/>
      </circle>
      <line x1="132" y1="131" x2="96" y2="164" stroke="#00f0ff" stroke-width="4" stroke-linecap="round" stroke-dasharray="22 44">
        <animate attributeName="stroke-dashoffset" values="0;66" dur="0.55s" repeatCount="indefinite"/>
      </line>
      <line x1="142" y1="140" x2="112" y2="169" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="16 40">
        <animate attributeName="stroke-dashoffset" values="0;56" dur="0.48s" repeatCount="indefinite"/>
      </line>
      <line x1="121" y1="123" x2="92" y2="150" stroke="#7ef9ff" stroke-width="2.4" stroke-linecap="round" stroke-dasharray="14 38">
        <animate attributeName="stroke-dashoffset" values="0;52" dur="0.52s" repeatCount="indefinite"/>
      </line>
    </g>

    <!-- Right-Side Animated Launch Chevrons Wave -->
    <g fill="none" stroke="#00f0ff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" filter="url(#flGlowCyan)">
      <polyline points="724,147 730,154 724,161" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="733,147 739,154 733,161" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0.18s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="742,147 748,154 742,161" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0.36s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="751,147 757,154 751,161" opacity="0.15">
        <animate attributeName="opacity" values="0.1;1;0.1" begin="0.54s" dur="1.3s" repeatCount="indefinite"/>
      </polyline>
    </g>

    <!-- Orbital Telemetry Sweep Beam -->
    <rect x="-150" y="14" width="150" height="172" fill="url(#flSweep)">
      <animate attributeName="x" values="-150;860" dur="5.0s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- Active-Theme High-Voltage Perimeter Trace (harmonizes with active profile lighting) -->
  <polygon points="{frame_pts}" fill="none" stroke="{v_main}" stroke-width="2.4" stroke-dasharray="115 1755" filter="url(#flGlowMain)">
    <animate attributeName="stroke-dashoffset" values="1870;0" dur="4.4s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="{v_hot}" stroke-width="1.1" stroke-dasharray="34 1836">
    <animate attributeName="stroke-dashoffset" values="1870;0" dur="4.4s" repeatCount="indefinite"/>
  </polygon>
</svg>
"""
