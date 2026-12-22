"""
RABBiT PRODUCTIONS — Modular 2K Living Header Banner Engine (v14.1)
Assembles all 8 standalone high-definition header assets into a single living,
theme-reactive 800x266 SVG banner (`assets/banner.svg`) with pixel-accurate
alignment, symmetric 3-column grid lock, NumPy neon extraction, and mobile-safe
text fitting (guaranteed zero overflow on Android & desktop browsers).

v14.1 Layout Calibration Fixes:
  - Symmetrical 3-column chassis alignment (left/right rail margin = 6px,
    unified top y=56 & bottom y=212 across Halo, Center Stack, and EQ Bay,
    unified vertical centerline y=134).
  - StatusBarPlate: locks LED pulse dead-center on the actual socket (x=232.6),
    sizes & clips status text cleanly inside the inner black OLED screen so it
    never bleeds over the right bezel or cursor on mobile Roboto Mono fallback.
  - Tagline: switches to crisp proportional bold sans-serif aligned strictly
    within the wordmark width and removes stray inter-module connector lines.
  - RabbitLogo: sized cleanly (38x56) inside the spinning Halo Mask's hollow
    center ring with even circular breathing space around the ear tips.
  - EqBayPlate: locks all 5 segmented LED bars strictly between the inner left
    and right calibration tick marks with taller studio bounce amplitude.
"""

import base64
import html
import io
import os

CANVAS_BG = "#09090f"
CANVAS_RGB = (9.0, 9.0, 15.0)

BANNER_W = 800
BANNER_H = 266


def _esc(text):
    return html.escape(str(text), quote=True)


def _clip(text, max_len):
    s = str(text)
    return s if len(s) <= max_len else s[: max_len - 3].rstrip() + "..."


def _hex_to_rgb(h):
    h = h.strip().lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


def find_header_asset(filename):
    """Locate a header component image in assets/ or repo root (case/ext flexible)."""
    if not filename:
        return None
    direct = os.path.join("assets", filename)
    if os.path.isfile(direct):
        return direct
    if os.path.isfile(filename):
        return filename

    target_low = os.path.basename(filename).lower()
    target_norm = _norm_key(target_low)
    valid_exts = (".png", ".jpg", ".jpeg", ".webp")

    for folder in ("assets/source/header", "assets/source/hud", "assets/source/branding", "assets/source/cards", "assets/source/player", "assets", "."):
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


def _crop_tight_rgba(img_rgba, min_cov=0.015, pad=2):
    """Strips excess transparent margins and stray 1-pixel corner artifacts cleanly."""
    import numpy as np

    arr = np.array(img_rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    a = arr[:, :, 3]
    row_cov = (a > 50).mean(axis=1)
    col_cov = (a > 50).mean(axis=0)
    ys = np.where(row_cov > min_cov)[0]
    xs = np.where(col_cov > min_cov)[0]

    if len(ys) == 0 or len(xs) == 0:
        ys, xs = np.where(a > 20)
    if len(ys) == 0 or len(xs) == 0:
        return img_rgba

    y0 = max(0, int(ys.min()) - pad)
    y1 = min(h, int(ys.max()) + 1 + pad)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(w, int(xs.max()) + 1 + pad)
    return img_rgba.crop((x0, y0, x1, y1))


def _ensure_logo_alpha(img_rgba):
    """
    Preserves true transparency if present; if RabbitLogo was saved with a solid
    black background, cleanly extracts the crisp white emblem into RGBA transparency.
    """
    import numpy as np
    from PIL import Image

    arr = np.array(img_rgba, dtype=np.float32)
    orig_a = arr[:, :, 3]
    if float((orig_a < 25.0).mean()) > 0.12:
        return img_rgba

    rgb = arr[:, :, :3]
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    alpha = np.clip((luma - 18.0) / 140.0, 0.0, 1.0) * 255.0
    out = np.dstack([np.full_like(rgb, 255.0), alpha]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def _ensure_halo_alpha(img_rgba):
    """
    Preserves true transparency if present; if LogoHaloMask was saved over solid
    white/black, cleanly keys out the outer background and central circular hole.
    """
    import numpy as np
    from PIL import Image

    arr = np.array(img_rgba, dtype=np.float32)
    orig_a = arr[:, :, 3]
    if float((orig_a < 25.0).mean()) > 0.12:
        return img_rgba

    h, w, _ = arr.shape
    rgb = arr[:, :, :3]
    corner_luma = float(rgb[2, 2].mean())
    if corner_luma > 200.0:
        min_c = rgb.min(axis=2)
        alpha_lin = (255.0 - min_c) / 255.0
        alpha = np.where(alpha_lin < 0.05, 0.0, np.clip(alpha_lin * 1.4, 0.0, 1.0)) * 255.0
    else:
        max_c = rgb.max(axis=2)
        alpha = np.clip((max_c - 18.0) / 50.0, 0.0, 1.0) * 255.0

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.sqrt((xx - w / 2.0) ** 2 + (yy - h / 2.0) ** 2) / float(min(w, h))
    hole_mask = np.clip((dist - 0.215) / 0.015, 0.0, 1.0)
    alpha *= hole_mask
    out = np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def _load_clean_plate(img_path, target_w, target_h, keep_aspect=False):
    """Loads, tight-crops, sharpens, and resizes a transparent HUD plate for 2K mounting."""
    from PIL import Image, ImageEnhance

    resample = getattr(Image, "Resampling", Image).LANCZOS
    im = Image.open(img_path).convert("RGBA")
    im = _crop_tight_rgba(im, min_cov=0.015, pad=2)
    if keep_aspect:
        cw, ch = im.size
        scale = min(target_w / float(cw), target_h / float(ch))
        im = im.resize((max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))), resample)
    else:
        im = im.resize((int(target_w), int(target_h)), resample)

    r, g, b, a = im.split()
    rgb = Image.merge("RGB", (r, g, b))
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.12)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.04)
    r2, g2, b2 = rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a))


def _encode_dynamic_png(img_path, target_w, target_h, mode="logo"):
    """Encodes an independently animated RGBA layer (logo, spinning halo, or metallic title)."""
    from PIL import Image, ImageEnhance

    resample = getattr(Image, "Resampling", Image).LANCZOS
    im = Image.open(img_path).convert("RGBA")

    if mode == "logo":
        im = _ensure_logo_alpha(im)
        im = _crop_tight_rgba(im, min_cov=0.004, pad=4)
    elif mode == "halo":
        im = _ensure_halo_alpha(im)
        im = _crop_tight_rgba(im, min_cov=0.008, pad=4)
    elif mode == "title":
        im = _crop_tight_rgba(im, min_cov=0.012, pad=3)

    cw, ch = im.size
    scale = min(target_w / float(cw), target_h / float(ch))
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))
    im = im.resize((nw, nh), resample)

    if mode in ("halo", "title"):
        r, g, b, a = im.split()
        rgb = Image.merge("RGB", (r, g, b))
        rgb = ImageEnhance.Sharpness(rgb).enhance(1.12)
        rgb = ImageEnhance.Contrast(rgb).enhance(1.06)
        r2, g2, b2 = rgb.split()
        im = Image.merge("RGBA", (r2, g2, b2, a))

    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True, compress_level=9)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _prepare_mounted_chassis_layers(chassis_path, mounted_plates, theme_accent_hex):
    """
    Mounts all stationary 2K HUD plate housings directly onto the 1600x532 HeaderChassis
    canvas, applies seamless dark outer dissolve, and runs NumPy pixel-level neon energy
    extraction across the ENTIRE chassis + all mounted plate bezels simultaneously.
    """
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter

    W, H = BANNER_W * 2, BANNER_H * 2
    GW, GH = 600, 200
    resample = getattr(Image, "Resampling", Image).LANCZOS

    src = Image.open(chassis_path).convert("RGB")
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

    hi = src.resize((W, H), resample)
    hi = ImageEnhance.Contrast(hi).enhance(1.06)
    hi = ImageEnhance.Color(hi).enhance(1.08)

    # Composite all static 2K HUD plate housings (StatusBar, ModeBadge, EnergyRail, EqBay)
    canvas = hi.convert("RGBA")
    for p_path, x1x, y1x, w1x, h1x in mounted_plates:
        if p_path and os.path.isfile(p_path):
            plate = _load_clean_plate(p_path, w1x * 2, h1x * 2, keep_aspect=False)
            canvas.alpha_composite(plate, (int(round(x1x * 2)), int(round(y1x * 2))))

    arr = np.array(canvas.convert("RGB"), dtype=np.float32)

    # Subtle active-theme ambient rim whisper along the far outer armor edge
    if theme_accent_hex:
        ac = np.array(_hex_to_rgb(theme_accent_hex), dtype=np.float32)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        xn = xx / float(W)
        yn = yy / float(H)
        rim = np.maximum(
            np.clip(1.0 - np.minimum(xn, 1.0 - xn) / 0.05, 0.0, 1.0),
            np.clip(1.0 - np.minimum(yn, 1.0 - yn) / 0.09, 0.0, 1.0),
        )
        arr += (rim ** 2.6 * 0.08)[:, :, None] * ac[None, None, :]

    # Seamless outer edge dissolve into GitHub dark CANVAS_BG (#09090f)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist_edge = np.minimum(np.minimum(xx, (W - 1) - xx), np.minimum(yy, (H - 1) - yy))
    edge_a = np.clip(dist_edge / 10.0, 0.0, 1.0)
    edge_a = 0.5 * (1.0 - np.cos(np.pi * edge_a))
    bg_col = np.array(CANVAS_RGB, dtype=np.float32)[None, None, :]
    arr = bg_col * (1.0 - edge_a[:, :, None]) + arr * edge_a[:, :, None]

    # Subtle dark industrial micro-scanlines
    arr[0::3, :, :] *= 0.955

    base_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf_base = io.BytesIO()
    base_img.save(buf_base, format="JPEG", quality=89, optimize=True)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")

    # Pixel-level Neon Energy Extraction across the chassis + all 4 mounted plate bezels
    lo = base_img.resize((GW, GH), resample)
    larr = np.array(lo, dtype=np.float32)
    max_c = larr.max(axis=2)
    min_c = larr.min(axis=2)
    chroma = max_c - min_c
    sat = chroma / np.maximum(max_c, 1.0)

    neon_strength = (
        np.clip((chroma - 44.0) / 105.0, 0.0, 1.0)
        * np.clip((max_c - 102.0) / 105.0, 0.0, 1.0)
        * np.clip((sat - 0.25) / 0.36, 0.0, 1.0)
    )
    glow_rgb = np.clip(larr * 1.40 + 16.0, 0, 255)
    glow_alpha = np.clip((neon_strength ** 0.78) * 240.0, 0, 255)
    raw_glow = Image.fromarray(np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA")
    halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.3))
    neon_layer = Image.alpha_composite(halo, raw_glow)

    buf_glow = io.BytesIO()
    neon_layer.save(buf_glow, format="PNG", optimize=True, compress_level=9)
    glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")

    return base_b64, glow_b64


def make_live_header_banner_svg(cfg, theme):
    """
    Assembles all 8 modular 2K components into a single 800x266 living SVG banner.
    Returns None if HeaderChassis.jpg is not found so caller can fall back cleanly.
    """
    chassis_path = find_header_asset("HeaderChassis.jpg")
    if not chassis_path:
        return None

    halo_path = find_header_asset("LogoHaloMask.png")
    logo_path = find_header_asset("RabbitLogo.png")
    title_path = find_header_asset("HeaderTitle.png")
    status_path = find_header_asset("StatusBarPlate.png")
    mode_path = find_header_asset("ModeBadgePlate.png")
    rail_path = find_header_asset("EnergyRailPlate.png")
    eq_path = find_header_asset("EqBayPlate.png")

    v_main = theme["video_main"]
    v_hot = theme["video_hot"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]
    v_dim = theme["video_dim"]

    # ── SYMMETRIC 3-COLUMN LAYOUT COORDINATES (Chassis open bay: x=37..762, y=39..229) ──
    # All 3 columns share unified vertical span y=56..212 (center y=134) & 6px side margins
    # Col 1 (Left Reactor): x=43..199   (156x156, center 121, 134)
    # Col 2 (Center Stack): x=211..635  (width 424, center 423)
    # Col 3 (Right EQ Bay): x=646..756  (110x156, center 701, 134)

    sb_x, sb_y, sb_w, sb_h = 211, 111, 424, 46      # StatusBarPlate (center y=134)
    mb_x, mb_y, mb_w, mb_h = 211, 170, 186, 42      # ModeBadgePlate (bottom y=212, center y=191)
    er_x, er_y, er_w, er_h = 405, 177, 230, 28      # EnergyRailPlate (center y=191)
    eq_x, eq_y, eq_w, eq_h = 646,  56, 110, 156     # EqBayPlate (y=56..212, center y=134)

    mounted_plates = [
        (status_path, sb_x, sb_y, sb_w, sb_h),
        (mode_path,   mb_x, mb_y, mb_w, mb_h),
        (rail_path,   er_x, er_y, er_w, er_h),
        (eq_path,     eq_x, eq_y, eq_w, eq_h),
    ]

    base_b64, glow_b64 = _prepare_mounted_chassis_layers(chassis_path, mounted_plates, v_main)

    # Independently animated 2x retina transparent layers
    halo_b64 = _encode_dynamic_png(halo_path, 250, 250, mode="halo") if halo_path else ""
    logo_b64 = _encode_dynamic_png(logo_path, 150, 220, mode="logo") if logo_path else ""
    title_b64 = _encode_dynamic_png(title_path, 760, 50, mode="title") if title_path else ""

    loaded_count = sum(
        bool(p) for p in (chassis_path, halo_path, logo_path, title_path, status_path, mode_path, rail_path, eq_path)
    )
    print(f"Modular 2K Header Banner (v14.1): wired {loaded_count}/8 live components into assets/banner.svg")

    brand_text = _esc(cfg.get("brand_name", "RABBiT PRODUCTIONS"))
    raw_tagline = str(cfg.get("tagline", "")).strip()
    tagline_text = _esc(_clip(raw_tagline, 72))
    # Fit bold sans-serif tagline cleanly inside 408px width (matching wordmark width)
    tag_len = max(1, len(raw_tagline))
    tag_font = min(9.5, max(7.4, 404.0 / (tag_len * 0.66)))

    raw_status = str(cfg.get("status_text", "SYSTEM ONLINE // LIVE ENGINE ACTIVE")).strip()
    status_text = _esc(_clip(raw_status, 84))

    # Exact measured StatusBarPlate inner screen metrics:
    #   LED socket center = x + w * 0.051
    #   Dark text screen  = x + w * 0.085 .. x + w * 0.965
    led_cx = sb_x + sb_w * 0.051
    led_cy = sb_y + sb_h * 0.50
    st_x0 = sb_x + sb_w * 0.092        # 250.0
    st_x1 = sb_x + sb_w * 0.958        # 617.2
    cursor_x = st_x1 - 7.5             # 609.7
    st_max_w = (cursor_x - 6.0) - st_x0  # 353.7 px safe width before cursor

    # Conservative mobile monospace char-width factor (Roboto Mono ~0.65em) so zero overflow ever occurs
    st_len = max(1, len(raw_status))
    status_font = min(10.4, max(6.8, st_max_w / (st_len * 0.665)))
    # Also apply SVG textLength cap if string is extra long so any browser font stays locked inside
    est_mobile_w = st_len * status_font * 0.665
    status_len_attr = (
        f' textLength="{st_max_w:.1f}" lengthAdjust="spacingAndGlyphs"'
        if est_mobile_w > st_max_w - 2.0
        else ""
    )

    mode_label = _esc(f"MODE: {theme['label']}")
    mb_cy = mb_y + mb_h * 0.50         # 191.0
    mb_dot_x = mb_x + 19.0             # 230.0
    mb_txt_cx = mb_x + mb_w * 0.525    # 308.6 (balanced visually with left status dot)

    # Exact measured EnergyRailPlate recessed channel: x=[0.107..0.893], y=[0.323..0.675]
    rail_cx0 = er_x + er_w * 0.110     # 430.3
    rail_cx1 = er_x + er_w * 0.890     # 609.7
    rail_cw = rail_cx1 - rail_cx0      # 179.4
    rail_cy0 = er_y + er_h * 0.335     # 186.4
    rail_ch = er_h * 0.330             # 9.2

    # Exact measured EqBayPlate pure-black interior between tick marks: x=[0.214..0.785], y=[0.132..0.869]
    eq_in_x0 = eq_x + eq_w * 0.220     # 670.2
    eq_in_x1 = eq_x + eq_w * 0.780     # 731.8
    eq_in_w = eq_in_x1 - eq_in_x0      # 61.6
    eq_in_y0 = eq_y + eq_h * 0.145     # 78.6
    eq_in_y1 = eq_y + eq_h * 0.860     # 190.2
    eq_in_h = eq_in_y1 - eq_in_y0      # 111.6

    frame_pts = "28,12 772,12 788,28 788,238 772,254 28,254 12,238 12,28"

    # Left Reactor Bay: center (121, 134), halo 156x156 (x=43..199, y=56..212)
    halo_cx, halo_cy = 121.0, 134.0
    halo_layer = ""
    if halo_b64:
        halo_layer = f"""
    <!-- Rotating 2K Neon Reactor Halo Mask -->
    <g>
      <image x="43" y="56" width="156" height="156" preserveAspectRatio="xMidYMid meet"
             href="data:image/png;base64,{halo_b64}"
             xlink:href="data:image/png;base64,{halo_b64}"/>
      <animateTransform attributeName="transform" type="rotate" from="0 {halo_cx} {halo_cy}" to="360 {halo_cx} {halo_cy}" dur="26s" repeatCount="indefinite"/>
    </g>"""

    logo_layer = ""
    if logo_b64:
        # 38x56 centered dead-on (121, 134) -> clean circular breathing space inside 70px inner hole
        logo_layer = f"""
    <!-- Official Unaltered Rabbit Productions Skull Logo + Live Theme Aura -->
    <g filter="url(#hdrLogoGlow)">
      <image x="102" y="106" width="38" height="56" preserveAspectRatio="xMidYMid meet"
             href="data:image/png;base64,{logo_b64}"
             xlink:href="data:image/png;base64,{logo_b64}">
        <animate attributeName="opacity" values="1;0.96;1;0.82;1;0.98;1" keyTimes="0;0.42;0.45;0.47;0.50;0.88;1" dur="4.6s" repeatCount="indefinite"/>
      </image>
    </g>"""

    # Metallic Brushed Titanium Wordmark + Subtle Chromatic Glitch Flash
    title_def = ""
    if title_b64:
        title_def = f"""
    <image id="hdrTitleAsset" x="215" y="54" width="416" height="27" preserveAspectRatio="xMidYMid meet"
           href="data:image/png;base64,{title_b64}"
           xlink:href="data:image/png;base64,{title_b64}"/>"""
        title_layer = """
  <g filter="url(#hdrTitleGlow)">
    <use href="#hdrTitleAsset" xlink:href="#hdrTitleAsset"/>
  </g>
  <g transform="translate(2, -1)" opacity="0" filter="url(#hdrSecGlow)">
    <use href="#hdrTitleAsset" xlink:href="#hdrTitleAsset"/>
    <animate attributeName="opacity" values="0;0;0.50;0;0.40;0;0" keyTimes="0;0.84;0.86;0.88;0.90;0.93;1" dur="4.2s" repeatCount="indefinite"/>
  </g>"""
    else:
        title_layer = f"""
  <text x="423" y="77" text-anchor="middle" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="33" font-weight="900" letter-spacing="2" fill="#ffffff" filter="url(#hdrTitleGlow)">{brand_text}</text>"""

    fallback_plates = []
    if not status_path:
        fallback_plates.append(f'<rect x="{sb_x}" y="{sb_y}" width="{sb_w}" height="{sb_h}" rx="8" fill="#06070d" stroke="{v_sec}" stroke-width="1.6"/>')
    if not mode_path:
        fallback_plates.append(f'<rect x="{mb_x}" y="{mb_y}" width="{mb_w}" height="{mb_h}" rx="7" fill="#06070d" stroke="{v_main}" stroke-width="1.6"/>')
    if not rail_path:
        fallback_plates.append(f'<rect x="{er_x}" y="{er_y}" width="{er_w}" height="{er_h}" rx="4" fill="#06070d" stroke="{v_dim}" stroke-width="1.4"/>')
    if not eq_path:
        fallback_plates.append(f'<rect x="{eq_x}" y="{eq_y}" width="{eq_w}" height="{eq_h}" rx="10" fill="#06070d" stroke="{v_sec}" stroke-width="1.8"/>')

    # 5 crisp segmented studio LED equalizer columns strictly inside (673..729, 80..188)
    eq_bot = 188.0
    col_w = 8.6
    col_pitch = 11.8
    col_start_x = 701.0 - (4 * col_pitch + col_w) / 2.0  # 673.1 (dead-centered at 701.0)
    eq_specs = [
        (v_main, "1.18s", [34, 98, 46, 86, 34]),
        (v_sec,  "0.96s", [68, 36, 104, 50, 68]),
        (v_tert, "1.34s", [42, 106, 34, 92, 42]),
        (v_main, "1.08s", [78, 38, 74, 102, 78]),
        (v_sec,  "1.26s", [36, 90, 52, 96, 36]),
    ]
    eq_bars_svg = []
    for idx_c, (bcol, bdur, hs) in enumerate(eq_specs):
        bx = col_start_x + idx_c * col_pitch
        h_vals = ";".join(str(v) for v in hs)
        y_vals = ";".join(f"{eq_bot - v:.1f}" for v in hs)
        pk_vals = ";".join(f"{eq_bot - v - 5.5:.1f}" for v in hs)
        eq_bars_svg.append(
            f'<rect x="{bx:.1f}" y="{eq_bot - hs[0]:.1f}" width="{col_w:.1f}" height="{hs[0]}" fill="{bcol}" opacity="0.96">'
            f'<animate attributeName="height" values="{h_vals}" dur="{bdur}" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="{y_vals}" dur="{bdur}" repeatCount="indefinite"/>'
            f"</rect>"
            f'<rect x="{bx:.1f}" y="{eq_bot - hs[0] - 5.5:.1f}" width="{col_w:.1f}" height="2.4" fill="#ffffff">'
            f'<animate attributeName="y" values="{pk_vals}" dur="{bdur}" repeatCount="indefinite"/>'
            f"</rect>"
        )

    eq_slits = "".join(
        f'<line x1="{eq_in_x0:.1f}" y1="{sy}" x2="{eq_in_x1:.1f}" y2="{sy}" stroke="#040509" stroke-width="2.2"/>'
        for sy in range(82, 190, 7)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{BANNER_W}" height="{BANNER_H}" viewBox="0 0 {BANNER_W} {BANNER_H}">
  <defs>
    <linearGradient id="hdrSweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{v_main}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{v_main}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{v_main}" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="hdrPlasma" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{v_main}" stop-opacity="0.1"/>
      <stop offset="28%" stop-color="{v_main}" stop-opacity="1"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="1"/>
      <stop offset="72%" stop-color="{v_sec}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{v_sec}" stop-opacity="0.1"/>
    </linearGradient>

    <filter id="hdrMainGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>

    <filter id="hdrSecGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="2.6" flood-color="{v_sec}" flood-opacity="0.90"/>
    </filter>

    <filter id="hdrLogoGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feDropShadow dx="0" dy="0" stdDeviation="4.2" flood-color="{v_main}" flood-opacity="0.92"/>
      <feDropShadow dx="0" dy="0" stdDeviation="1.5" flood-color="{v_hot}" flood-opacity="0.75"/>
    </filter>

    <filter id="hdrTitleGlow" x="-20%" y="-45%" width="140%" height="190%">
      <feDropShadow dx="0" dy="0" stdDeviation="4.0" flood-color="{v_main}" flood-opacity="0.80"/>
      <feDropShadow dx="0" dy="1.5" stdDeviation="2.0" flood-color="#000000" flood-opacity="0.95"/>
    </filter>

    <clipPath id="hdrFrameClip">
      <polygon points="{frame_pts}"/>
    </clipPath>

    <clipPath id="hdrStatusClip">
      <rect x="{st_x0 - 2.0:.1f}" y="{sb_y + 10:.1f}" width="{(cursor_x - 3.0) - (st_x0 - 2.0):.1f}" height="{sb_h - 20:.1f}"/>
    </clipPath>

    <clipPath id="hdrRailClip">
      <rect x="{rail_cx0:.1f}" y="{rail_cy0:.1f}" width="{rail_cw:.1f}" height="{rail_ch:.1f}" rx="2"/>
    </clipPath>

    {title_def}

    <clipPath id="hdrEqClip">
      <rect x="{eq_in_x0:.1f}" y="{eq_in_y0:.1f}" width="{eq_in_w:.1f}" height="{eq_in_h:.1f}" rx="2"/>
    </clipPath>
  </defs>

  <rect width="{BANNER_W}" height="{BANNER_H}" fill="{CANVAS_BG}"/>

  <!-- 1. 2K Master Chassis + Mounted Status/Mode/Rail/EQ Armored Plates -->
  <image x="0" y="0" width="{BANNER_W}" height="{BANNER_H}" preserveAspectRatio="xMidYMid slice"
         href="data:image/jpeg;base64,{base_b64}"
         xlink:href="data:image/jpeg;base64,{base_b64}"/>

  <!-- NumPy-Extracted Live Breathing Neon Layer (Outer Chassis + All 4 Plate Bezels) -->
  <image x="0" y="0" width="{BANNER_W}" height="{BANNER_H}" preserveAspectRatio="xMidYMid slice"
         href="data:image/png;base64,{glow_b64}"
         xlink:href="data:image/png;base64,{glow_b64}">
    <animate attributeName="opacity" values="0.34;1;0.48;0.98;0.24;0.92;0.34" keyTimes="0;0.24;0.45;0.53;0.57;0.82;1" dur="4.0s" repeatCount="indefinite"/>
  </image>

  {''.join(fallback_plates)}

  <!-- Subtle Tactical Scanner Sweep Across Background -->
  <g clip-path="url(#hdrFrameClip)" pointer-events="none">
    <rect x="-150" y="12" width="150" height="242" fill="url(#hdrSweep)">
      <animate attributeName="x" values="-150;860" dur="5.4s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- 2. LEFT REACTOR BAY: Shockwave + Spinning Halo Mask + Official Rabbit Logo + Arcs -->
  <g pointer-events="none">
    <circle cx="{halo_cx}" cy="{halo_cy}" r="36" fill="#04050a" stroke="{v_dim}" stroke-width="1.3"/>
    <circle cx="{halo_cx}" cy="{halo_cy}" r="34" fill="none" stroke="{v_main}" stroke-width="1.8" filter="url(#hdrMainGlow)">
      <animate attributeName="r" values="34;80" dur="2.8s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.72;0" dur="2.8s" repeatCount="indefinite"/>
    </circle>

    {halo_layer}

    <circle cx="{halo_cx}" cy="{halo_cy}" r="36.5" fill="none" stroke="{v_sec}" stroke-width="1.2" stroke-dasharray="12 9 4 9" opacity="0.82" filter="url(#hdrSecGlow)">
      <animateTransform attributeName="transform" type="rotate" from="360 {halo_cx} {halo_cy}" to="0 {halo_cx} {halo_cy}" dur="14s" repeatCount="indefinite"/>
    </circle>

    {logo_layer}

    <g fill="none" stroke-linecap="round" stroke-linejoin="round">
      <g filter="url(#hdrSecGlow)" opacity="0">
        <polyline points="72,79 86,71 98,62 116,58" stroke="{v_sec}" stroke-width="2.0"/>
        <polyline points="72,79 86,71 98,62 116,58" stroke="#ffffff" stroke-width="0.9"/>
        <animate attributeName="opacity" values="0;0;1;0.1;0.9;0;0" keyTimes="0;0.24;0.26;0.28;0.30;0.35;1" dur="3.6s" repeatCount="indefinite"/>
      </g>
      <g filter="url(#hdrMainGlow)" opacity="0">
        <polyline points="172,182 160,193 144,203 126,207" stroke="{v_main}" stroke-width="2.0"/>
        <polyline points="172,182 160,193 144,203 126,207" stroke="#ffffff" stroke-width="0.9"/>
        <animate attributeName="opacity" values="0;0;0.95;0.15;1;0;0" keyTimes="0;0.66;0.68;0.70;0.72;0.76;1" dur="4.1s" repeatCount="indefinite"/>
      </g>
    </g>
  </g>

  <!-- 3. CENTER TOP: Metallic RABBiT PRODUCTIONS Title + Clean Aligned Tagline -->
  {title_layer}
  <line x1="215" y1="86" x2="631" y2="86" stroke="{v_dim}" stroke-width="1"/>
  <rect x="215" y="85.4" width="76" height="1.6" fill="{v_sec}" filter="url(#hdrSecGlow)">
    <animate attributeName="x" values="215;555;215" dur="4.6s" repeatCount="indefinite"/>
  </rect>
  <text x="423" y="100.5" text-anchor="middle" font-family="'Segoe UI', 'Roboto', Arial, sans-serif" font-size="{tag_font:.1f}" font-weight="800" letter-spacing="0.45" fill="{v_sec}" filter="url(#hdrSecGlow)">{tagline_text}</text>

  <!-- 4. LIVE STATUS BAR TELEMETRY (Locked Inside Mounted StatusBarPlate) -->
  <g pointer-events="none">
    <!-- Pulsing Core Dead-Center Inside Left Circular Socket -->
    <circle cx="{led_cx:.1f}" cy="{led_cy:.1f}" r="3.6" fill="{v_tert}" filter="url(#hdrSecGlow)">
      <animate attributeName="r" values="2.8;4.3;2.8" dur="1.3s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="1;0.45;1" dur="1.3s" repeatCount="indefinite"/>
    </circle>
    <circle cx="{led_cx:.1f}" cy="{led_cy:.1f}" r="5" fill="none" stroke="{v_tert}" stroke-width="1.1">
      <animate attributeName="r" values="4.5;9.5" dur="1.8s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.85;0" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <g clip-path="url(#hdrStatusClip)">
      <text x="{st_x0:.1f}" y="{led_cy + 3.2:.1f}" font-family="'DejaVu Sans Mono', 'Consolas', monospace" font-size="{status_font:.2f}" font-weight="bold" letter-spacing="0.05" fill="{v_tert}"{status_len_attr}>{status_text}</text>
    </g>
    <!-- Live Terminal Heartbeat Cursor Strictly Inside Right Screen Margin -->
    <rect x="{cursor_x:.1f}" y="{led_cy - 5.0:.1f}" width="5.5" height="10.0" fill="{v_tert}" filter="url(#hdrSecGlow)">
      <animate attributeName="opacity" values="1;0;1" dur="0.85s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- 5. ACTIVE MODE BADGE TELEMETRY (Locked Inside Mounted ModeBadgePlate) -->
  <g pointer-events="none">
    <circle cx="{mb_dot_x:.1f}" cy="{mb_cy:.1f}" r="3.1" fill="{v_hot}" filter="url(#hdrMainGlow)">
      <animate attributeName="opacity" values="1;0.25;1" dur="1.1s" repeatCount="indefinite"/>
    </circle>
    <text x="{mb_txt_cx:.1f}" y="{mb_cy + 3.6:.1f}" text-anchor="middle" font-family="'DejaVu Sans Mono', 'Consolas', monospace" font-size="10.2" font-weight="bold" letter-spacing="0.35" fill="{v_hot}" filter="url(#hdrMainGlow)">{mode_label}</text>
  </g>

  <!-- 6. LIVE ENERGY CONDUIT PLASMA BEAM (Locked Inside Mounted EnergyRailPlate) -->
  <g clip-path="url(#hdrRailClip)" pointer-events="none">
    <rect x="{rail_cx0:.1f}" y="{rail_cy0 + rail_ch * 0.35:.1f}" width="{rail_cw:.1f}" height="2.8" fill="{v_dim}" opacity="0.65"/>
    <rect x="{rail_cx0 - 12.0:.1f}" y="{rail_cy0 + 1.1:.1f}" width="72" height="{rail_ch - 2.2:.1f}" rx="3" fill="url(#hdrPlasma)" filter="url(#hdrMainGlow)">
      <animate attributeName="x" values="{rail_cx0 - 12.0:.1f};{rail_cx1 - 60.0:.1f};{rail_cx0 - 12.0:.1f}" dur="2.9s" repeatCount="indefinite"/>
    </rect>
    <rect x="{rail_cx0:.1f}" y="{rail_cy0 + rail_ch * 0.40:.1f}" width="22" height="1.8" rx="1" fill="#ffffff">
      <animate attributeName="x" values="{rail_cx0:.1f};{rail_cx1 - 22.0:.1f};{rail_cx0:.1f}" dur="1.65s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- 7. LIVE 5-CHANNEL STUDIO LED EQUALIZER (Strictly Between Tick Marks Inside EqBayPlate) -->
  <g clip-path="url(#hdrEqClip)" pointer-events="none">
    <g filter="url(#hdrSecGlow)">
      {''.join(eq_bars_svg)}
    </g>
    {eq_slits}
  </g>

  <!-- 8. ACTIVE-THEME HIGH-VOLTAGE PERIMETER TRACE -->
  <polygon points="{frame_pts}" fill="none" stroke="{v_main}" stroke-width="2.5" stroke-dasharray="120 1870" filter="url(#hdrMainGlow)">
    <animate attributeName="stroke-dashoffset" values="1990;0" dur="4.4s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="36 1954">
    <animate attributeName="stroke-dashoffset" values="1990;0" dur="4.4s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{frame_pts}" fill="none" stroke="{v_sec}" stroke-width="2.0" stroke-dasharray="84 1906" filter="url(#hdrSecGlow)">
    <animate attributeName="stroke-dashoffset" values="995;2985" dur="4.4s" repeatCount="indefinite"/>
  </polygon>
</svg>
"""