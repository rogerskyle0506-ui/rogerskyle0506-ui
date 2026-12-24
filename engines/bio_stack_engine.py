"""RABBiT PRODUCTIONS — Top Manifesto Intro & 1:1 Dual-Bay Tech Stack / About Engine."""

import base64
import io
import os

from profile_common import CANVAS_BG, _norm_key, clip, esc, extract_neon_glow_b64

_INTRO_BIO_CACHE = {}
_STACK_ABOUT_CACHE = {}


def _find_stack_about_asset(target_keys):
    """Locate IntroBioChassis.jpg, StackAboutChassis2.jpg, or StackPillPlate.png across source/hud, assets, or root (priority-ordered)."""
    search_dirs = ("assets/source/hud", "assets/source", "assets", ".")
    valid_exts = (".png", ".jpg", ".jpeg", ".webp")
    candidates = []
    for folder in search_dirs:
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


def _build_intro_bio_plates():
    """
    Prepares the 2x Retina (1600x400) IntroBioChassis.jpg wrapper and extracts
    pixel-level cyan/magenta neon energy via NumPy so the outer armor rails breathe organically.
    Cached across all 4 theme vaults.
    """
    cache_key = "intro_bio_v1"
    if cache_key in _INTRO_BIO_CACHE:
        return _INTRO_BIO_CACHE[cache_key]

    chassis_path = _find_stack_about_asset(
        ("introbiochassis", "introchassis", "manifestointro", "biobannerchassis", "introbanner")
    )
    if not chassis_path:
        _INTRO_BIO_CACHE[cache_key] = None
        return None

    try:
        from PIL import Image, ImageOps, ImageEnhance, ImageFilter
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

    result = {
        "base_b64": base_b64,
        "glow_b64": glow_b64,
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

        glow_layer = ""
        if glow_b64:
            glow_layer = f"""
  <image href="data:image/png;base64,{glow_b64}" x="0" y="0" width="800" height="200" opacity="0.55">
    <animate attributeName="opacity" values="0.32;0.88;0.42;0.78;0.32" dur="4.4s" repeatCount="indefinite"/>
  </image>"""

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
      <feGaussianBlur stdDeviation="2.0" result="blur"/>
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

    <!-- Header telemetry row -->
    <circle cx="58" cy="52" r="3.6" fill="{c1}" filter="url(#ibGlow)">
      <animate attributeName="opacity" values="0.4;1;0.4" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="69" y="56" font-family="'Consolas', 'Courier New', monospace" font-size="11" font-weight="bold" letter-spacing="1.2" fill="{c2}">RABBiT PRODUCTIONS // SOLO DEVELOPER MANIFESTO</text>
    <text x="744" y="56" text-anchor="end" font-family="'Consolas', 'Courier New', monospace" font-size="9.5" font-weight="bold" letter-spacing="0.9" fill="{c3}">LOCAL-FIRST // ZERO SUBS // PRACTICAL OWNERSHIP</text>

    <!-- Accent hairline -->
    <rect x="54" y="64" width="690" height="1.4" rx="0.7" fill="url(#ibRuleGrad)"/>

    <!-- Core Manifesto Hook -->
    <text x="54" y="94" font-family="'Segoe UI', Arial Black, sans-serif" font-size="16.2" font-weight="900" letter-spacing="0.55" fill="#ffffff" filter="url(#ibTitleGlow)">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY GETS TO TURN IT OFF.</text>

    <!-- Intro Summary -->
    <text x="54" y="121" font-family="'Segoe UI', Arial, sans-serif" font-size="12.4" fill="#e2e8f0">I'm <tspan fill="#ffffff" font-weight="700">Rabbit</tspan> — the solo developer behind <tspan fill="{c1}" font-weight="700">Rabbit Productions</tspan>. No shareholders, no subscription traps, and no remote kill switches.</text>
    <text x="54" y="143" font-family="'Segoe UI', Arial, sans-serif" font-size="12.4" fill="#cbd5e1">Built to return hardware, software, and data power back to the person holding the device.<tspan fill="{c2}" font-weight="700">  ▸ Full story &amp; rules below.</tspan></text>
  </g>
</svg>
"""

    # Clean vector fallback if IntroBioChassis.jpg has not been uploaded yet
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="170" viewBox="0 0 800 170">
  <rect width="800" height="170" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="158" rx="14" fill="#0d0d17" stroke="{c1}" stroke-width="2"/>
  <circle cx="28" cy="34" r="4" fill="{c1}"/>
  <text x="40" y="38" font-family="'Consolas', monospace" font-size="12" font-weight="bold" letter-spacing="1.2" fill="{c2}">RABBiT PRODUCTIONS // SOLO DEVELOPER MANIFESTO</text>
  <line x1="24" y1="50" x2="776" y2="50" stroke="#222238" stroke-width="1.5"/>
  <text x="24" y="82" font-family="'Segoe UI', Arial Black, sans-serif" font-size="17" font-weight="900" fill="#ffffff">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY GETS TO TURN IT OFF.</text>
  <text x="24" y="112" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">I'm Rabbit — the solo developer behind Rabbit Productions. No shareholders, no subscription traps, and no remote kill switches.</text>
  <text x="24" y="136" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="{c3}">Built to return hardware, software, and data power back to the person holding the device.  ▸ Full story &amp; rules below.</text>
</svg>
"""


def _build_stack_about_plates(pill_coords):
    """
    Mounts up to 9 instances of StackPillPlate.png directly onto the 2x Retina (1600x1600)
    1:1 dual-bay StackAboutChassis2.jpg canvas (35% upper bay / 65% lower bay) and extracts
    pixel-level neon energy via NumPy so all outer armor rails and pill bezels breathe
    organically. Cached across all 4 theme vaults.
    """
    cache_key = ("v17_7_square_dual_bay", tuple(pill_coords))
    if cache_key in _STACK_ABOUT_CACHE:
        return _STACK_ABOUT_CACHE[cache_key]

    chassis_path = _find_stack_about_asset(("stackaboutchassis2", "stackaboutchassis", "stackchassis", "techstackchassis"))
    if not chassis_path:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    try:
        from PIL import Image, ImageOps, ImageEnhance, ImageFilter
    except ImportError:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    W2, H2 = 1600, 1600  # 2x Retina for 800x800 (1:1) dual-bay viewBox

    try:
        base_rgba = Image.open(chassis_path).convert("RGBA")
        base_rgba = ImageOps.fit(base_rgba, (W2, H2), method=resample)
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

    result = {
        "base_b64": base_b64,
        "glow_b64": glow_b64,
        "has_pill_plate": has_pill_plate,
        "chassis_path": chassis_path,
        "pill_path": pill_path,
    }
    _STACK_ABOUT_CACHE[cache_key] = result
    print(
        f"Live Stack & About HUD (1:1 Dual-Bay): wired 2K chassis -> {chassis_path}"
        + (f" + 9x {pill_path}" if has_pill_plate else "")
    )
    return result


def make_stack_about_svg(cfg, theme):
    stack = cfg.get("stack", [])[:9]
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]
    colors = [c1, c2, c3]

    # Calibrated 3x3 pill grid inside 1:1 StackAboutChassis2.jpg upper tactical bay (x=52..748, y=64..232)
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
                # LED socket dead-center at x = 12.2% of tight StackPillPlate.png (px + 26.6), y = 50% (py + 19.0)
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
      <rect x="52" y="298" width="696" height="436" rx="6"/>
    </clipPath>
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
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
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
    <circle cx="614" cy="78" r="3.4" fill="{c1}">
      <animate attributeName="opacity" values="0.35;1;0.35" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="624" y="82" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" letter-spacing="1" fill="{c3}">{mod_count} MODULES // ARMED</text>

    <!-- 3x3 Live Tech Stack Modules -->
{pills_joined}

    <!-- Center divider laser pulse riding the glowing horizontal rail at y=266 -->
    <rect x="86" y="265" width="140" height="2.4" rx="1.2" fill="{c1}" opacity="0.9" filter="url(#saGlow)">
      <animate attributeName="x" values="86;574;86" dur="4.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Spacious Lower Recessed Manifesto & Studio Breakdown Bay (y=298..734) -->
    <g clip-path="url(#saLowerClip)">
      <text x="60" y="330" font-family="'Segoe UI', Arial Black, sans-serif" font-size="15.5" font-weight="900" letter-spacing="1.2" fill="{c1}" filter="url(#saGlow)">🐇 ABOUT RABBiT PRODUCTIONS — ORIGIN, RULES &amp; MISSION</text>
      <text x="740" y="329" text-anchor="end" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" letter-spacing="1" fill="{c3}">ONE-MAN STUDIO</text>
      <rect x="60" y="341" width="680" height="1.5" rx="0.75" fill="url(#saRuleGrad)"/>

      <!-- Section 1: How It Started -->
      <text x="60" y="370" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c2}">// HOW IT STARTED</text>
      <text x="60" y="393" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Started making affordable gaming graphics because everyone else was overcharging.</text>
      <text x="60" y="414" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#cbd5e1">When internet outages hit, I realized I didn't truly own a single paid movie or game</text>
      <text x="60" y="435" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#cbd5e1">— so I built a 10TB local "carbon-based" archive. Modern tech had become a trap,</text>
      <text x="60" y="456" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">and Rabbit Productions became a mission to hand control back to the user.</text>

      <!-- Section 2: The Rules (clean full-width rows) -->
      <text x="60" y="489" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c1}">// THE RULES — ZERO CORPORATE LEASHES</text>
      <text x="60" y="513" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">LOCAL-FIRST, ALWAYS:</tspan> Core features &amp; data stay on your machine — cloud is only a bridge.</text>
      <text x="60" y="537" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">NO SUBSCRIPTION TRAPS:</tspan> Zero dark patterns, intrusive ads, bloat, or telemetry spying.</text>
      <text x="60" y="561" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">KEEP WORKING GEAR ALIVE:</tspan> Patchers &amp; apps that extend hardware life and fight e-waste.</text>
      <text x="60" y="585" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="800">▸ </tspan><tspan fill="#ffffff" font-weight="700">BUILT FOR REAL PEOPLE:</tspan> Practical tools — never confusing mazes made to drain wallets.</text>

      <!-- Section 3: The Goal -->
      <text x="60" y="618" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.2" fill="{c3}">// THE GOAL</text>
      <text x="60" y="641" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Grow Rabbit Productions into a software house big enough to reshape the industry —</text>
      <text x="60" y="662" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#cbd5e1">buy out anti-user tech, strip the corporate nonsense, and hand it straight back for free.</text>

      <!-- Signature Manifesto Footer Bar -->
      <rect x="60" y="681" width="680" height="34" rx="6" fill="#070810" fill-opacity="0.90" stroke="{c1}" stroke-opacity="0.50" stroke-width="1.2"/>
      <text x="400" y="703" text-anchor="middle" font-family="'Consolas', 'Courier New', monospace" font-size="13" font-weight="bold" letter-spacing="1.3" fill="#ffffff" filter="url(#saGlow)">ONE DEVELOPER. ZERO CORPORATE BS. PRACTICAL OWNERSHIP.</text>
    </g>
  </g>
</svg>
"""

    # Classic vector fallback if 2K StackAboutChassis.jpg has not been uploaded yet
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

  <text x="28" y="254" font-family="'Segoe UI', Arial Black, sans-serif" font-size="18" font-weight="900" letter-spacing="1" fill="{c1}">🐇 ABOUT RABBiT PRODUCTIONS — ORIGIN, RULES &amp; MISSION</text>
  <text x="28" y="284" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Started making affordable gaming graphics, then built a 10TB local archive after losing paid media to outages.</text>
  <text x="28" y="318" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="700">▸ LOCAL-FIRST, ALWAYS:</tspan> Core features &amp; data stay on your machine — cloud is only a bridge.</text>
  <text x="28" y="344" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c1}" font-weight="700">▸ NO SUBSCRIPTION TRAPS:</tspan> Zero dark patterns, intrusive ads, bloat, or telemetry spying.</text>
  <text x="28" y="370" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="700">▸ KEEP WORKING GEAR ALIVE:</tspan> Patchers &amp; apps that extend hardware life and fight e-waste.</text>
  <text x="28" y="396" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#cbd5e1"><tspan fill="{c2}" font-weight="700">▸ BUILT FOR REAL PEOPLE:</tspan> Practical tools — never confusing mazes made to drain wallets.</text>
  <text x="28" y="434" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">Grow a software house big enough to buy out anti-user tech, strip the corporate nonsense, and hand it back free.</text>
  <text x="28" y="474" font-family="'Consolas', monospace" font-size="14" font-weight="700" fill="{c1}">ONE DEVELOPER. ZERO CORPORATE BS. PRACTICAL OWNERSHIP.</text>
</svg>
"""
