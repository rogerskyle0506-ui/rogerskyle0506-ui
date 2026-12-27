"""RABBiT PRODUCTIONS — Living 2K Flagship Project Card Engine (v18.3)."""

import base64
import io
import os

from profile_common import (
    CANVAS_BG,
    _has_word,
    clip,
    esc,
    find_asset_file,
    hex_to_rgb,
    wrap_lines,
)

# Platform metadata: canonical_key -> (short_label, signature_neon_color, pill_width)
PLATFORM_META = {
    "android": ("ANDROID", "#3ddc84", 74),
    "windows": ("WINDOWS", "#00bcf2", 78),
    "linux": ("LINUX", "#fbbf24", 62),
    "apple": ("APPLE", "#f1f5f9", 62),
    "web": ("WEB", "#c084fc", 52),
}

PLATFORM_ALIASES = {
    "android": "android",
    "androidtv": "android",
    "android tv": "android",
    "firetv": "android",
    "fire tv": "android",
    "google tv": "android",
    "mobile": "android",
    "kotlin": "android",
    "windows": "windows",
    "win": "windows",
    "win7": "windows",
    "win10": "windows",
    "win11": "windows",
    "pc": "windows",
    "desktop": "windows",
    "linux": "linux",
    "ubuntu": "linux",
    "debian": "linux",
    "apple": "apple",
    "macos": "apple",
    "mac": "apple",
    "ios": "apple",
    "ipados": "apple",
    "tvos": "apple",
    "web": "web",
    "browser": "web",
    "pwa": "web",
    "wordpress": "web",
    "html": "web",
    "all": "all",
}


def _normalize_platforms(raw_platforms):
    """Normalizes a configured platforms list into ordered unique canonical keys."""
    if not raw_platforms:
        return []
    if isinstance(raw_platforms, str):
        raw_platforms = [raw_platforms]
    out = []
    for item in raw_platforms:
        key = PLATFORM_ALIASES.get(str(item).strip().lower())
        if key == "all":
            for k in ("android", "windows", "linux", "apple", "web"):
                if k not in out:
                    out.append(k)
        elif key and key not in out:
            out.append(key)
    return out


def _infer_platforms(proj, repo_info=None):
    """Returns explicit configured platforms or infers them cleanly for auto-discovered repos."""
    explicit = _normalize_platforms(proj.get("platforms"))
    if explicit:
        return explicit

    lang = str((repo_info or {}).get("language") or "").lower()
    hay = " ".join(
        [
            str(proj.get("name", "")),
            str(proj.get("repo", "")),
            str(proj.get("tag", "")),
            str(proj.get("desc", "")),
            lang,
        ]
    ).lower()

    if _has_word(hay, ("rabbit",)) and _has_word(hay, ("tv",)):
        return ["android", "windows", "linux", "apple", "web"]

    inferred = []
    if _has_word(hay, ("android", "pixel", "fire tv", "apk", "kotlin", "capacitor", "mobile", "phone")):
        inferred.append("android")
    if _has_word(hay, ("windows", "win7", "win10", "win11", "vxkex", "r3dfox", "redfox", "winforge", "dll", "exe", "powershell", "c#")):
        inferred.append("windows")
    if _has_word(hay, ("linux", "ubuntu", "debian", "bash", "arch")):
        inferred.append("linux")
    if _has_word(hay, ("apple", "macos", "ios", "swift", "iphone", "mac")):
        inferred.append("apple")
    if _has_word(hay, ("web", "browser", "wordpress", "react", "vite", "html", "javascript", "typescript", "pwa")):
        inferred.append("web")

    if not inferred:
        if lang in ("kotlin", "java", "dart"):
            inferred.append("android")
        elif lang in ("c#", "powershell", "batchfile", "c++", "c"):
            inferred.append("windows")
        elif lang in ("javascript", "typescript", "html", "css", "php"):
            inferred.append("web")
        elif lang == "shell":
            inferred.append("linux")
        elif lang == "swift":
            inferred.append("apple")
        else:
            inferred.append("windows")
    return inferred


def _platform_glyph_svg(key, cx, cy, color):
    """
    Renders a crisp, high-definition vector SVG platform icon centered at (cx, cy)
    inside a 12x12px bounding box (drawn on a clean 24x24 coordinate grid).
    """
    tx = cx - 6.0
    ty = cy - 6.0
    s = 0.50

    if key == "android":
        return (
            f'<g transform="translate({tx:.1f},{ty:.1f}) scale({s})">'
            f'<path d="M7.6 7.4L5.7 4.2M16.4 7.4L18.3 4.2" stroke="{color}" stroke-width="2.1" stroke-linecap="round"/>'
            f'<path d="M4.2 17.5C4.2 11.4 7.7 7.6 12 7.6C16.3 7.6 19.8 11.4 19.8 17.5Z" fill="{color}"/>'
            f'<circle cx="9.2" cy="13.4" r="1.35" fill="#06070d"/>'
            f'<circle cx="14.8" cy="13.4" r="1.35" fill="#06070d"/>'
            f'</g>'
        )

    if key == "windows":
        return (
            f'<g transform="translate({tx:.1f},{ty:.1f}) scale({s})" fill="{color}">'
            f'<polygon points="3.0,5.2 11.2,4.0 11.2,11.3 3.0,11.3"/>'
            f'<polygon points="12.4,3.8 21.0,2.6 21.0,11.3 12.4,11.3"/>'
            f'<polygon points="3.0,12.5 11.2,12.5 11.2,19.8 3.0,18.6"/>'
            f'<polygon points="12.4,12.5 21.0,12.5 21.0,21.4 12.4,20.0"/>'
            f'</g>'
        )

    if key == "linux":
        return (
            f'<g transform="translate({tx:.1f},{ty:.1f}) scale({s})">'
            f'<path d="M12 2.4C9.2 2.4 7.4 4.5 7.4 7.5C7.4 9.5 5.1 12.2 4.8 15.8C4.6 18.2 6.8 19.8 12 19.8C17.2 19.8 19.4 18.2 19.2 15.8C18.9 12.2 16.6 9.5 16.6 7.5C16.6 4.5 14.8 2.4 12 2.4Z" fill="{color}"/>'
            f'<ellipse cx="12" cy="14.2" rx="4.2" ry="4.7" fill="#070810"/>'
            f'<circle cx="10.2" cy="6.6" r="1.05" fill="#070810"/>'
            f'<circle cx="13.8" cy="6.6" r="1.05" fill="#070810"/>'
            f'<polygon points="10.4,8.4 13.6,8.4 12.0,10.2" fill="#ff9f1c"/>'
            f'<ellipse cx="8.4" cy="20.4" rx="2.6" ry="1.2" fill="#ff9f1c"/>'
            f'<ellipse cx="15.6" cy="20.4" rx="2.6" ry="1.2" fill="#ff9f1c"/>'
            f'</g>'
        )

    if key == "apple":
        return (
            f'<g transform="translate({tx:.1f},{ty:.1f}) scale({s})" fill="{color}">'
            f'<path d="M15.4 2.2C14.1 2.3 12.6 3.2 11.9 4.4C11.3 5.4 11.1 6.6 11.4 7.7C12.8 7.8 14.3 7.0 15.1 5.7C15.7 4.7 15.9 3.3 15.4 2.2Z"/>'
            f'<path d="M18.6 12.8C18.6 10.6 20.3 9.3 20.4 9.2C19.3 7.6 17.6 7.4 17.0 7.3C15.5 7.2 14.1 8.2 13.3 8.2C12.5 8.2 11.3 7.3 10.0 7.4C8.3 7.4 6.7 8.4 5.8 10.0C4.0 13.2 5.3 17.9 7.1 20.5C8.0 21.8 9.0 23.2 10.4 23.1C11.7 23.1 12.2 22.3 13.8 22.3C15.4 22.3 15.8 23.1 17.2 23.1C18.6 23.1 19.5 21.8 20.4 20.5C21.4 19.0 21.8 17.6 21.8 17.5C21.8 17.5 18.6 16.2 18.6 12.8Z"/>'
            f'</g>'
        )

    return (
        f'<g transform="translate({tx:.1f},{ty:.1f}) scale({s})" fill="none" stroke="{color}" stroke-width="1.85" stroke-linecap="round">'
        f'<circle cx="12" cy="12" r="8.8"/>'
        f'<ellipse cx="12" cy="12" rx="4.2" ry="8.8"/>'
        f'<line x1="3.4" y1="12" x2="20.6" y2="12"/>'
        f'<path d="M5.2 7.5C7.4 8.5 9.6 9.0 12 9.0C14.4 9.0 16.6 8.5 18.8 7.5"/>'
        f'<path d="M5.2 16.5C7.4 15.5 9.6 15.0 12 15.0C14.4 15.0 16.6 15.5 18.8 16.5"/>'
        f'</g>'
    )


def _render_platform_badges_svg(platforms, accent):
    """
    Renders the crisp Top Platform Logo Dock at y=44..62 directly under the [TAG] badge:
      - 1 or 2 platforms: beveled glowing micro-pills with vector logo + OS label
      - 3 to 5 platforms: compact row of glowing icon chips + ALL badge
    Stays inside x=24..186 so right-side hero art is 100% unobstructed.
    """
    if not platforms:
        return ""

    parts = []
    cur_x = 24.0
    y0 = 44.0
    h = 18.0
    cy = y0 + h / 2.0

    if len(platforms) <= 2:
        for key in platforms:
            meta = PLATFORM_META.get(key)
            if not meta:
                continue
            label, col, pill_w = meta
            parts.append(
                f'    <rect x="{cur_x:.1f}" y="{y0:.1f}" width="{pill_w}" height="{h:.1f}" rx="4" '
                f'fill="#060811" fill-opacity="0.92" stroke="{col}" stroke-opacity="0.78" stroke-width="1.05"/>'
            )
            parts.append(f'    {_platform_glyph_svg(key, cur_x + 11.0, cy, col)}')
            parts.append(
                f'    <text x="{cur_x + 20.5:.1f}" y="{y0 + 12.4:.1f}" '
                f'font-family="\'Consolas\', monospace" font-size="9.2" font-weight="bold" '
                f'letter-spacing="0.4" fill="{col}">{label}</text>'
            )
            cur_x += pill_w + 5.0
    else:
        chip_w = 21.0
        for key in platforms[:5]:
            meta = PLATFORM_META.get(key)
            if not meta:
                continue
            _, col, _ = meta
            parts.append(
                f'    <rect x="{cur_x:.1f}" y="{y0:.1f}" width="{chip_w:.1f}" height="{h:.1f}" rx="4" '
                f'fill="#060811" fill-opacity="0.92" stroke="{col}" stroke-opacity="0.80" stroke-width="1.05"/>'
            )
            parts.append(f'    {_platform_glyph_svg(key, cur_x + chip_w / 2.0, cy, col)}')
            cur_x += chip_w + 3.5

        parts.append(
            f'    <rect x="{cur_x + 1.0:.1f}" y="{y0:.1f}" width="38" height="{h:.1f}" rx="4" '
            f'fill="#060811" fill-opacity="0.88" stroke="{accent}" stroke-opacity="0.65" stroke-width="1"/>'
        )
        parts.append(
            f'    <text x="{cur_x + 20.0:.1f}" y="{y0 + 12.2:.1f}" text-anchor="middle" '
            f'font-family="\'Consolas\', monospace" font-size="8.6" font-weight="bold" '
            f'letter-spacing="0.5" fill="{accent}">ALL</text>'
        )

    return "  <!-- Top Platform Logo Dock -->\n  <g>\n" + "\n".join(parts) + "\n  </g>"


def resolve_project_bg_and_fx(proj, idx, cfg):
    pool = cfg.get("background_pool", {})
    generics = pool.get("generic", ["generic1.jpg", "generic2.jpg"])
    if isinstance(generics, str):
        generics = [generics]

    hay = " ".join(
        [
            str(proj.get("name", "")),
            str(proj.get("repo", "")),
            str(proj.get("tag", "")),
            str(proj.get("category", "")),
            str(proj.get("desc", "")),
        ]
    ).lower()

    fx = (proj.get("fx") or "").strip().lower()
    explicit_bg = (proj.get("bg") or "").strip()
    bg_path = find_asset_file(explicit_bg) if explicit_bg else None

    if not bg_path:
        cat = (proj.get("category") or "").strip().lower()
        if _has_word(hay, ("winforge", "winforgex", "forge x")):
            bg_path = find_asset_file("winforgex.jpg") or find_asset_file(
                pool.get("computer", "computercard.jpg")
            )
            fx = fx or "winforge"
        elif _has_word(hay, ("ftap", "f-tap", "f tap")):
            bg_path = find_asset_file("ftap.jpg") or find_asset_file(
                generics[idx % max(1, len(generics))]
            )
            fx = fx or "ftap"
        elif cat in ("employment", "career", "careers", "hr") or _has_word(
            hay,
            (
                "career",
                "careers",
                "employment",
                "resume",
                "scorecard",
                "hiring",
                "recruit",
                "recruiting",
                "workforce",
                "applicant",
                "job",
                "jobs",
                "jb career",
            ),
        ):
            bg_path = find_asset_file(pool.get("employment", "employmentcard.jpg"))
            fx = fx or "employment"
        elif _has_word(hay, ("rabbit",)) and _has_word(hay, ("tv",)):
            bg_path = find_asset_file("RabbitTv2.0.jpg") or find_asset_file(
                pool.get("tv", "tvcard.jpg")
            )
            fx = fx or "rabbit_tv"
        elif _has_word(hay, ("whatsapp", "r3dfox", "redfox", "messenger", "chat")):
            bg_path = find_asset_file("whatsappredfox.jpg")
            fx = fx or "r3dfox"
        elif _has_word(hay, ("mirrorcast", "miracast", "cast", "portal", "fire tv")):
            bg_path = find_asset_file("miracast.jpg")
            fx = fx or "mirrorcast"
        elif _has_word(hay, ("win7", "vxkex", "patcher", "revival", "dll")):
            bg_path = find_asset_file("win7patcher.jpg") or find_asset_file(
                pool.get("computer", "computercard.jpg")
            )
            fx = fx or "win7"
        elif cat in ("gaming", "game") or _has_word(
            hay, ("game", "gaming", "gta", "fortnite", "emulator", "unity", "godot", "arcade", "rpg", "modding")
        ):
            bg_path = find_asset_file(pool.get("gaming", "gamingcard.jpg"))
            fx = fx or "gaming"
        elif cat == "tv" or _has_word(hay, ("tv", "stream", "streaming", "video", "broadcast", "media")):
            bg_path = find_asset_file(pool.get("tv", "tvcard.jpg"))
            fx = fx or "tv"
        elif cat in ("computer", "pc", "hardware") or _has_word(
            hay, ("windows", "pc", "hardware", "kernel", "system", "linux", "cpu")
        ):
            bg_path = find_asset_file(pool.get("computer", "computercard.jpg"))
            fx = fx or "computer"
        else:
            pick = generics[idx % max(1, len(generics))]
            bg_path = find_asset_file(pick)
            fx = fx or "generic"

    if not bg_path and generics:
        bg_path = find_asset_file(generics[idx % len(generics)])

    if not fx:
        low_path = (bg_path or "").lower()
        if "winforge" in low_path:
            fx = "winforge"
        elif "ftap" in low_path:
            fx = "ftap"
        elif "rabbittv" in low_path:
            fx = "rabbit_tv"
        elif "win7" in low_path:
            fx = "win7"
        elif "whatsapp" in low_path or "redfox" in low_path:
            fx = "r3dfox"
        elif "miracast" in low_path:
            fx = "mirrorcast"
        elif "gaming" in low_path:
            fx = "gaming"
        elif "computer" in low_path:
            fx = "computer"
        elif "employment" in low_path or "career" in low_path:
            fx = "employment"
        elif "tvcard" in low_path:
            fx = "tv"
        else:
            fx = "generic"

    return bg_path, fx


def prepare_card_layers(bg_path, accent_hex):
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter

    # Full 2x Retina card backing (800x456 for 400x228 viewBox) for crisp HD artwork
    W, H = 800, 456
    GW, GH = 400, 228
    resample = getattr(Image, "Resampling", Image).LANCZOS

    src = Image.open(bg_path).convert("RGB")
    sw, sh = src.size
    target_ratio = W / float(H)
    cur_ratio = sw / float(sh)

    if cur_ratio > target_ratio:
        new_w = int(round(sh * target_ratio))
        x0 = max(0, sw - new_w)
        cropped = src.crop((x0, 0, x0 + new_w, sh))
    else:
        new_h = int(round(sw / target_ratio))
        y0 = max(0, (sh - new_h) // 2)
        cropped = src.crop((0, y0, sw, y0 + new_h))

    hi = cropped.resize((W, H), resample)
    hi = ImageEnhance.Contrast(hi).enhance(1.07)
    hi = ImageEnhance.Color(hi).enhance(1.08)
    hi = ImageEnhance.Sharpness(hi).enhance(1.08)

    arr = np.array(hi, dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn = xx / float(W)
    yn = yy / float(H)

    left_shade = np.clip((xn - 0.14) / 0.52, 0.0, 1.0)
    left_shade = 0.26 + 0.74 * (left_shade ** 1.35)

    bot_shade = np.where(yn > 0.76, 1.0 - ((yn - 0.76) / 0.24) * 0.55, 1.0)
    top_shade = np.where(yn < 0.16, 0.80 + (yn / 0.16) * 0.20, 1.0)

    arr *= (left_shade * bot_shade * top_shade)[:, :, None]

    ac = np.array(hex_to_rgb(accent_hex), dtype=np.float32)
    seam_glow = np.clip(1.0 - xn / 0.22, 0.0, 1.0) ** 2.4 * 0.14
    arr += seam_glow[:, :, None] * ac[None, None, :]

    arr[0::3, :, :] *= 0.95

    base_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf_base = io.BytesIO()
    base_img.save(buf_base, format="JPEG", quality=90, optimize=True, subsampling=0)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")

    lo = cropped.resize((GW, GH), resample)
    larr = np.array(lo, dtype=np.float32)
    max_c = larr.max(axis=2)
    min_c = larr.min(axis=2)
    chroma = max_c - min_c
    luma = 0.299 * larr[:, :, 0] + 0.587 * larr[:, :, 1] + 0.114 * larr[:, :, 2]

    neon_strength = np.clip((chroma - 42.0) / 115.0, 0.0, 1.0) * np.clip(
        (max_c - 105.0) / 110.0, 0.0, 1.0
    )
    hot_core = np.clip((luma - 195.0) / 55.0, 0.0, 1.0)
    energy = np.maximum(neon_strength, hot_core * 0.92)

    gy, gx = np.mgrid[0:GH, 0:GW].astype(np.float32)
    right_mask = np.clip((gx / float(GW) - 0.30) / 0.22, 0.0, 1.0)
    energy *= right_mask

    glow_rgb = np.clip(larr * 1.36 + 14.0, 0, 255)
    glow_alpha = np.clip(energy ** 0.78 * 240.0, 0, 255)
    raw_glow = Image.fromarray(
        np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA"
    )
    halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.5))
    neon_layer = Image.alpha_composite(halo, raw_glow)

    buf_glow = io.BytesIO()
    neon_layer.save(buf_glow, format="PNG", optimize=True)
    glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")

    return base_b64, glow_b64


def make_card_fx_svg(fx, idx, accent, sec, tert):
    if fx == "winforge":
        return f"""
  <g pointer-events="none">
    <!-- Calibrated crimson & cyan cyber-eye optic pulse + cyber-console conduit trace -->
    <circle cx="270" cy="99" r="7" fill="#ff2a4b" opacity="0.24" filter="url(#cardGlow{idx})">
      <animate attributeName="opacity" values="0.14;0.64;0.20;0.54;0.14" dur="2.6s" repeatCount="indefinite"/>
      <animate attributeName="r" values="4.5;9.5;5.5;8.5;4.5" dur="2.6s" repeatCount="indefinite"/>
    </circle>
    <circle cx="299" cy="99" r="7" fill="#00e5ff" opacity="0.24" filter="url(#cardSecGlow{idx})">
      <animate attributeName="opacity" values="0.16;0.66;0.22;0.56;0.16" dur="2.6s" begin="0.32s" repeatCount="indefinite"/>
      <animate attributeName="r" values="4.5;9.5;5.5;8.5;4.5" dur="2.6s" begin="0.32s" repeatCount="indefinite"/>
    </circle>
    <polyline points="204,206 254,206 268,198 310,198 326,206 388,206" fill="none" stroke="{sec}" stroke-width="1.6" stroke-dasharray="24 220" opacity="0.88" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="244;0" dur="2.2s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="222,12 222,74 236,84" fill="none" stroke="{accent}" stroke-width="1.6" stroke-dasharray="14 110" opacity="0.82" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="124;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "ftap":
        return f"""
  <g pointer-events="none">
    <!-- Amber pour stream shimmer + cyber-industrial neon conduit & oscilloscope pulse -->
    <ellipse cx="321" cy="158" rx="18" ry="24" fill="#ff9f1c" opacity="0.14">
      <animate attributeName="opacity" values="0.06;0.28;0.10;0.24;0.06" dur="2.9s" repeatCount="indefinite"/>
    </ellipse>
    <line x1="318" y1="114" x2="321" y2="146" stroke="#ffd166" stroke-width="2.0" stroke-dasharray="6 24" opacity="0.82" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="30;0" dur="1.1s" repeatCount="indefinite"/>
    </line>
    <polyline points="356,99 365,99 370,91 375,107 381,88 386,105 391,99 398,99" fill="none" stroke="{sec}" stroke-width="1.8" stroke-dasharray="64" opacity="0.88" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="64;0;-64" dur="1.7s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="198,8 198,46 212,52" fill="none" stroke="{accent}" stroke-width="1.8" stroke-dasharray="14 90" opacity="0.85" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="104;0" dur="2.1s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "rabbit_tv":
        return f"""
  <g pointer-events="none">
    <circle cx="319" cy="119" r="14" fill="{accent}" opacity="0.25" filter="url(#cardGlow{idx})">
      <animate attributeName="r" values="7;17;9;15;7" dur="2.9s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.18;0.65;0.22;0.55;0.18" dur="2.9s" repeatCount="indefinite"/>
    </circle>
    <line x1="298" y1="119" x2="340" y2="119" stroke="#ffffff" stroke-width="1.4" opacity="0" filter="url(#cardGlow{idx})">
      <animate attributeName="opacity" values="0;0;0.95;0.15;0.85;0;0" keyTimes="0;0.42;0.45;0.47;0.49;0.54;1" dur="3.4s" repeatCount="indefinite"/>
    </line>
    <polyline points="237,16 237,96 254,106 254,126 266,144" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-dasharray="14 140" opacity="0.9" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="154;0" dur="1.9s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="390,126 356,126 346,164 316,174 298,196" fill="none" stroke="{sec}" stroke-width="2" stroke-dasharray="18 140" opacity="0.9" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="158;0" dur="2.3s" repeatCount="indefinite"/>
    </polyline>
    <rect x="218" y="20" width="170" height="2.5" fill="{sec}" opacity="0">
      <animate attributeName="y" values="24;196" dur="3.6s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.38;0;0.28;0" dur="3.6s" repeatCount="indefinite"/>
    </rect>
  </g>"""

    if fx == "win7":
        return f"""
  <g fill="none" stroke-linecap="round" stroke-linejoin="round" pointer-events="none">
    <g filter="url(#cardSecGlow{idx})" opacity="0">
      <polyline points="234,158 256,136 268,140 284,116 306,122 332,88 358,68" stroke="{sec}" stroke-width="2.6"/>
      <polyline points="234,158 256,136 268,140 284,116 306,122 332,88 358,68" stroke="#ffffff" stroke-width="1"/>
      <animate attributeName="opacity" values="0;0;1;0.1;0.95;0;0" keyTimes="0;0.14;0.17;0.19;0.22;0.27;1" dur="2.8s" repeatCount="indefinite"/>
    </g>
    <g filter="url(#cardGlow{idx})" opacity="0">
      <polyline points="292,52 288,82 298,94 282,118 274,148 258,186" stroke="{accent}" stroke-width="2.4"/>
      <polyline points="292,52 288,82 298,94 282,118 274,148 258,186" stroke="#ffffff" stroke-width="1"/>
      <animate attributeName="opacity" values="0;0;0.95;0.15;1;0;0" keyTimes="0;0.58;0.60;0.62;0.64;0.69;1" dur="3.3s" repeatCount="indefinite"/>
    </g>
    <circle cx="318" cy="96" r="5" fill="#ffffff" opacity="0" filter="url(#cardSecGlow{idx})">
      <animate attributeName="r" values="2;10;2" dur="2.1s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.85;0" dur="2.1s" repeatCount="indefinite"/>
    </circle>
  </g>"""

    if fx == "r3dfox":
        return f"""
  <g pointer-events="none">
    <polyline points="300,114 316,114 324,102 331,126 340,94 348,132 356,104 364,122 372,114 388,114" fill="none" stroke="{tert}" stroke-width="2.4" stroke-dasharray="140" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="140;0;-140" dur="1.8s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="300,114 316,114 324,102 331,126 340,94 348,132 356,104 364,122 372,114 388,114" fill="none" stroke="#ffffff" stroke-width="1" stroke-dasharray="40 120">
      <animate attributeName="stroke-dashoffset" values="160;0" dur="1.8s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="334,14 334,48 318,86 300,104" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="14 110" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="124;0" dur="2.1s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="346,14 344,54 328,90" fill="none" stroke="#ffffff" stroke-width="1.6" stroke-dasharray="10 100">
      <animate attributeName="stroke-dashoffset" values="110;0" dur="1.6s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "mirrorcast":
        return f"""
  <g fill="none" pointer-events="none">
    <!-- Calibrated crimson/cyan oval mirror portal rings + live wireless cast waveforms -->
    <ellipse cx="285" cy="108" rx="44" ry="70" stroke="#ff2a4b" stroke-width="1.8" opacity="0" filter="url(#cardGlow{idx})">
      <animate attributeName="rx" values="44;62;76" dur="2.5s" repeatCount="indefinite"/>
      <animate attributeName="ry" values="70;82;92" dur="2.5s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.72;0" dur="2.5s" repeatCount="indefinite"/>
    </ellipse>
    <ellipse cx="285" cy="108" rx="44" ry="70" stroke="#00e5ff" stroke-width="1.6" opacity="0" filter="url(#cardSecGlow{idx})">
      <animate attributeName="rx" values="44;62;76" begin="1.25s" dur="2.5s" repeatCount="indefinite"/>
      <animate attributeName="ry" values="70;82;92" begin="1.25s" dur="2.5s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.72;0" begin="1.25s" dur="2.5s" repeatCount="indefinite"/>
    </ellipse>
    <polyline points="196,110 208,110 214,100 220,120 227,96 234,116 241,110" stroke="#ff2a4b" stroke-width="1.7" stroke-dasharray="72" opacity="0.82" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="72;0;-72" dur="1.8s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="329,112 338,112 344,101 351,124 359,98 366,118 374,112 394,112" stroke="#00e5ff" stroke-width="1.7" stroke-dasharray="84" opacity="0.82" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="-84;0;84" dur="1.8s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "gaming":
        return f"""
  <g fill="none" pointer-events="none">
    <rect x="226" y="34" width="150" height="122" stroke="{accent}" stroke-width="2" stroke-dasharray="36 480" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="516;0" dur="2.6s" repeatCount="indefinite"/>
    </rect>
    <circle cx="242" cy="70" r="11" stroke="{sec}" stroke-width="1.8" stroke-dasharray="14 10" filter="url(#cardSecGlow{idx})">
      <animateTransform attributeName="transform" type="rotate" from="0 242 70" to="360 242 70" dur="4s" repeatCount="indefinite"/>
    </circle>
    <circle cx="282" cy="134" r="11" stroke="{accent}" stroke-width="1.8" stroke-dasharray="14 10" filter="url(#cardGlow{idx})">
      <animateTransform attributeName="transform" type="rotate" from="360 282 134" to="0 282 134" dur="3.4s" repeatCount="indefinite"/>
    </circle>
  </g>"""

    if fx == "computer":
        return f"""
  <g fill="none" pointer-events="none">
    <polyline points="246,56 356,30 370,70 364,178 244,176 246,56" stroke="{sec}" stroke-width="2.2" stroke-dasharray="26 520" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="546;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="246,56 356,30 370,70 364,178 244,176 246,56" stroke="#ffffff" stroke-width="1" stroke-dasharray="12 534">
      <animate attributeName="stroke-dashoffset" values="546;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "employment":
        return f"""
  <g fill="none" pointer-events="none">
    <rect x="218" y="28" width="152" height="162" rx="8" stroke="{sec}" stroke-width="1.6" stroke-dasharray="28 600" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="628;0" dur="3.4s" repeatCount="indefinite"/>
    </rect>
    <rect x="234" y="46" width="52" height="4" rx="2" fill="{accent}" opacity="0.7" filter="url(#cardGlow{idx})">
      <animate attributeName="width" values="28;56;38;52" dur="2.6s" repeatCount="indefinite"/>
    </rect>
    <rect x="234" y="56" width="40" height="4" rx="2" fill="{sec}" opacity="0.65" filter="url(#cardSecGlow{idx})">
      <animate attributeName="width" values="46;24;50;36" dur="3.1s" repeatCount="indefinite"/>
    </rect>
    <circle cx="294" cy="110" r="18" stroke="{accent}" stroke-width="1.6" stroke-dasharray="12 10" opacity="0.65" filter="url(#cardGlow{idx})">
      <animateTransform attributeName="transform" type="rotate" from="0 294 110" to="360 294 110" dur="7s" repeatCount="indefinite"/>
    </circle>
  </g>"""

    if fx == "tv":
        return f"""
  <g pointer-events="none">
    <rect x="228" y="34" width="142" height="3" fill="{sec}" opacity="0.45" filter="url(#cardSecGlow{idx})">
      <animate attributeName="y" values="36;186;36" dur="4.2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.15;0.55;0.15" dur="4.2s" repeatCount="indefinite"/>
    </rect>
    <line x1="230" y1="74" x2="230" y2="176" stroke="{accent}" stroke-width="2.2" stroke-dasharray="18 90" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="108;0" dur="1.8s" repeatCount="indefinite"/>
    </line>
  </g>"""

    return f"""
  <g fill="none" pointer-events="none">
    <polyline points="274,16 274,108 308,120 308,204" stroke="{sec}" stroke-width="2.2" stroke-dasharray="18 180" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="198;0" dur="2.1s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="330,16 330,90 306,120 338,142 338,204" stroke="{accent}" stroke-width="2.2" stroke-dasharray="20 190" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="210;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
  </g>"""


def make_project_card_svg(proj, idx, live, username, theme, cfg, request_fn=None):
    accents = [theme["primary"], theme["secondary"], theme["tertiary"], theme["primary"]]
    accent = accents[idx % len(accents)]
    sec = theme["secondary"] if accent != theme["secondary"] else theme["primary"]
    tert = theme["tertiary"]
    dim_bg = theme["video_dim"]

    name = esc(clip(proj["name"], 22))
    tag_raw = clip(proj["tag"], 18)
    tag = esc(tag_raw)
    tag_font = "10.2" if len(tag_raw) > 14 else "11.5"
    tag_poly_x1 = 186 if len(tag_raw) > 14 else 148
    tag_poly_x2 = 192 if len(tag_raw) > 14 else 154
    repo_name = proj.get("repo", "")

    status_badge = "ACTIVE BUILD"
    meta_label = "ONLINE"
    repo_info = live["repo_map"].get(repo_name.lower())
    card_url = f"https://github.com/{username}/{repo_name}" if repo_name else f"https://github.com/{username}?tab=repositories"

    if repo_info:
        card_url = repo_info.get("html_url", card_url)
        stars = int(repo_info.get("stargazers_count", 0))
        lang = repo_info.get("language") or "CODE"
        meta_label = f"{lang.upper()} // ★ {stars}" if stars > 0 else f"{lang.upper()} // LIVE"
        rel = (
            request_fn(
                f"https://api.github.com/repos/{username}/{repo_info['name']}/releases/latest"
            )
            if request_fn is not None
            else None
        )
        if rel and rel.get("tag_name"):
            clean_tag = rel["tag_name"].replace("-nightly", "").replace("-alpha", "")
            status_badge = clip(clean_tag, 12)
        elif repo_info.get("pushed_at"):
            status_badge = repo_info["pushed_at"].split("T")[0]

    status_badge = esc(status_badge)
    meta_label = esc(clip(meta_label, 18))
    l1, l2, l3 = wrap_lines(proj["desc"], 27, max_lines=3)
    platforms = _infer_platforms(proj, repo_info)
    platform_dock_svg = _render_platform_badges_svg(platforms, accent)

    bg_path, fx = resolve_project_bg_and_fx(proj, idx, cfg)
    base_b64 = ""
    glow_b64 = ""
    if bg_path:
        try:
            base_b64, glow_b64 = prepare_card_layers(bg_path, accent)
            print(
                f"Card {idx} ({proj['name']}): wired living 2K art -> {os.path.basename(bg_path)} [fx={fx}, os={','.join(platforms)}]"
            )
        except Exception as e:
            print(f"Card {idx} backdrop note ({bg_path}): {e}")

    surge_durs = ["3.4s", "4.1s", "3.7s", "4.5s"]
    surge_dur = surge_durs[idx % len(surge_durs)]
    trace_dur = f"{3.8 + (idx % 4) * 0.55:.2f}s"

    photo_layers = ""
    if base_b64:
        photo_layers = f"""
    <image x="7" y="7" width="386" height="214" preserveAspectRatio="xMidYMid slice"
           href="data:image/jpeg;base64,{base_b64}"
           xlink:href="data:image/jpeg;base64,{base_b64}"/>
    <image x="7" y="7" width="386" height="214" preserveAspectRatio="xMidYMid slice"
           href="data:image/png;base64,{glow_b64}"
           xlink:href="data:image/png;base64,{glow_b64}">
      <animate attributeName="opacity" values="0.28;0.96;0.42;1;0.18;0.88;0.28" keyTimes="0;0.24;0.45;0.54;0.58;0.82;1" dur="{surge_dur}" repeatCount="indefinite"/>
    </image>"""
    else:
        photo_layers = f"""
    <rect x="7" y="7" width="386" height="214" fill="url(#cardFallback{idx})"/>"""

    fx_svg = make_card_fx_svg(fx, idx, accent, sec, tert)

    outer_pts = "20,6 380,6 394,20 394,208 380,222 20,222 6,208 6,20"
    inner_pts = "22,9 378,9 391,22 391,206 378,219 22,219 9,206 9,22"

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="400" height="228" viewBox="0 0 400 228">
  <defs>
    <radialGradient id="cardFallback{idx}" cx="78%" cy="22%" r="85%">
      <stop offset="0%" stop-color="{dim_bg}" stop-opacity="0.72"/>
      <stop offset="55%" stop-color="#0d0e16" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="#06070c" stop-opacity="1"/>
    </radialGradient>

    <linearGradient id="readVeil{idx}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#05060a" stop-opacity="0.82"/>
      <stop offset="52%" stop-color="#05060a" stop-opacity="0.50"/>
      <stop offset="76%" stop-color="#05060a" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#05060a" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="botBarGrad{idx}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#05060b" stop-opacity="0.94"/>
      <stop offset="72%" stop-color="#07080f" stop-opacity="0.82"/>
      <stop offset="100%" stop-color="#05060b" stop-opacity="0.92"/>
    </linearGradient>

    <clipPath id="cardClip{idx}">
      <polygon points="{inner_pts}"/>
    </clipPath>

    <filter id="cardGlow{idx}" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{accent}" flood-opacity="0.95"/>
    </filter>

    <filter id="cardSecGlow{idx}" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.2" flood-color="{sec}" flood-opacity="0.95"/>
    </filter>

    <filter id="txtShadow{idx}" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="2.4" flood-color="#000000" flood-opacity="0.98"/>
    </filter>
  </defs>

  <rect width="400" height="228" fill="{CANVAS_BG}"/>

  <g clip-path="url(#cardClip{idx})">
    {photo_layers}
    {fx_svg}

    <rect x="6" y="6" width="388" height="216" fill="url(#readVeil{idx})"/>

    <rect x="6" y="180" width="388" height="42" fill="url(#botBarGrad{idx})"/>
    <line x1="16" y1="180" x2="384" y2="180" stroke="{accent}" stroke-opacity="0.45" stroke-width="1"/>
  </g>

  <polygon points="{outer_pts}" fill="none" stroke="#2c3144" stroke-width="2.4"/>
  <polygon points="{inner_pts}" fill="none" stroke="{accent}" stroke-opacity="0.58" stroke-width="1.3"/>

  <polygon points="{outer_pts}" fill="none" stroke="{accent}" stroke-width="2.6" stroke-dasharray="76 1120" filter="url(#cardGlow{idx})">
    <animate attributeName="stroke-dashoffset" values="1196;0" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{outer_pts}" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="28 1168">
    <animate attributeName="stroke-dashoffset" values="1196;0" dur="{trace_dur}" repeatCount="indefinite"/>
  </polygon>

  <polygon points="6,22 12,16 12,212 6,206" fill="{accent}"/>

  <g fill="#0e1018" stroke="#545d78" stroke-width="1">
    <circle cx="20" cy="18" r="2.8"/><circle cx="380" cy="18" r="2.8"/>
    <circle cx="20" cy="210" r="2.8"/><circle cx="380" cy="210" r="2.8"/>
  </g>

  <!-- Top Category Tag & Live Version Pill -->
  <polygon points="24,18 {tag_poly_x1},18 {tag_poly_x2},24 {tag_poly_x2},39 24,39" fill="#06070d" fill-opacity="0.88" stroke="{accent}" stroke-opacity="0.72" stroke-width="1.1"/>
  <text x="30" y="32.5" font-family="'Consolas', monospace" font-size="{tag_font}" font-weight="bold" fill="{accent}">[{tag}]</text>

  <polygon points="244,18 374,18 374,39 238,39 238,24" fill="#05060b" fill-opacity="0.90" stroke="{tert}" stroke-opacity="0.85" stroke-width="1.2"/>
  <circle cx="251" cy="28.5" r="3.6" fill="{tert}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.35s" repeatCount="indefinite"/>
  </circle>
  <text x="313" y="32.5" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.2" font-weight="bold" fill="{tert}">{status_badge}</text>

{platform_dock_svg}

  <g filter="url(#txtShadow{idx})">
    <text x="24" y="88" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="21.5" font-weight="900" letter-spacing="0.4" fill="#ffffff">{name}</text>
    <rect x="24" y="95" width="58" height="2.4" fill="{accent}"/>
    <text x="24" y="117" font-family="'Segoe UI', Arial, sans-serif" font-size="13.6" font-weight="600" fill="#eef1ff">{esc(l1)}</text>
    <text x="24" y="136" font-family="'Segoe UI', Arial, sans-serif" font-size="13.6" font-weight="600" fill="#eef1ff">{esc(l2)}</text>
    <text x="24" y="155" font-family="'Segoe UI', Arial, sans-serif" font-size="13.6" font-weight="600" fill="#d4daf2">{esc(l3)}</text>
  </g>

  <text x="24" y="205" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" fill="{accent}">LAUNCH REPO</text>
  <text x="128" y="205" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#9ca4c2">// {meta_label}</text>
  <text x="348" y="206" font-family="'Consolas', monospace" font-size="17" font-weight="bold" fill="{accent}" filter="url(#cardGlow{idx})">&gt;&gt;
    <animate attributeName="x" values="344;358;344" dur="1.15s" repeatCount="indefinite"/>
  </text>
</svg>
"""
    return svg, card_url