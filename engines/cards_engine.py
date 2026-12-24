"""RABBiT PRODUCTIONS — Living 2K Flagship Project Card Engine."""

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
        if cat in ("employment", "career", "careers", "hr") or _has_word(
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
        if "rabbittv" in low_path:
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

    W, H = 760, 434
    GW, GH = 380, 217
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
    hi = ImageEnhance.Contrast(hi).enhance(1.08)
    hi = ImageEnhance.Color(hi).enhance(1.10)

    arr = np.array(hi, dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn = xx / float(W)
    yn = yy / float(H)

    left_shade = np.clip((xn - 0.14) / 0.56, 0.0, 1.0)
    left_shade = 0.28 + 0.72 * (left_shade ** 1.35)

    bot_shade = np.where(yn > 0.74, 1.0 - ((yn - 0.74) / 0.26) * 0.55, 1.0)
    top_shade = np.where(yn < 0.18, 0.78 + (yn / 0.18) * 0.22, 1.0)

    arr *= (left_shade * bot_shade * top_shade)[:, :, None]

    ac = np.array(hex_to_rgb(accent_hex), dtype=np.float32)
    seam_glow = np.clip(1.0 - xn / 0.22, 0.0, 1.0) ** 2.4 * 0.14
    arr += seam_glow[:, :, None] * ac[None, None, :]

    arr[0::3, :, :] *= 0.94

    base_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf_base = io.BytesIO()
    base_img.save(buf_base, format="JPEG", quality=86, optimize=True)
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
    right_mask = np.clip((gx / float(GW) - 0.28) / 0.24, 0.0, 1.0)
    energy *= right_mask

    glow_rgb = np.clip(larr * 1.38 + 16.0, 0, 255)
    glow_alpha = np.clip(energy ** 0.75 * 245.0, 0, 255)
    raw_glow = Image.fromarray(
        np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA"
    )
    halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.6))
    neon_layer = Image.alpha_composite(halo, raw_glow)

    buf_glow = io.BytesIO()
    neon_layer.save(buf_glow, format="PNG", optimize=True)
    glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")

    return base_b64, glow_b64


def make_card_fx_svg(fx, idx, accent, sec, tert):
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
    <ellipse cx="268" cy="112" rx="10" ry="30" stroke="{accent}" stroke-width="2.2" filter="url(#cardGlow{idx})" opacity="0">
      <animate attributeName="cx" values="296;212;176" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="rx" values="8;18;24" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="ry" values="24;54;68" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.92;0" dur="2.2s" repeatCount="indefinite"/>
    </ellipse>
    <ellipse cx="268" cy="112" rx="10" ry="30" stroke="#ffffff" stroke-width="1.4" opacity="0">
      <animate attributeName="cx" values="296;212;176" begin="1.1s" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="rx" values="8;18;24" begin="1.1s" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="ry" values="24;54;68" begin="1.1s" dur="2.2s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0;0.85;0" begin="1.1s" dur="2.2s" repeatCount="indefinite"/>
    </ellipse>
    <line x1="306" y1="112" x2="188" y2="112" stroke="{accent}" stroke-width="3" stroke-dasharray="28 110" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="0;138" dur="1.35s" repeatCount="indefinite"/>
    </line>
    <line x1="306" y1="112" x2="188" y2="112" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="16 122">
      <animate attributeName="stroke-dashoffset" values="0;138" dur="1.35s" repeatCount="indefinite"/>
    </line>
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
    tag_font = "10.5" if len(tag_raw) > 14 else "12"
    tag_poly_x1 = 186 if len(tag_raw) > 14 else 144
    tag_poly_x2 = 192 if len(tag_raw) > 14 else 150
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

    bg_path, fx = resolve_project_bg_and_fx(proj, idx, cfg)
    base_b64 = ""
    glow_b64 = ""
    if bg_path:
        try:
            base_b64, glow_b64 = prepare_card_layers(bg_path, accent)
            print(
                f"Card {idx} ({proj['name']}): wired living 2K art -> {os.path.basename(bg_path)} [fx={fx}]"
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
      <stop offset="52%" stop-color="#05060a" stop-opacity="0.52"/>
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

  <polygon points="24,20 {tag_poly_x1},20 {tag_poly_x2},26 {tag_poly_x2},42 24,42" fill="#06070d" fill-opacity="0.88" stroke="{accent}" stroke-opacity="0.72" stroke-width="1.1"/>
  <text x="30" y="35" font-family="'Consolas', monospace" font-size="{tag_font}" font-weight="bold" fill="{accent}">[{tag}]</text>

  <polygon points="244,20 374,20 374,42 238,42 238,26" fill="#05060b" fill-opacity="0.90" stroke="{tert}" stroke-opacity="0.85" stroke-width="1.2"/>
  <circle cx="251" cy="31" r="3.8" fill="{tert}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.35s" repeatCount="indefinite"/>
  </circle>
  <text x="313" y="35" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{tert}">{status_badge}</text>

  <g filter="url(#txtShadow{idx})">
    <text x="24" y="78" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="22" font-weight="900" letter-spacing="0.4" fill="#ffffff">{name}</text>
    <rect x="24" y="86" width="58" height="2.4" fill="{accent}"/>
    <text x="24" y="109" font-family="'Segoe UI', Arial, sans-serif" font-size="14" font-weight="600" fill="#eef1ff">{esc(l1)}</text>
    <text x="24" y="129" font-family="'Segoe UI', Arial, sans-serif" font-size="14" font-weight="600" fill="#eef1ff">{esc(l2)}</text>
    <text x="24" y="149" font-family="'Segoe UI', Arial, sans-serif" font-size="14" font-weight="600" fill="#d4daf2">{esc(l3)}</text>
  </g>

  <text x="24" y="205" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" fill="{accent}">LAUNCH REPO</text>
  <text x="128" y="205" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#9ca4c2">// {meta_label}</text>
  <text x="348" y="206" font-family="'Consolas', monospace" font-size="17" font-weight="bold" fill="{accent}" filter="url(#cardGlow{idx})">&gt;&gt;
    <animate attributeName="x" values="344;358;344" dur="1.15s" repeatCount="indefinite"/>
  </text>
</svg>
"""
    return svg, card_url
