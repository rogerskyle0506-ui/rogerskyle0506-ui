"""RABBiT PRODUCTIONS — Top Manifesto Intro & 1:1 Dual-Bay Tech Stack / About Engine (v18.2)."""

import base64
import io
import os

from profile_common import CANVAS_BG, _norm_key, clip, esc, extract_neon_glow_b64

_INTRO_BIO_CACHE = {}
_STACK_ABOUT_CACHE = {}
_BRAND_MEDIA_CACHE = {}

BIO_ASSET_DIRS = (
    "assets/source/hud",
    "assets/source/branding",
    "assets/source/header",
    "assets/source",
    "assets",
    ".",
)


def _find_stack_about_asset(target_keys):
    """Locate chassis, pill plate, mascot, and brand logo assets across source folders (priority-ordered)."""
    valid_exts = (".png", ".jpg", ".jpeg", ".webp")
    candidates = []
    for folder in BIO_ASSET_DIRS:
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            low = fname.lower()
            if not low.endswith(valid_exts):
                continue
            candidates.append((_norm_key(fname), os.path.join(folder, fname)))
    for k in target_keys:
        for nk, path in candidates:
            if nk == k:
                return path
        for nk, path in candidates:
            if k in nk:
                return path
    return None


def _strip_border_white_bg(rgba_img, thresh=236):
    """
    Flood-fills near-white pixels connected to the outer border to alpha=0 so white fur,
    eyes, teeth, and skull art inside the mascot remain 100% untouched.
    """
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return rgba_img

    arr = np.array(rgba_img, dtype=np.uint8)
    h, w, _ = arr.shape
    r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    is_white = (r >= thresh) & (g >= thresh) & (b >= thresh) & (a > 0)

    visited = np.zeros((h, w), dtype=bool)
    stack = []
    for x in range(w):
        if is_white[0, x]:
            visited[0, x] = True
            stack.append((0, x))
        if is_white[h - 1, x]:
            visited[h - 1, x] = True
            stack.append((h - 1, x))
    for y in range(h):
        if is_white[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            stack.append((y, 0))
        if is_white[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            stack.append((y, w - 1))

    while stack:
        cy, cx = stack.pop()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_white[ny, nx]:
                visited[ny, nx] = True
                stack.append((ny, nx))

    out = arr.copy()
    out[visited, 3] = 0
    return Image.fromarray(out, mode="RGBA")


def _load_brand_asset_b64(cache_name, target_keys, target_h=64, mode="auto", feather_bottom=0.0):
    """
    Loads a brand logo, steel wordmark, or mascot cutout cleanly as a tight-cropped
    transparent PNG (base64) + aspect ratio. Handles already-transparent PNGs as well
    as solid black or solid white backgrounds automatically.
    """
    if cache_name in _BRAND_MEDIA_CACHE:
        return _BRAND_MEDIA_CACHE[cache_name]

    path = _find_stack_about_asset(target_keys)
    if not path:
        _BRAND_MEDIA_CACHE[cache_name] = None
        return None

    try:
        from PIL import Image
    except ImportError:
        _BRAND_MEDIA_CACHE[cache_name] = None
        return None

    try:
        import numpy as np
    except ImportError:
        np = None

    try:
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
        im = Image.open(path).convert("RGBA")
        arr = np.array(im, dtype=np.float32) if np is not None else None
        has_alpha = bool(arr is not None and float((arr[:, :, 3] < 25.0).mean()) > 0.08)

        if not has_alpha and arr is not None:
            corners = np.array(
                [arr[0, 0, :3], arr[0, -1, :3], arr[-1, 0, :3], arr[-1, -1, :3]],
                dtype=np.float32,
            )
            corner_luma = float(corners.mean())
            if mode == "black_to_alpha" or (mode == "auto" and corner_luma < 36.0):
                luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
                alpha = np.clip((luma - 18.0) / 170.0, 0.0, 1.0) * 255.0
                out_arr = np.dstack([arr[:, :, :3], alpha]).clip(0, 255).astype(np.uint8)
                im = Image.fromarray(out_arr, mode="RGBA")
            elif mode == "white_to_alpha" or (mode == "auto" and corner_luma > 220.0):
                im = _strip_border_white_bg(im, thresh=234)

        alpha_band = im.split()[3]
        bbox = alpha_band.point(lambda p: 255 if p > 18 else 0).getbbox()
        if bbox:
            im = im.crop(bbox)

        w0, h0 = im.size
        if w0 < 2 or h0 < 2:
            _BRAND_MEDIA_CACHE[cache_name] = None
            return None

        aspect = w0 / float(h0)
        new_h = max(16, int(round(target_h)))
        new_w = max(16, int(round(new_h * aspect)))
        im = im.resize((new_w, new_h), resample=resample)

        if feather_bottom > 0.0 and np is not None:
            f_arr = np.array(im, dtype=np.float32)
            fh, fw, _ = f_arr.shape
            fade_rows = max(4, int(round(fh * feather_bottom)))
            t = np.linspace(0.0, 1.0, fade_rows, dtype=np.float32)
            mask_curve = 0.5 * (1.0 + np.cos(np.pi * t))  # smooth 1.0 -> 0.0
            f_arr[fh - fade_rows :, :, 3] *= mask_curve[:, None]
            im = Image.fromarray(np.clip(f_arr, 0, 255).astype(np.uint8), mode="RGBA")

        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        result = {
            "b64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "aspect": aspect,
            "path": path,
        }
        _BRAND_MEDIA_CACHE[cache_name] = result
        print(f"Bio/Stack branding wired -> {path} ({cache_name})")
        return result
    except Exception:
        _BRAND_MEDIA_CACHE[cache_name] = None
        return None


def _normalize_dual_bay_chassis(raw_rgba, target_w=1600, target_h=1600, target_div_y=532):
    """
    Guarantees the Stack & About chassis ALWAYS renders at exact 1600x1600 with:
      - 100% of left and right neon armor rails intact (ZERO side cropping!)
      - Glowing horizontal divider bar locked at target_div_y (532 -> y=266 in 800x800 SVG)
      - Full spacious lower bay (y=286..736) cleanly extended via 9-slice vertical rebuild
        whenever a 3:2, 16:9, or 50/50 split chassis is supplied.
    """
    from PIL import Image

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    try:
        import numpy as np
    except ImportError:
        np = None

    sw, sh = raw_rgba.size
    scaled_h = max(400, int(round(sh * (target_w / float(sw)))))
    full_w = raw_rgba.resize((target_w, scaled_h), resample=resample)

    # Detect the glowing horizontal cyan divider bar row across the central bay width
    div_y = int(round(scaled_h * 0.50))
    if np is not None:
        arr = np.array(full_w, dtype=np.float32)
        y_lo = int(round(scaled_h * 0.22))
        y_hi = int(round(scaled_h * 0.68))
        x_lo = int(round(target_w * 0.16))
        x_hi = int(round(target_w * 0.84))
        band = arr[y_lo:y_hi, x_lo:x_hi, :3]
        if band.size > 0:
            r, g, b = band[:, :, 0], band[:, :, 1], band[:, :, 2]
            cmax = np.maximum(np.maximum(r, g), b)
            cmin = np.minimum(np.minimum(r, g), b)
            cyan_boost = np.maximum(0.0, (b + g) * 0.5 - r)
            row_score = (cmax * 0.35 + (cmax - cmin) * 0.45 + cyan_boost * 0.65).mean(axis=1)
            div_y = y_lo + int(np.argmax(row_score))

    # Already a properly proportioned 1:1 35/65 chassis? Resize directly with zero slicing!
    if abs(scaled_h - target_h) <= 44 and (target_div_y - 30) <= div_y <= (target_div_y + 30):
        return full_w.resize((target_w, target_h), resample=resample)

    # Otherwise 9-slice vertically while preserving 100% of left/right armor borders!
    top_pad_below_div = max(26, min(42, int(round(scaled_h * 0.032))))
    top_crop_end = min(scaled_h - 140, div_y + top_pad_below_div)
    top_target_h = target_div_y + 34  # 566 -> divider sits cleanly at y=266

    bot_src_h = max(92, min(144, int(round(scaled_h * 0.115))))
    bot_target_h = 128  # y=736..800

    mid_target_h = target_h - top_target_h - bot_target_h  # 906 -> y=283..736

    top_slice = full_w.crop((0, 0, target_w, max(60, top_crop_end))).resize(
        (target_w, top_target_h), resample=resample
    )
    bot_slice = full_w.crop((0, max(0, scaled_h - bot_src_h), target_w, scaled_h)).resize(
        (target_w, bot_target_h), resample=resample
    )

    mid_src_y0 = min(scaled_h - bot_src_h - 24, top_crop_end + 6)
    mid_src_y1 = max(mid_src_y0 + 20, scaled_h - bot_src_h - 4)
    mid_slice = full_w.crop((0, mid_src_y0, target_w, mid_src_y1)).resize(
        (target_w, mid_target_h), resample=resample
    )

    canvas = Image.new("RGBA", (target_w, target_h), (9, 9, 15, 255))
    canvas.paste(top_slice, (0, 0))
    canvas.paste(mid_slice, (0, top_target_h))
    canvas.paste(bot_slice, (0, target_h - bot_target_h))
    return canvas


def _build_intro_bio_plates():
    """
    Prepares the 2x Retina (1600x400) IntroBioChassis.jpg wrapper and extracts
    pixel-level cyan/magenta neon energy via NumPy so the outer armor rails breathe organically.
    Cached across all 4 theme vaults.
    """
    cache_key = "intro_bio_v2"
    if cache_key in _INTRO_BIO_CACHE:
        return _INTRO_BIO_CACHE[cache_key]

    chassis_path = _find_stack_about_asset(
        ("introbiochassis", "introchassis", "manifestointro", "biobannerchassis", "introbanner")
    )
    if not chassis_path:
        _INTRO_BIO_CACHE[cache_key] = None
        return None

    try:
        from PIL import Image, ImageOps, ImageEnhance
    except ImportError:
        _INTRO_BIO_CACHE[cache_key] = None
        return None

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    W2, H2 = 1600, 400  # 2x Retina for 800x200 (4:1) viewBox

    try:
        base_rgb = Image.open(chassis_path).convert("RGB")
        base_rgb = ImageOps.fit(base_rgb, (W2, H2), method=resample)
    except Exception:
        _INTRO_BIO_CACHE[cache_key] = None
        return None

    base_rgb = ImageEnhance.Contrast(base_rgb).enhance(1.06)
    base_rgb = ImageEnhance.Sharpness(base_rgb).enhance(1.08)

    buf_base = io.BytesIO()
    base_rgb.save(buf_base, format="JPEG", quality=88, optimize=True, subsampling=0)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")
    glow_b64 = extract_neon_glow_b64(base_rgb, (800, 200), blur_radius=3.0)

    logo_asset = _load_brand_asset_b64(
        "rabbit_logo_mini", ("rabbitlogo",), target_h=44, mode="black_to_alpha"
    )
    wordmark_asset = _load_brand_asset_b64(
        "header_title_mini", ("headertitle",), target_h=34, mode="white_to_alpha"
    )

    result = {
        "base_b64": base_b64,
        "glow_b64": glow_b64,
        "logo": logo_asset,
        "wordmark": wordmark_asset,
        "chassis_path": chassis_path,
    }
    _INTRO_BIO_CACHE[cache_key] = result
    print(f"Live Intro Bio HUD: wired 2K chassis -> {chassis_path}")
    return result


def make_intro_bio_svg(cfg, theme):
    """Top-of-profile Manifesto Intro panel (sits directly under the main Header Banner)."""
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]

    plates = _build_intro_bio_plates()
    if plates is not None:
        base_b64 = plates["base_b64"]
        glow_b64 = plates["glow_b64"]
        logo_asset = plates.get("logo")
        wordmark_asset = plates.get("wordmark")

        glow_layer = ""
        if glow_b64:
            glow_layer = f"""
  <image href="data:image/png;base64,{glow_b64}" x="0" y="0" width="800" height="200" opacity="0.55">
    <animate attributeName="opacity" values="0.32;0.88;0.42;0.78;0.32" dur="4.4s" repeatCount="indefinite"/>
  </image>"""

        # Build crisp collision-free top header row using real brand assets when present
        cur_x = 54.0
        brand_parts = []
        if logo_asset:
            lh = 18.0
            lw = min(22.0, lh * logo_asset["aspect"])
            brand_parts.append(
                f'    <image href="data:image/png;base64,{logo_asset["b64"]}" x="{cur_x:.1f}" y="41.5" width="{lw:.1f}" height="{lh:.1f}" filter="url(#ibGlow)"/>'
            )
            cur_x += lw + 7.0
        else:
            brand_parts.append(
                f'    <circle cx="{cur_x + 4:.1f}" cy="50.5" r="3.5" fill="{c1}" filter="url(#ibGlow)">'
                f'<animate attributeName="opacity" values="0.4;1;0.4" dur="1.8s" repeatCount="indefinite"/></circle>'
            )
            cur_x += 14.0

        if wordmark_asset:
            wh = 13.0
            ww = min(156.0, wh * wordmark_asset["aspect"])
            brand_parts.append(
                f'    <image href="data:image/png;base64,{wordmark_asset["b64"]}" x="{cur_x:.1f}" y="44" width="{ww:.1f}" height="{wh:.1f}"/>'
            )
            cur_x += ww + 8.0
            brand_parts.append(
                f'    <text x="{cur_x:.1f}" y="54.5" font-family="\'Consolas\', \'Courier New\', monospace" font-size="10" font-weight="bold" letter-spacing="0.8" fill="{c2}">// SOLO DEV MANIFESTO</text>'
            )
        else:
            brand_parts.append(
                f'    <text x="{cur_x:.1f}" y="54.5" font-family="\'Consolas\', \'Courier New\', monospace" font-size="10.2" font-weight="bold" letter-spacing="0.8" fill="{c2}">RABBiT PRODUCTIONS // SOLO DEV MANIFESTO</text>'
            )

        brand_row_svg = "\n".join(brand_parts)

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="200" viewBox="0 0 800 200">
  <defs>
    <clipPath id="ibOuterClip">
      <rect x="0" y="0" width="800" height="200" rx="12"/>
    </clipPath>
    <clipPath id="ibScreenClip">
      <rect x="42" y="34" width="716" height="132" rx="6"/>
    </clipPath>
    <linearGradient id="ibScanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{c2}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="ibTraceGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="50%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
    <linearGradient id="ibRuleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.9"/>
      <stop offset="55%" stop-color="{c2}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{c3}" stop-opacity="0.1"/>
    </linearGradient>
    <filter id="ibGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="1.8" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="ibTitleGlow" x="-20%" y="-40%" width="140%" height="180%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{c1}" flood-opacity="0.55"/>
    </filter>
  </defs>

  <rect width="800" height="200" fill="{CANVAS_BG}"/>

  <g clip-path="url(#ibOuterClip)">
    <image href="data:image/jpeg;base64,{base_b64}" x="0" y="0" width="800" height="200" preserveAspectRatio="none"/>{glow_layer}

    <!-- Subtle sweeping scanner beam inside recessed OLED bay -->
    <g clip-path="url(#ibScreenClip)">
      <rect x="-180" y="34" width="180" height="132" fill="url(#ibScanGrad)">
        <animate attributeName="x" values="-180;820" dur="6.4s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Active-theme high-voltage perimeter trace -->
    <rect x="3" y="3" width="794" height="194" rx="11" fill="none" stroke="url(#ibTraceGrad)" stroke-width="1.6" stroke-dasharray="95 1885" stroke-linecap="round" opacity="0.88" filter="url(#ibGlow)">
      <animate attributeName="stroke-dashoffset" from="0" to="-1980" dur="5.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Header telemetry row (clean gap between left brand mark & right status tags) -->
{brand_row_svg}
    <text x="744" y="54.5" text-anchor="end" font-family="'Consolas', 'Courier New', monospace" font-size="9.2" font-weight="bold" letter-spacing="0.7" fill="{c3}">LOCAL-FIRST // ZERO SUBS // USER OWNED</text>

    <!-- Accent hairline -->
    <rect x="54" y="65" width="690" height="1.4" rx="0.7" fill="url(#ibRuleGrad)"/>

    <!-- Core Manifesto Hook -->
    <text x="54" y="95" font-family="'Segoe UI', Arial Black, sans-serif" font-size="16" font-weight="900" letter-spacing="0.5" fill="#ffffff" filter="url(#ibTitleGlow)">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY GETS TO TURN IT OFF.</text>

    <!-- Intro Summary -->
    <text x="54" y="122" font-family="'Segoe UI', Arial, sans-serif" font-size="12.3" fill="#e2e8f0">I'm <tspan fill="#ffffff" font-weight="700">Rabbit</tspan> — the solo developer behind <tspan fill="{c1}" font-weight="700">Rabbit Productions</tspan>. No shareholders, no subscription traps, and no remote kill switches.</text>
    <text x="54" y="144" font-family="'Segoe UI', Arial, sans-serif" font-size="12.3" fill="#cbd5e1">Built to return hardware, software, and data power back to the person holding the device.<tspan fill="{c2}" font-weight="700">  ▸ Full story &amp; rules below.</tspan></text>
  </g>
</svg>
"""

    # Clean vector fallback if IntroBioChassis.jpg has not been uploaded yet
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="170" viewBox="0 0 800 170">
  <rect width="800" height="170" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="158" rx="14" fill="#0d0d17" stroke="{c1}" stroke-width="2"/>
  <circle cx="28" cy="34" r="4" fill="{c1}"/>
  <text x="40" y="38" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.0" fill="{c2}">RABBiT PRODUCTIONS // SOLO DEV MANIFESTO</text>
  <text x="774" y="38" text-anchor="end" font-family="'Consolas', monospace" font-size="10" font-weight="bold" fill="{c3}">LOCAL-FIRST // ZERO SUBS</text>
  <line x1="24" y1="50" x2="776" y2="50" stroke="#222238" stroke-width="1.5"/>
  <text x="24" y="82" font-family="'Segoe UI', Arial Black, sans-serif" font-size="17" font-weight="900" fill="#ffffff">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY GETS TO TURN IT OFF.</text>
  <text x="24" y="112" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">I'm Rabbit — the solo developer behind Rabbit Productions. No shareholders, no subscription traps, and no remote kill switches.</text>
  <text x="24" y="136" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="{c3}">Built to return hardware, software, and data power back to the person holding the device.  ▸ Full story &amp; rules below.</text>
</svg>
"""


def _build_stack_about_plates(pill_coords):
    """
    Auto-normalizes StackAboutChassis2.jpg (whether 1:1 or 3:2) to an exact 1600x1600
    dual-bay armor plate with 100% intact side neon rails and the divider bar locked at
    y=266, mounts 9x StackPillPlate.png in the upper bay, loads the brushed-steel
    HeaderTitle.png wordmark + background-free Nightly Build Cyber-Rabbit mascot
    (RabbitMascot.png), and extracts pixel-level neon energy via NumPy.
    Cached across all 4 theme vaults.
    """
    cache_key = ("v18_2_mascot_bot_right", tuple(pill_coords))
    if cache_key in _STACK_ABOUT_CACHE:
        return _STACK_ABOUT_CACHE[cache_key]

    chassis_path = _find_stack_about_asset(
        ("stackaboutchassis2", "stackaboutchassis", "stackchassis", "techstackchassis")
    )
    if not chassis_path:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    try:
        from PIL import Image, ImageEnhance
    except ImportError:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    W2, H2 = 1600, 1600  # 2x Retina for 800x800 (1:1) dual-bay viewBox

    try:
        raw_rgba = Image.open(chassis_path).convert("RGBA")
        base_rgba = _normalize_dual_bay_chassis(raw_rgba, target_w=W2, target_h=H2, target_div_y=532)
    except Exception:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    pill_path = _find_stack_about_asset(("stackpillplate", "pillplate", "techpillplate"))
    has_pill_plate = False
    if pill_path and pill_coords:
        try:
            pill_raw = Image.open(pill_path).convert("RGBA")
            alpha_band = pill_raw.split()[3]
            bbox = alpha_band.point(lambda p: 255 if p > 16 else 0).getbbox()
            if bbox:
                pill_raw = pill_raw.crop(bbox)
            for (px, py, pw, ph) in pill_coords:
                pw2, ph2 = int(round(pw * 2)), int(round(ph * 2))
                px2, py2 = int(round(px * 2)), int(round(py * 2))
                mounted_pill = pill_raw.resize((pw2, ph2), resample=resample)
                base_rgba.alpha_composite(mounted_pill, dest=(px2, py2))
            has_pill_plate = True
        except Exception:
            has_pill_plate = False

    base_rgb = base_rgba.convert("RGB")
    base_rgb = ImageEnhance.Contrast(base_rgb).enhance(1.06)
    base_rgb = ImageEnhance.Sharpness(base_rgb).enhance(1.08)

    buf_base = io.BytesIO()
    base_rgb.save(buf_base, format="JPEG", quality=88, optimize=True, subsampling=0)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")
    glow_b64 = extract_neon_glow_b64(base_rgb, (800, 800), blur_radius=3.2)

    # Real studio wordmark & isolated Cyber-Rabbit mascot (no background, soft bottom blend)
    wordmark_asset = _load_brand_asset_b64(
        "header_title_stack", ("headertitle",), target_h=44, mode="white_to_alpha"
    )
    mascot_asset = _load_brand_asset_b64(
        "rabbit_mascot_cutout",
        ("rabbitmascot", "cyberrabbitmascot", "nightlymascot", "punkrabbitmascot", "mascot"),
        target_h=460,
        mode="white_to_alpha",
        feather_bottom=0.18,
    )
    logo_fallback = (
        None
        if mascot_asset is not None
        else _load_brand_asset_b64("rabbit_logo_fallback", ("rabbitlogo",), target_h=240, mode="black_to_alpha")
    )

    result = {
        "base_b64": base_b64,
        "glow_b64": glow_b64,
        "has_pill_plate": has_pill_plate,
        "wordmark": wordmark_asset,
        "mascot": mascot_asset,
        "logo_fallback": logo_fallback,
        "chassis_path": chassis_path,
        "pill_path": pill_path,
    }
    _STACK_ABOUT_CACHE[cache_key] = result
    print(
        f"Live Stack & About HUD (1:1 9-Slice Dual-Bay): wired 2K chassis -> {chassis_path}"
        + (f" + 9x {pill_path}" if has_pill_plate else "")
        + (f" + mascot {mascot_asset['path']}" if mascot_asset else "")
    )
    return result


def make_stack_about_svg(cfg, theme):
    stack = cfg.get("stack", [])[:9]
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]
    colors = [c1, c2, c3]

    # Calibrated 3x3 pill grid inside 1:1 StackAboutChassis2.jpg upper tactical bay (x=52..748, y=64..234)
    pill_coords = []
    for i in range(len(stack)):
        row = i // 3
        col = i % 3
        px = 63 + col * 228
        py = 94 + row * 46
        pill_coords.append((px, py, 218, 38))

    plates = _build_stack_about_plates(pill_coords)
    if plates is not None:
        base_b64 = plates["base_b64"]
        glow_b64 = plates["glow_b64"]
        has_pill_plate = plates["has_pill_plate"]
        wordmark_asset = plates.get("wordmark")
        mascot_asset = plates.get("mascot")
        logo_fallback = plates.get("logo_fallback")

        glow_layer = ""
        if glow_b64:
            glow_layer = f"""
  <image href="data:image/png;base64,{glow_b64}" x="0" y="0" width="800" height="800" opacity="0.55">
    <animate attributeName="opacity" values="0.32;0.88;0.40;0.78;0.32" dur="4.2s" repeatCount="indefinite"/>
  </image>"""

        pill_overlays = []
        for i, item in enumerate(stack):
            px, py, pw, ph = pill_coords[i]
            col_c = colors[i % 3]
            delay = f"{i * 0.28:.2f}s"
            label = esc(clip(item, 17))
            if has_pill_plate:
                cx = px + 26.6
                cy = py + 19.0
                pill_overlays.append(
                    f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="7.4" fill="{col_c}" opacity="0.26">'
                    f'<animate attributeName="opacity" values="0.14;0.48;0.14" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.0" fill="{col_c}" filter="url(#saGlow)">'
                    f'<animate attributeName="opacity" values="0.65;1;0.65" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <circle cx="{cx - 1.1:.1f}" cy="{cy - 1.1:.1f}" r="1.3" fill="#ffffff" opacity="0.85"/>\n'
                    f'    <text x="{px + 44}" y="{py + 23.5:.1f}" font-family="\'Consolas\', \'Courier New\', monospace" font-size="13" font-weight="bold" fill="#f8fafc">{label}</text>'
                )
            else:
                pill_overlays.append(
                    f'    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="7" fill="#070810" fill-opacity="0.92" stroke="{col_c}" stroke-width="1.4"/>\n'
                    f'    <circle cx="{px + 18}" cy="{py + ph / 2:.1f}" r="4.0" fill="{col_c}" filter="url(#saGlow)">'
                    f'<animate attributeName="opacity" values="0.6;1;0.6" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <text x="{px + 33}" y="{py + 23.5:.1f}" font-family="\'Consolas\', \'Courier New\', monospace" font-size="13" font-weight="bold" fill="#f8fafc">{label}</text>'
                )

        # Lower Bay Header: Real RABBiT PRODUCTIONS brushed-steel wordmark (zero rabbit emoji!)
        if wordmark_asset:
            wh = 16.5
            ww = min(204.0, wh * wordmark_asset["aspect"])
            about_header_svg = (
                f'      <image href="data:image/png;base64,{wordmark_asset["b64"]}" x="60" y="311" width="{ww:.1f}" height="{wh:.1f}" filter="url(#saGlow)"/>\n'
                f'      <text x="{60 + ww + 10:.1f}" y="325.5" font-family="\'Consolas\', \'Courier New\', monospace" font-size="12.5" font-weight="bold" letter-spacing="1.0" fill="{c1}">// ORIGIN, RULES &amp; MISSION</text>'
            )
        else:
            about_header_svg = (
                f'      <text x="60" y="325.5" font-family="\'Segoe UI\', Arial Black, sans-serif" font-size="15" font-weight="900" letter-spacing="1.2" fill="{c1}" filter="url(#saGlow)">ABOUT RABBiT PRODUCTIONS — ORIGIN, RULES &amp; MISSION</text>'
            )

        # Blended background-free Nightly Build Cyber-Rabbit Mascot in bottom-right corner (x=522..746, y=472..700)
        if mascot_asset:
            mh = 228.0
            mw = min(224.0, mh * mascot_asset["aspect"])
            mx = 634.0 - mw / 2.0
            my = 472.0
            mascot_svg = f"""      <!-- Background-free blended Nightly Build Cyber-Rabbit Mascot (Bottom-Right) -->
      <ellipse cx="634" cy="586" rx="110" ry="102" fill="url(#saMascotAura)">
        <animate attributeName="opacity" values="0.55;0.95;0.55" dur="3.8s" repeatCount="indefinite"/>
      </ellipse>
      <image href="data:image/png;base64,{mascot_asset['b64']}" x="{mx:.1f}" y="{my:.1f}" width="{mw:.1f}" height="{mh:.1f}" preserveAspectRatio="xMidYMid meet" filter="url(#saMascotGlow)"/>"""
        elif logo_fallback:
            lh = 186.0
            lw = min(192.0, lh * logo_fallback["aspect"])
            lx = 634.0 - lw / 2.0
            ly = 492.0
            mascot_svg = f"""      <!-- Subtle Rabbit Skull brand emblem watermark (upload RabbitMascot.png to activate full mascot) -->
      <ellipse cx="634" cy="586" rx="104" ry="96" fill="url(#saMascotAura)" opacity="0.6"/>
      <image href="data:image/png;base64,{logo_fallback['b64']}" x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" opacity="0.88" filter="url(#saMascotGlow)"/>"""
        else:
            mascot_svg = ""

        mod_count = len(stack)
        pills_joined = "\n".join(pill_overlays)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800" viewBox="0 0 800 800">
  <defs>
    <clipPath id="saOuterClip">
      <rect x="0" y="0" width="800" height="800" rx="12"/>
    </clipPath>
    <clipPath id="saUpperClip">
      <rect x="52" y="62" width="696" height="170" rx="6"/>
    </clipPath>
    <clipPath id="saLowerClip">
      <rect x="52" y="294" width="696" height="442" rx="6"/>
    </clipPath>
    <radialGradient id="saMascotAura" cx="50%" cy="48%" r="52%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.34"/>
      <stop offset="52%" stop-color="{c2}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="saScanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{c2}" stop-opacity="0.15"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="saTraceGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="50%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
    <linearGradient id="saRuleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0.9"/>
      <stop offset="60%" stop-color="{c2}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{c3}" stop-opacity="0.08"/>
    </linearGradient>
    <filter id="saGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.0" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="saMascotGlow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="0" stdDeviation="4.5" flood-color="{c2}" flood-opacity="0.45"/>
    </filter>
  </defs>

  <rect width="800" height="800" fill="{CANVAS_BG}"/>

  <g clip-path="url(#saOuterClip)">
    <image href="data:image/jpeg;base64,{base_b64}" x="0" y="0" width="800" height="800" preserveAspectRatio="none"/>{glow_layer}

    <!-- Sweeping tactical scanner beam inside upper bay -->
    <g clip-path="url(#saUpperClip)">
      <rect x="-180" y="62" width="180" height="170" fill="url(#saScanGrad)">
        <animate attributeName="x" values="-180;820" dur="5.8s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Active-theme high-voltage perimeter trace -->
    <rect x="3" y="3" width="794" height="794" rx="11" fill="none" stroke="url(#saTraceGrad)" stroke-width="1.6" stroke-dasharray="140 3040" stroke-linecap="round" opacity="0.88" filter="url(#saGlow)">
      <animate attributeName="stroke-dashoffset" from="0" to="-3180" dur="7.6s" repeatCount="indefinite"/>
    </rect>

    <!-- Upper Bay Header -->
    <text x="64" y="83" font-family="'Segoe UI', Arial Black, sans-serif" font-size="14" font-weight="900" letter-spacing="1.5" fill="{c2}" filter="url(#saGlow)">⚡ CORE TECH STACK &amp; ARSENAL</text>
    <circle cx="596" cy="78" r="3.4" fill="{c1}">
      <animate attributeName="opacity" values="0.35;1;0.35" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="738" y="82" text-anchor="end" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" letter-spacing="1" fill="{c3}">{mod_count} MODULES // ARMED</text>

    <!-- 3x3 Live Tech Stack Modules -->
{pills_joined}

    <!-- Center divider laser pulse riding the glowing horizontal rail at y=266 -->
    <rect x="86" y="265" width="140" height="2.4" rx="1.2" fill="{c1}" opacity="0.9" filter="url(#saGlow)">
      <animate attributeName="x" values="86;574;86" dur="4.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Spacious Lower Recessed Manifesto & Studio Breakdown Bay (y=294..736) -->
    <g clip-path="url(#saLowerClip)">
{about_header_svg}
      <text x="740" y="325" text-anchor="end" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" letter-spacing="1" fill="{c3}">ONE-MAN STUDIO</text>
      <rect x="60" y="337" width="680" height="1.5" rx="0.75" fill="url(#saRuleGrad)"/>

      <!-- Section 1 (Full Width): How It Started -->
      <text x="60" y="363" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c2}">// HOW IT STARTED</text>
      <text x="60" y="385" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#e2e8f0">Started making affordable gaming graphics because everyone else was overcharging. When internet</text>
      <text x="60" y="405" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1">outages hit, I realized I didn't truly own a single paid movie or game — so I built a 10TB local</text>
      <text x="60" y="425" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1">"carbon-based" archive. Modern tech had become a trap, and Rabbit Productions became a mission</text>
      <text x="60" y="445" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#e2e8f0">to return hardware, software, and data power back to the person holding the device.</text>

      <!-- Bottom-Right Zone: Blended Background-Free Cyber-Rabbit Mascot -->
{mascot_svg}

      <!-- Section 2 (Left Column — Wraps Around Mascot): The Rules -->
      <text x="60" y="476" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c1}">// THE RULES — ZERO CORPORATE LEASHES</text>
      <text x="60" y="497" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1"><tspan fill="{c1}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">LOCAL-FIRST, ALWAYS:</tspan> Core features &amp; data stay on your</text>
      <text x="72" y="513" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1">machine — the cloud is only a bridge, never a leash.</text>
      <text x="60" y="534" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1"><tspan fill="{c1}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">NO SUBSCRIPTION TRAPS:</tspan> Zero dark patterns, intrusive</text>
      <text x="72" y="550" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1">ads, bloat, or telemetry spying on you.</text>
      <text x="60" y="571" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1"><tspan fill="{c2}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">KEEP WORKING GEAR ALIVE:</tspan> Patchers &amp; apps that</text>
      <text x="72" y="587" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1">extend hardware life and fight corporate e-waste.</text>
      <text x="60" y="608" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1"><tspan fill="{c2}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">BUILT FOR REAL PEOPLE:</tspan> Practical tools — never</text>
      <text x="72" y="624" font-family="'Segoe UI', Arial, sans-serif" font-size="12.2" fill="#cbd5e1">confusing mazes built to drain wallets.</text>

      <!-- Section 3 (Left Column — Wraps Around Mascot): The Goal -->
      <text x="60" y="650" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c3}">// THE GOAL</text>
      <text x="60" y="670" font-family="'Segoe UI', Arial, sans-serif" font-size="12.4" fill="#e2e8f0">Grow a software house big enough to reshape the industry —</text>
      <text x="60" y="688" font-family="'Segoe UI', Arial, sans-serif" font-size="12.4" fill="#cbd5e1">buy out anti-user tech, strip the BS, and hand it back free.</text>

      <!-- Signature Manifesto Footer Bar -->
      <rect x="60" y="702" width="680" height="30" rx="6" fill="#070810" fill-opacity="0.90" stroke="{c1}" stroke-opacity="0.50" stroke-width="1.2"/>
      <text x="400" y="721.5" text-anchor="middle" font-family="'Consolas', 'Courier New', monospace" font-size="12.5" font-weight="bold" letter-spacing="1.3" fill="#ffffff" filter="url(#saGlow)">ONE DEVELOPER. ZERO CORPORATE BS. PRACTICAL OWNERSHIP.</text>
    </g>
  </g>
</svg>
"""

    # Classic vector fallback if 2K StackAboutChassis2.jpg has not been uploaded yet
    pills = []
    for i, item in enumerate(stack):
        row = i // 3
        col = i % 3
        px = 28 + col * 252
        py = 66 + row * 48
        c = colors[i % 3]
        pills.append(
            f'<rect x="{px}" y="{py}" width="236" height="36" rx="8" fill="#07070e" stroke="{c}" stroke-width="1.6"/>'
            f'<circle cx="{px + 18}" cy="{py + 18}" r="4.5" fill="{c}"/>'
            f'<text x="{px + 34}" y="{py + 23}" font-family="\'Consolas\', monospace" font-size="15.5" font-weight="bold" fill="#ffffff">{esc(clip(item, 18))}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="580" viewBox="0 0 800 580">
  <rect width="800" height="580" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="568" rx="14" fill="#0d0d17" stroke="{c2}" stroke-width="2"/>

  <text x="28" y="44" font-family="'Segoe UI', Arial Black, sans-serif" font-size="21" font-weight="900" letter-spacing="1" fill="{c2}">⚡ CORE TECH STACK &amp; ARSENAL</text>
  {''.join(pills)}

  <line x1="28" y1="220" x2="772" y2="220" stroke="#222238" stroke-width="1.5"/>

  <text x="28" y="254" font-family="'Segoe UI', Arial Black, sans-serif" font-size="18" font-weight="900" letter-spacing="1" fill="{c1}">ABOUT RABBiT PRODUCTIONS — ORIGIN, RULES &amp; MISSION</text>
  <text x="28" y="284" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Started making affordable gaming graphics, then built a 10TB local archive after losing paid media to outages.</text>
  <text x="28" y="318" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="700">▸ LOCAL-FIRST, ALWAYS:</tspan> Core features &amp; data stay on your machine — cloud is only a bridge.</text>
  <text x="28" y="344" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="700">▸ NO SUBSCRIPTION TRAPS:</tspan> Zero dark patterns, intrusive ads, bloat, or telemetry spying.</text>
  <text x="28" y="370" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="700">▸ KEEP WORKING GEAR ALIVE:</tspan> Patchers &amp; apps that extend hardware life and fight e-waste.</text>
  <text x="28" y="396" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="700">▸ BUILT FOR REAL PEOPLE:</tspan> Practical tools — never confusing mazes made to drain wallets.</text>
  <text x="28" y="434" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Grow a software house big enough to reshape the industry — buy out anti-user tech and hand it back free.</text>
  <text x="28" y="474" font-family="'Consolas', monospace" font-size="14" font-weight="700" fill="{c1}">ONE DEVELOPER. ZERO CORPORATE BS. PRACTICAL OWNERSHIP.</text>
</svg>
"""