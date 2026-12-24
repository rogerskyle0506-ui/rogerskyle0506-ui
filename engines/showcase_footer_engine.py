"""RABBiT PRODUCTIONS — Operator Showcase Portrait & Bunker Comms Footer Engine."""

import base64
import io
import math
import os

from profile_common import CANVAS_BG, _norm_key, clip, esc, find_asset_file, hex_to_rgb

def find_operator_assets():
    portrait = None
    overlay = None

    for folder in ("assets/source/branding", "assets"):
        p_cand = os.path.join(folder, "Rabbit.jpg")
        o_cand = os.path.join(folder, "Rabbit border mask overlay.png")
        if portrait is None and os.path.isfile(p_cand):
            portrait = p_cand
        if overlay is None and os.path.isfile(o_cand):
            overlay = o_cand

    for folder in ("assets/source/branding", "assets"):
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            low = fname.lower()
            full = os.path.join(folder, fname)
            if not os.path.isfile(full):
                continue
            if (
                overlay is None
                and low.endswith(".png")
                and any(k in low for k in ("mask", "border", "overlay"))
                and "halo" not in low
            ):
                overlay = full
            elif (
                portrait is None
                and low.endswith((".jpg", ".jpeg", ".png"))
                and "rabbit" in low
                and not any(
                    k in low
                    for k in (
                        "mask",
                        "border",
                        "overlay",
                        "video_bg",
                        "rabbittv",
                        "footer",
                        "contact",
                        "message",
                        "signal",
                        "player",
                        "logo",
                        "halo",
                    )
                )
            ):
                portrait = full

    return portrait, overlay


def _is_valid_image_file(path):
    if not path or not os.path.isfile(path):
        return False
    low = os.path.basename(path).lower()
    if low.endswith(
        (".svg", ".py", ".json", ".yml", ".yaml", ".md", ".txt", ".mp3", ".mp4", ".html")
    ):
        return False
    try:
        from PIL import Image

        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def find_footer_image(cfg):
    explicit = (cfg.get("footer_image") or "").strip()
    if explicit:
        found = find_asset_file(explicit)
        if _is_valid_image_file(found):
            return found

    for candidate in (
        "rabbit message.jpg",
        "rabbit message.png",
        "rabbit message.jpeg",
        "rabbit message.webp",
        "rabbit message",
        "rabbit_message.jpg",
        "rabbit_message.png",
        "rabbit-message.jpg",
        "footer_rabbit.jpg",
        "rabbit_footer.jpg",
        "contact_rabbit.jpg",
        "message_rabbit.jpg",
        "footer.jpg",
        "7685.jpg",
    ):
        found = find_asset_file(candidate)
        if _is_valid_image_file(found):
            return found

    for folder in ("assets/source/branding", "assets", "."):
        if not os.path.isdir(folder):
            continue
        entries = sorted(os.listdir(folder))
        for fname in entries:
            full = os.path.join(folder, fname)
            norm = _norm_key(fname)
            if "rabbit" in norm and "message" in norm and _is_valid_image_file(full):
                return full
        for fname in entries:
            full = os.path.join(folder, fname)
            norm = _norm_key(fname)
            if any(k in norm for k in ("message", "footer", "contact", "signal", "bunker")):
                if _is_valid_image_file(full):
                    return full

    return None


def prepare_footer_layers(img_path, theme):
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter

    W, H = 1568, 648
    GW, GH = 784, 324
    resample = getattr(Image, "Resampling", Image).LANCZOS

    c_main = np.array(hex_to_rgb(theme["video_main"]), dtype=np.float32)
    c_sec = np.array(hex_to_rgb(theme["secondary"]), dtype=np.float32)

    rng = np.random.default_rng(404)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.zeros((H, W, 3), dtype=np.float32)
    bg[:, :, 0] = 7.5
    bg[:, :, 1] = 8.5
    bg[:, :, 2] = 12.0
    bg += rng.normal(0.0, 2.8, (H, 1, 1)).astype(np.float32)
    bg += rng.normal(0.0, 2.0, (H, W, 1)).astype(np.float32)

    d_left = np.sqrt(((xx - 280.0) / 420.0) ** 2 + ((yy - 320.0) / 310.0) ** 2)
    bg += (np.clip(1.0 - d_left, 0.0, 1.0) ** 2.2 * 0.13)[:, :, None] * c_main[None, None, :]

    src = Image.open(img_path).convert("RGB")
    sw, sh = src.size

    crop_top = int(sh * 0.02)
    crop_bot = int(sh * 0.96)
    src_crop = src.crop((0, crop_top, sw, max(crop_top + 10, crop_bot)))
    cw, ch = src_crop.size

    scale_w = int(round(cw * (H / float(ch))))
    scale_w = min(scale_w, 720)
    portrait_hi = src_crop.resize((scale_w, H), resample)
    portrait_hi = ImageEnhance.Contrast(portrait_hi).enhance(1.07)
    portrait_hi = ImageEnhance.Color(portrait_hi).enhance(1.08)

    p_arr = np.array(portrait_hi, dtype=np.float32)
    x_start = W - scale_w

    blend = np.ones((H, scale_w), dtype=np.float32)
    fade_px = min(210, int(scale_w * 0.34))
    t = np.linspace(0.0, 1.0, fade_px, dtype=np.float32)
    blend[:, :fade_px] = 0.5 * (1.0 - np.cos(np.pi * t))[None, :]

    yn = yy / float(H)
    edge_v = np.where(yn > 0.86, 1.0 - ((yn - 0.86) / 0.14) * 0.42, 1.0)
    edge_v *= np.where(yn < 0.07, 0.82 + (yn / 0.07) * 0.18, 1.0)
    p_arr *= edge_v[:, :scale_w, None]

    region = bg[:, x_start:W, :]
    bg[:, x_start:W, :] = region * (1.0 - blend[:, :, None]) + p_arr * blend[:, :, None]

    seam_dist = np.abs(xx - (x_start + fade_px * 0.45)) / 140.0
    bg += (np.clip(1.0 - seam_dist, 0.0, 1.0) ** 2.4 * 0.08)[:, :, None] * c_sec[None, None, :]

    bg[0::3, :, :] *= 0.94

    base_img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), mode="RGB")
    buf_base = io.BytesIO()
    base_img.save(buf_base, format="JPEG", quality=88, optimize=True)
    base_b64 = base64.b64encode(buf_base.getvalue()).decode("ascii")

    p_lo_w = max(1, scale_w // 2)
    p_lo = portrait_hi.resize((p_lo_w, GH), resample)
    larr = np.array(p_lo, dtype=np.float32)
    max_c = larr.max(axis=2)
    min_c = larr.min(axis=2)
    chroma = max_c - min_c
    luma = 0.299 * larr[:, :, 0] + 0.587 * larr[:, :, 1] + 0.114 * larr[:, :, 2]

    neon_mask = np.clip((chroma - 48.0) / 100.0, 0.0, 1.0) * np.clip(
        (max_c - 125.0) / 95.0, 0.0, 1.0
    )

    gy, gx = np.mgrid[0:GH, 0:p_lo_w].astype(np.float32)
    in_sign_zone = ((gy < GH * 0.34) & (gx > p_lo_w * 0.38)).astype(np.float32)
    sign_core = np.clip((luma - 205.0) / 48.0, 0.0, 1.0) * in_sign_zone
    energy = np.maximum(neon_mask, sign_core * 0.95)

    fade_lo = max(1, fade_px // 2)
    t_lo = np.linspace(0.0, 1.0, fade_lo, dtype=np.float32)
    energy[:, :fade_lo] *= (0.5 * (1.0 - np.cos(np.pi * t_lo)))[None, :]

    glow_rgb = np.clip(larr * 1.42 + 18.0, 0, 255)
    glow_alpha = np.clip((energy ** 0.72) * 245.0, 0, 255)
    raw_glow = Image.fromarray(
        np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA"
    )
    halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.8))
    neon_patch = Image.alpha_composite(halo, raw_glow)

    full_glow = Image.new("RGBA", (GW, GH), (0, 0, 0, 0))
    full_glow.paste(neon_patch, (GW - p_lo_w, 0))

    buf_glow = io.BytesIO()
    full_glow.save(buf_glow, format="PNG", optimize=True)
    glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")

    return base_b64, glow_b64


def encode_portrait_b64(path, size=560):
    import numpy as np
    from PIL import Image

    resample = getattr(Image, "Resampling", Image).LANCZOS
    img = Image.open(path).convert("RGB")
    w, h = img.size
    side = min(w, h)
    x0 = (w - side) // 2
    y0 = int((h - side) * 0.24) if h > w else (h - side) // 2
    crop = img.crop((x0, y0, x0 + side, y0 + side)).resize((size, size), resample)

    arr = np.array(crop, dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dist = np.sqrt((xx - size / 2.0) ** 2 + (yy - size / 2.0) ** 2) / (size / 2.0)
    vig = np.clip(1.0 - np.maximum(0.0, dist - 0.72) * 0.95, 0.45, 1.0)
    arr *= vig[:, :, None]

    out_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    buf = io.BytesIO()
    out_img.save(buf, format="JPEG", quality=91, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def encode_neon_overlay_b64(path, size=620):
    import numpy as np
    from PIL import Image

    resample = getattr(Image, "Resampling", Image).LANCZOS
    img = Image.open(path).convert("RGBA").resize((size, size), resample)
    arr = np.array(img, dtype=np.float32)
    orig_a = arr[:, :, 3]

    has_real_alpha = float((orig_a < 25.0).mean()) > 0.12
    if not has_real_alpha:
        rgb = arr[:, :, :3]
        min_c = rgb.min(axis=2)
        max_c = rgb.max(axis=2)
        chroma = max_c - min_c
        darkness = 255.0 - max_c
        alpha_lin = (255.0 - min_c) / 255.0

        safe_a = np.maximum(alpha_lin, 0.02)[:, :, None]
        unblended = np.clip((rgb - 255.0 * (1.0 - safe_a)) / safe_a, 0.0, 255.0)

        is_ink = (darkness > 28.0) & (chroma < 72.0) & (max_c < 190.0)
        ink_w = np.clip(1.0 - chroma / 72.0, 0.0, 1.0) * 0.80
        steel = np.array([185.0, 226.0, 255.0], dtype=np.float32)
        unblended = np.where(
            is_ink[:, :, None],
            unblended * (1.0 - ink_w[:, :, None]) + steel * ink_w[:, :, None],
            unblended,
        )

        vivid = (chroma > 38.0)[:, :, None]
        unblended = np.where(
            vivid, np.clip(unblended * 0.82 + rgb * 0.18, 0.0, 255.0), unblended
        )

        alpha = np.where(
            alpha_lin < 0.045, 0.0, np.clip((alpha_lin ** 0.70) * 1.28, 0.0, 1.0)
        )

        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
        dist = np.sqrt((xx - size / 2.0) ** 2 + (yy - size / 2.0) ** 2) / float(size)
        hole_fade = np.clip((dist - 0.305) / 0.025, 0.0, 1.0)
        alpha *= hole_fade

        out_arr = np.dstack([unblended, alpha * 255.0]).clip(0, 255).astype(np.uint8)
        img = Image.fromarray(out_arr, mode="RGBA")

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def make_operator_showcase_svg(cfg, state, theme):
    portrait_path, overlay_path = find_operator_assets()
    if not portrait_path and not overlay_path:
        print("No Rabbit.jpg or overlay mask found in assets/; skipping operator showcase.")
        return None

    portrait_b64 = encode_portrait_b64(portrait_path) if portrait_path else ""
    overlay_b64 = encode_neon_overlay_b64(overlay_path) if overlay_path else ""

    v_main = theme["video_main"]
    v_hot = theme["video_hot"]
    v_dim = theme["video_dim"]
    v_sec = theme["secondary"]
    user_handle = esc(cfg["username"])
    location = esc(clip(cfg.get("location", "ONTARIO // CA"), 18).upper())
    mode_lbl = esc(theme["label"])
    overrides = int(state.get("override_count", 0))

    portrait_tag = ""
    if portrait_b64:
        portrait_tag = (
            f'<g clip-path="url(#opCircleClip)">'
            f'<image x="252" y="72" width="296" height="296" preserveAspectRatio="xMidYMid slice" '
            f'href="data:image/jpeg;base64,{portrait_b64}" '
            f'xlink:href="data:image/jpeg;base64,{portrait_b64}"/>'
            f'<circle cx="400" cy="220" r="147" fill="none" stroke="{v_main}" stroke-width="5" stroke-opacity="0.35"/>'
            f"</g>"
        )

    overlay_tag = ""
    if overlay_b64:
        overlay_tag = (
            f'<g filter="url(#opNeonBoost)">'
            f'<image x="200" y="20" width="400" height="400" preserveAspectRatio="xMidYMid meet" '
            f'href="data:image/png;base64,{overlay_b64}" '
            f'xlink:href="data:image/png;base64,{overlay_b64}">'
            f'<animate attributeName="opacity" values="1;0.96;1;0.84;1;0.98;1" keyTimes="0;0.42;0.45;0.48;0.51;0.88;1" dur="4.2s" repeatCount="indefinite"/>'
            f"</image>"
            f"</g>"
        )

    hazards = []
    for hx in range(36, 760, 20):
        col = v_dim if (hx < 130 or hx > 660) else "#1b1d28"
        hazards.append(
            f'<polygon points="{hx},12 {hx+9},12 {hx+4},19 {hx-5},19" fill="{col}"/>'
            f'<polygon points="{hx},421 {hx+9},421 {hx+4},428 {hx-5},428" fill="{col}"/>'
        )

    ticks = []
    for deg in range(0, 360, 10):
        rad = math.radians(deg)
        r0 = 199 if deg % 30 == 0 else 202
        r1 = 208
        x0 = 400 + math.cos(rad) * r0
        y0 = 220 + math.sin(rad) * r0
        x1 = 400 + math.cos(rad) * r1
        y1 = 220 + math.sin(rad) * r1
        tc = v_main if deg % 90 == 0 else ("#3d4358" if deg % 30 == 0 else "#232736")
        tw = "2" if deg % 90 == 0 else "1"
        ticks.append(
            f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{tc}" stroke-width="{tw}"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="440" viewBox="0 0 800 440">
  <defs>
    <radialGradient id="opChamber" cx="50%" cy="50%" r="60%">
      <stop offset="0%" stop-color="{v_dim}" stop-opacity="0.45"/>
      <stop offset="52%" stop-color="#0b0c13" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="#050609" stop-opacity="1"/>
    </radialGradient>

    <linearGradient id="opScan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{v_main}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{v_main}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{v_main}" stop-opacity="0"/>
    </linearGradient>

    <pattern id="opGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#1b1f2d" stroke-width="0.8"/>
    </pattern>

    <pattern id="opCrt" width="4" height="4" patternUnits="userSpaceOnUse">
      <line x1="0" y1="0" x2="4" y2="0" stroke="#000000" stroke-opacity="0.32" stroke-width="1"/>
    </pattern>

    <clipPath id="opCircleClip">
      <circle cx="400" cy="220" r="147"/>
    </clipPath>

    <filter id="opBoltGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.5" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>

    <filter id="opSecGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.5" flood-color="{v_sec}" flood-opacity="0.95"/>
    </filter>

    <filter id="opNeonBoost" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="{v_main}" flood-opacity="0.45"/>
    </filter>
  </defs>

  <rect width="800" height="440" fill="{CANVAS_BG}"/>

  <polygon points="22,6 778,6 794,22 794,418 778,434 22,434 6,418 6,22" fill="url(#opChamber)" stroke="#323748" stroke-width="2"/>
  <polygon points="24,10 776,10 790,24 790,416 776,430 24,430 10,416 10,24" fill="url(#opGrid)"/>
  <polygon points="24,10 776,10 790,24 790,416 776,430 24,430 10,416 10,24" fill="url(#opCrt)"/>
  <polygon points="24,10 776,10 790,24 790,416 776,430 24,430 10,416 10,24" fill="none" stroke="{v_dim}" stroke-width="1.5"/>

  {''.join(hazards)}

  <rect x="12" y="-70" width="776" height="64" fill="url(#opScan)">
    <animate attributeName="y" values="-70;450" dur="5.2s" repeatCount="indefinite"/>
  </rect>

  <g fill="#12141c" stroke="#4a5168" stroke-width="1.4">
    <circle cx="24" cy="28" r="5"/><line x1="21" y1="25" x2="27" y2="31"/>
    <circle cx="776" cy="28" r="5"/><line x1="773" y1="25" x2="779" y2="31"/>
    <circle cx="24" cy="412" r="5"/><line x1="21" y1="409" x2="27" y2="415"/>
    <circle cx="776" cy="412" r="5"/><line x1="773" y1="409" x2="779" y2="415"/>
  </g>

  <g fill="none" stroke="#242838" stroke-width="2">
    <polyline points="184,116 218,116 236,134"/>
    <polyline points="184,220 202,220"/>
    <polyline points="184,324 218,324 236,306"/>
    <polyline points="616,116 582,116 564,134"/>
    <polyline points="616,220 598,220"/>
    <polyline points="616,324 582,324 564,306"/>
  </g>

  <g fill="none" stroke-width="2.2" stroke-linecap="round">
    <polyline points="184,116 218,116 236,134" stroke="{v_sec}" stroke-dasharray="14 66" filter="url(#opSecGlow)">
      <animate attributeName="stroke-dashoffset" values="80;0" dur="1.7s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="184,220 206,220" stroke="{v_main}" stroke-dasharray="10 30" filter="url(#opBoltGlow)">
      <animate attributeName="stroke-dashoffset" values="40;0" dur="1.2s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="184,324 218,324 236,306" stroke="{v_main}" stroke-dasharray="14 66" filter="url(#opBoltGlow)">
      <animate attributeName="stroke-dashoffset" values="80;0" dur="2.0s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="616,116 582,116 564,134" stroke="{v_main}" stroke-dasharray="14 66" filter="url(#opBoltGlow)">
      <animate attributeName="stroke-dashoffset" values="80;0" dur="1.8s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="616,220 594,220" stroke="{v_sec}" stroke-dasharray="10 30" filter="url(#opSecGlow)">
      <animate attributeName="stroke-dashoffset" values="40;0" dur="1.3s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="616,324 582,324 564,306" stroke="{v_sec}" stroke-dasharray="14 66" filter="url(#opSecGlow)">
      <animate attributeName="stroke-dashoffset" values="80;0" dur="2.1s" repeatCount="indefinite"/>
    </polyline>
  </g>

  <polygon points="24,42 174,42 184,52 184,388 174,398 24,398 18,392 18,48" fill="#07080e" stroke="#2c3144" stroke-width="1.5"/>
  <rect x="18" y="48" width="4" height="344" fill="{v_main}"/>
  <text x="32" y="68" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_main}">// OPERATOR_ID</text>
  <line x1="30" y1="78" x2="172" y2="78" stroke="#1e2230" stroke-width="1"/>

  <text x="32" y="102" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">CALLSIGN</text>
  <text x="32" y="120" font-family="'Segoe UI', Arial Black, sans-serif" font-size="14.5" font-weight="900" fill="#ffffff">ROGER RABBiT</text>

  <text x="32" y="146" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">HANDLE</text>
  <text x="32" y="163" font-family="'Consolas', monospace" font-size="11" font-weight="bold" fill="{v_sec}">@{user_handle}</text>

  <text x="32" y="189" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">DIVISION</text>
  <text x="32" y="206" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#e6eaf8">ONE-MAN ARMY</text>

  <text x="32" y="232" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">SECTOR</text>
  <text x="32" y="249" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#e6eaf8">{location}</text>

  <text x="32" y="275" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">CLEARANCE</text>
  <text x="32" y="292" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_main}">ROOT // 0x7F</text>

  <line x1="30" y1="308" x2="172" y2="308" stroke="#1e2230" stroke-width="1"/>
  <text x="32" y="325" font-family="'Consolas', monospace" font-size="10" font-weight="bold" fill="#8c94b0">CORE VOLTAGE</text>
  <g transform="translate(32, 336)">
    <rect x="0" y="0" width="138" height="44" fill="#040508" stroke="#222636" stroke-width="1"/>
    <rect x="8" y="24" width="8" height="14" fill="{v_main}"><animate attributeName="height" values="10;30;14;26;10" dur="1.1s" repeatCount="indefinite"/><animate attributeName="y" values="28;8;24;12;28" dur="1.1s" repeatCount="indefinite"/></rect>
    <rect x="22" y="18" width="8" height="20" fill="{v_main}"><animate attributeName="height" values="24;10;32;16;24" dur="0.9s" repeatCount="indefinite"/><animate attributeName="y" values="14;28;6;22;14" dur="0.9s" repeatCount="indefinite"/></rect>
    <rect x="36" y="14" width="8" height="24" fill="{v_hot}"><animate attributeName="height" values="16;34;12;28;16" dur="1.3s" repeatCount="indefinite"/><animate attributeName="y" values="22;4;26;10;22" dur="1.3s" repeatCount="indefinite"/></rect>
    <rect x="50" y="22" width="8" height="16" fill="{v_main}"><animate attributeName="height" values="28;14;22;32;28" dur="1.0s" repeatCount="indefinite"/><animate attributeName="y" values="10;24;16;6;10" dur="1.0s" repeatCount="indefinite"/></rect>
    <rect x="64" y="16" width="8" height="22" fill="{v_sec}"><animate attributeName="height" values="12;28;18;30;12" dur="1.2s" repeatCount="indefinite"/><animate attributeName="y" values="26;10;20;8;26" dur="1.2s" repeatCount="indefinite"/></rect>
    <rect x="78" y="20" width="8" height="18" fill="{v_main}"><animate attributeName="height" values="30;16;26;12;30" dur="0.95s" repeatCount="indefinite"/><animate attributeName="y" values="8;22;12;26;8" dur="0.95s" repeatCount="indefinite"/></rect>
    <rect x="92" y="26" width="8" height="12" fill="{v_main}"><animate attributeName="height" values="14;32;18;24;14" dur="1.15s" repeatCount="indefinite"/><animate attributeName="y" values="24;6;20;14;24" dur="1.15s" repeatCount="indefinite"/></rect>
    <rect x="106" y="18" width="8" height="20" fill="{v_hot}"><animate attributeName="height" values="22;12;30;18;22" dur="1.05s" repeatCount="indefinite"/><animate attributeName="y" values="16;26;8;20;16" dur="1.05s" repeatCount="indefinite"/></rect>
    <rect x="120" y="22" width="8" height="16" fill="{v_sec}"><animate attributeName="height" values="18;28;10;26;18" dur="1.25s" repeatCount="indefinite"/><animate attributeName="y" values="20;10;28;12;20" dur="1.25s" repeatCount="indefinite"/></rect>
  </g>

  <polygon points="626,42 776,42 782,48 782,392 776,398 626,398 616,388 616,52" fill="#07080e" stroke="#2c3144" stroke-width="1.5"/>
  <rect x="778" y="48" width="4" height="344" fill="{v_sec}"/>
  <text x="630" y="68" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_sec}">// CORE_TELEMETRY</text>
  <line x1="628" y1="78" x2="770" y2="78" stroke="#1e2230" stroke-width="1"/>

  <text x="630" y="102" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">ENGINE</text>
  <text x="630" y="120" font-family="'Segoe UI', Arial Black, sans-serif" font-size="13.5" font-weight="900" fill="#ffffff">PYTHON // LIVE</text>

  <text x="630" y="146" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">ACTIVE RIG</text>
  <text x="630" y="163" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_main}">{mode_lbl}</text>

  <text x="630" y="189" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">SPEC</text>
  <text x="630" y="206" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#e6eaf8">ZERO BLOAT</text>

  <text x="630" y="232" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">THEME VAULT</text>
  <text x="630" y="249" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_sec}">4-MODE INSTANT</text>

  <text x="630" y="275" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">PROTOCOL</text>
  <text x="630" y="292" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#e6eaf8">ENCRYPTED</text>

  <line x1="628" y1="308" x2="770" y2="308" stroke="#1e2230" stroke-width="1"/>
  <text x="630" y="325" font-family="'Consolas', monospace" font-size="10" font-weight="bold" fill="#8c94b0">SIGNAL TRACE</text>
  <g transform="translate(630, 336)">
    <rect x="0" y="0" width="138" height="44" fill="#040508" stroke="#222636" stroke-width="1"/>
    <line x1="2" y1="22" x2="136" y2="22" stroke="#151824" stroke-width="1"/>
    <polyline points="4,22 22,22 30,8 38,36 46,16 54,28 62,22 86,22 94,10 102,34 110,18 118,22 134,22" fill="none" stroke="{v_sec}" stroke-width="2" stroke-dasharray="180" filter="url(#opSecGlow)">
      <animate attributeName="stroke-dashoffset" values="180;0;-180" dur="2.4s" repeatCount="indefinite"/>
    </polyline>
  </g>

  <circle cx="400" cy="220" r="206" fill="#05060a" stroke="#1e2232" stroke-width="1.5"/>
  {''.join(ticks)}

  <circle cx="400" cy="220" r="176" fill="none" stroke="{v_main}" stroke-width="2" opacity="0.5">
    <animate attributeName="r" values="172;208" dur="2.6s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.65;0" dur="2.6s" repeatCount="indefinite"/>
  </circle>

  <g>
    <circle cx="400" cy="220" r="196" fill="none" stroke="{v_main}" stroke-width="2.2" stroke-dasharray="58 44 16 44" opacity="0.82" filter="url(#opBoltGlow)"/>
    <animateTransform attributeName="transform" type="rotate" from="0 400 220" to="360 400 220" dur="22s" repeatCount="indefinite"/>
  </g>
  <g>
    <circle cx="400" cy="220" r="203" fill="none" stroke="{v_sec}" stroke-width="1.6" stroke-dasharray="32 76 12 76" opacity="0.78" filter="url(#opSecGlow)"/>
    <animateTransform attributeName="transform" type="rotate" from="360 400 220" to="0 400 220" dur="16s" repeatCount="indefinite"/>
  </g>

  {portrait_tag}
  {overlay_tag}

  <g fill="none" stroke-linecap="round" stroke-linejoin="round">
    <g filter="url(#opSecGlow)" opacity="0">
      <polyline points="264,84 286,74 294,58 322,52 338,38 368,36" stroke="{v_sec}" stroke-width="3"/>
      <polyline points="264,84 286,74 294,58 322,52 338,38 368,36" stroke="#ffffff" stroke-width="1.2"/>
      <animate attributeName="opacity" values="0;0;1;0.15;1;0;0" keyTimes="0;0.18;0.20;0.22;0.24;0.28;1" dur="3.1s" repeatCount="indefinite"/>
    </g>

    <g filter="url(#opBoltGlow)" opacity="0">
      <polyline points="434,34 462,44 476,34 504,56 516,74 538,86" stroke="{v_main}" stroke-width="3"/>
      <polyline points="434,34 462,44 476,34 504,56 516,74 538,86" stroke="#ffffff" stroke-width="1.2"/>
      <animate attributeName="opacity" values="0;0;1;0;0.9;0;0" keyTimes="0;0.54;0.56;0.58;0.60;0.64;1" dur="2.7s" repeatCount="indefinite"/>
    </g>

    <g filter="url(#opBoltGlow)" opacity="0">
      <polyline points="204,166 218,184 206,204 220,226 208,248 218,274" stroke="{v_main}" stroke-width="2.8"/>
      <polyline points="204,166 218,184 206,204 220,226 208,248 218,274" stroke="#ffffff" stroke-width="1.1"/>
      <animate attributeName="opacity" values="0;0;0.95;0.1;1;0;0" keyTimes="0;0.34;0.36;0.38;0.40;0.44;1" dur="3.6s" repeatCount="indefinite"/>
    </g>

    <g filter="url(#opSecGlow)" opacity="0">
      <polyline points="596,164 582,188 594,208 580,232 592,254 582,278" stroke="{v_sec}" stroke-width="2.8"/>
      <polyline points="596,164 582,188 594,208 580,232 592,254 582,278" stroke="#ffffff" stroke-width="1.1"/>
      <animate attributeName="opacity" values="0;0;1;0.2;0.9;0;0" keyTimes="0;0.72;0.74;0.76;0.78;0.82;1" dur="2.9s" repeatCount="indefinite"/>
    </g>

    <g filter="url(#opBoltGlow)" opacity="0">
      <polyline points="304,386 336,396 356,386 392,402 426,390 456,398 494,386" stroke="{v_main}" stroke-width="2.6"/>
      <polyline points="304,386 336,396 356,386 392,402 426,390 456,398 494,386" stroke="#ffffff" stroke-width="1"/>
      <animate attributeName="opacity" values="0;0;1;0;1;0;0" keyTimes="0;0.82;0.84;0.86;0.88;0.92;1" dur="4.0s" repeatCount="indefinite"/>
    </g>
  </g>
</svg>
"""


def make_footer_svg(cfg, theme):
    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]
    v_dim = theme["video_dim"]
    user_handle = esc(cfg["username"])

    footer_img_path = find_footer_image(cfg)
    base_b64 = ""
    glow_b64 = ""
    if footer_img_path:
        try:
            base_b64, glow_b64 = prepare_footer_layers(footer_img_path, theme)
            print(f"Footer comms bay: wired living bunker art -> {footer_img_path}")
        except Exception as e:
            print(f"Footer image note ({footer_img_path}): {e}")
    else:
        print("Footer comms bay: no rabbit message image found; using dark steel fallback.")

    outer_pts = "22,6 778,6 794,22 794,318 778,334 22,334 6,318 6,22"
    inner_pts = "24,9 776,9 791,24 791,316 776,331 24,331 9,316 9,24"

    hazards = []
    for hx in range(36, 760, 20):
        col = v_dim if (hx < 130 or hx > 660) else "#1b1d28"
        hazards.append(
            f'<polygon points="{hx},11 {hx+9},11 {hx+4},17 {hx-5},17" fill="{col}"/>'
            f'<polygon points="{hx},323 {hx+9},323 {hx+4},329 {hx-5},329" fill="{col}"/>'
        )

    if base_b64:
        art_block = f"""
    <image x="8" y="8" width="784" height="324" preserveAspectRatio="xMidYMid slice"
           href="data:image/jpeg;base64,{base_b64}"
           xlink:href="data:image/jpeg;base64,{base_b64}"/>
    <image x="8" y="8" width="784" height="324" preserveAspectRatio="xMidYMid slice"
           href="data:image/png;base64,{glow_b64}"
           xlink:href="data:image/png;base64,{glow_b64}">
      <animate attributeName="opacity" values="0.40;1;0.62;1;0.24;0.96;0.40" keyTimes="0;0.22;0.44;0.50;0.54;0.78;1" dur="3.8s" repeatCount="indefinite"/>
    </image>
    <g fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#ftSecGlow)" opacity="0">
      <polyline points="638,44 662,38 688,36 720,40 748,50" stroke="{v_sec}" stroke-width="2.4"/>
      <polyline points="638,44 662,38 688,36 720,40 748,50" stroke="#ffffff" stroke-width="1"/>
      <animate attributeName="opacity" values="0;0;1;0.15;0.95;0;0" keyTimes="0;0.30;0.32;0.34;0.36;0.41;1" dur="4.1s" repeatCount="indefinite"/>
    </g>
    <rect x="8" y="8" width="540" height="324" fill="url(#ftLeftVeil)"/>"""
    else:
        art_block = """
    <rect x="8" y="8" width="784" height="324" fill="url(#ftFallback)"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="340" viewBox="0 0 800 340">
  <defs>
    <radialGradient id="ftFallback" cx="76%" cy="50%" r="65%">
      <stop offset="0%" stop-color="{v_dim}" stop-opacity="0.55"/>
      <stop offset="60%" stop-color="#0a0b12" stop-opacity="0.98"/>
      <stop offset="100%" stop-color="#05060a" stop-opacity="1"/>
    </radialGradient>

    <linearGradient id="ftLeftVeil" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#05060b" stop-opacity="0.90"/>
      <stop offset="68%" stop-color="#05060b" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#05060b" stop-opacity="0"/>
    </linearGradient>

    <linearGradient id="ftBtnGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{v_main}"/>
      <stop offset="50%" stop-color="{v_sec}"/>
      <stop offset="100%" stop-color="{v_tert}"/>
    </linearGradient>

    <linearGradient id="ftScan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{v_sec}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{v_sec}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{v_sec}" stop-opacity="0"/>
    </linearGradient>

    <pattern id="ftGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#1b2030" stroke-opacity="0.45" stroke-width="0.8"/>
    </pattern>

    <clipPath id="ftClip">
      <polygon points="{inner_pts}"/>
    </clipPath>

    <filter id="ftMainGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.4" flood-color="{v_main}" flood-opacity="0.95"/>
    </filter>

    <filter id="ftSecGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feDropShadow dx="0" dy="0" stdDeviation="3.4" flood-color="{v_sec}" flood-opacity="0.95"/>
    </filter>

    <filter id="ftTxtShadow" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#000000" flood-opacity="0.98"/>
    </filter>
  </defs>

  <rect width="800" height="340" fill="{CANVAS_BG}"/>

  <g clip-path="url(#ftClip)">
    {art_block}

    <rect x="8" y="8" width="490" height="324" fill="url(#ftGrid)"/>

    <rect x="8" y="-56" width="784" height="52" fill="url(#ftScan)">
      <animate attributeName="y" values="-56;346" dur="5.8s" repeatCount="indefinite"/>
    </rect>

    <g fill="none" stroke="#222738" stroke-width="1.6">
      <polyline points="452,82 486,82 504,100 546,100"/>
      <polyline points="452,258 486,258 504,240 546,240"/>
    </g>
    <g fill="none" stroke-width="2" stroke-linecap="round">
      <polyline points="452,82 486,82 504,100 546,100" stroke="{v_sec}" stroke-dasharray="18 90" filter="url(#ftSecGlow)">
        <animate attributeName="stroke-dashoffset" values="108;0" dur="1.7s" repeatCount="indefinite"/>
      </polyline>
      <polyline points="452,258 486,258 504,240 546,240" stroke="{v_main}" stroke-dasharray="18 90" filter="url(#ftMainGlow)">
        <animate attributeName="stroke-dashoffset" values="108;0" dur="2.1s" repeatCount="indefinite"/>
      </polyline>
    </g>
  </g>

  {''.join(hazards)}

  <polygon points="{outer_pts}" fill="none" stroke="#30364a" stroke-width="2.4"/>
  <polygon points="{inner_pts}" fill="none" stroke="{v_dim}" stroke-width="1.4"/>

  <polygon points="{outer_pts}" fill="none" stroke="{v_main}" stroke-width="2.6" stroke-dasharray="96 2080" filter="url(#ftMainGlow)">
    <animate attributeName="stroke-dashoffset" values="2176;0" dur="4.6s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{outer_pts}" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="32 2144">
    <animate attributeName="stroke-dashoffset" values="2176;0" dur="4.6s" repeatCount="indefinite"/>
  </polygon>

  <polygon points="6,24 13,17 13,323 6,316" fill="{v_main}"/>

  <g fill="#10121b" stroke="#505872" stroke-width="1.2">
    <circle cx="22" cy="24" r="4.5"/><line x1="19" y1="21" x2="25" y2="27"/>
    <circle cx="778" cy="24" r="4.5"/><line x1="775" y1="21" x2="781" y2="27"/>
    <circle cx="22" cy="316" r="4.5"/><line x1="19" y1="313" x2="25" y2="319"/>
    <circle cx="778" cy="316" r="4.5"/><line x1="775" y1="313" x2="781" y2="319"/>
  </g>

  <polygon points="32,36 276,36 284,44 284,64 32,64" fill="#06070d" fill-opacity="0.90" stroke="{v_sec}" stroke-opacity="0.80" stroke-width="1.2"/>
  <circle cx="48" cy="50" r="4.5" fill="{v_tert}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.2s" repeatCount="indefinite"/>
  </circle>
  <text x="62" y="55" font-family="'Consolas', monospace" font-size="12.5" font-weight="bold" fill="{v_sec}">DIRECT_UPLINK // SIGNAL OPEN</text>

  <g filter="url(#ftTxtShadow)">
    <text x="32" y="106" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="33" font-weight="900" letter-spacing="1.2" fill="#ffffff">SEND RABBiT A MESSAGE</text>
    <rect x="32" y="116" width="124" height="3.2" fill="{v_main}" filter="url(#ftMainGlow)"/>
    <text x="32" y="146" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{v_sec}">CUSTOM APPS // WIN7 PATCHERS // COLLABS</text>
    <text x="32" y="172" font-family="'Segoe UI', Arial, sans-serif" font-size="14.5" fill="#dde2f8">Direct line straight to Roger Rabbit (@{user_handle}).</text>
    <text x="32" y="193" font-family="'Segoe UI', Arial, sans-serif" font-size="14.5" fill="#b4bcd8">Zero middlemen. Tell me what you want built or fixed.</text>
  </g>

  <rect x="32" y="210" width="418" height="30" fill="#04050a" fill-opacity="0.88" stroke="#22283a" stroke-width="1"/>
  <text x="44" y="229" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#8b94b4">TX_LINE</text>
  <polyline points="110,225 148,225 160,215 170,235 182,218 194,232 206,225 258,225 270,214 280,236 292,219 304,230 316,225 388,225 400,216 410,234 422,225 442,225" fill="none" stroke="{v_tert}" stroke-width="2" stroke-dasharray="360" filter="url(#ftSecGlow)">
    <animate attributeName="stroke-dashoffset" values="360;0;-360" dur="2.8s" repeatCount="indefinite"/>
  </polyline>

  <polygon points="32,254 440,254 450,264 450,302 42,302 32,292" fill="#0c0914" stroke="url(#ftBtnGrad)" stroke-width="2.2" filter="url(#ftMainGlow)"/>
  <polygon points="32,254 42,254 42,302 32,292" fill="{v_main}"/>
  <text x="58" y="284" font-family="'Consolas', monospace" font-size="15.5" font-weight="bold" fill="#ffffff">▶ CLICK TO SEND DIRECT SIGNAL</text>
  <text x="404" y="285" font-family="'Consolas', monospace" font-size="20" font-weight="bold" fill="{v_tert}">&gt;&gt;
    <animate attributeName="x" values="398;414;398" dur="1.1s" repeatCount="indefinite"/>
  </text>
</svg>
"""
