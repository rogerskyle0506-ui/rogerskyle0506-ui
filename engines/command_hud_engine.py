"""RABBiT PRODUCTIONS — 3-Tile Live Command HUD, Track Rack & Fallback SVG Builders.

Pure Python stdlib at import time so Express Theme Switch (--fast-switch) runs in <0.5s
with ZERO Pillow or NumPy installed.
"""

import base64
import os
from datetime import datetime, timezone

from profile_common import CANVAS_BG, clip, esc, find_asset_file

HUD_CACHE_DIR = os.path.join("assets", "live", "_cache")


def _read_b64_file(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")
    except Exception:
        return None


def prepare_command_hud_plates():
    """
    Pre-bakes compact 2x Retina JPEG plates + pixel-extracted neon glow PNG masks
    for the 3 Command HUD modules (CommandHudTerminal.jpg, CommandHudRepos.jpg, CommandHudStars.jpg)
    into assets/live/_cache/ during Full Vault Build (when Pillow + NumPy are installed).
    This allows Express Switch Lane (--fast-switch, ZERO Pillow/NumPy) to embed the full
    2K cyber-industrial Command HUD plates in < 5 milliseconds using pure Python stdlib!
    """
    try:
        from PIL import Image, ImageOps, ImageEnhance, ImageFilter
    except ImportError:
        return False

    try:
        import numpy as np
    except ImportError:
        np = None

    specs = (
        ("terminal", "CommandHudTerminal.jpg", 1022, 520, 511, 260),
        ("repos", "CommandHudRepos.jpg", 292, 520, 146, 260),
        ("stars", "CommandHudStars.jpg", 292, 520, 146, 260),
    )

    os.makedirs(HUD_CACHE_DIR, exist_ok=True)
    built_any = False

    for key, fname, bw, bh, gw, gh in specs:
        src_path = find_asset_file(fname)
        if not src_path:
            continue
        try:
            src = Image.open(src_path).convert("RGB")
            resample = getattr(Image, 'Resampling', Image).LANCZOS
            plate = ImageOps.fit(src, (bw, bh), method=resample)
            if ImageEnhance is not None:
                plate = ImageEnhance.Contrast(plate).enhance(1.06)
                plate = ImageEnhance.Sharpness(plate).enhance(1.12)

            base_out = os.path.join(HUD_CACHE_DIR, f"hud_{key}_base.jpg")
            plate.save(base_out, format="JPEG", quality=88, optimize=True)
            built_any = True

            # Pixel-level neon rail extraction for breathing glow overlay (matching HeaderChassis.jpg)
            if np is not None and ImageFilter is not None:
                small = plate.resize((gw, gh), resample)
                arr = np.asarray(small, dtype=np.float32)
                cmax = arr.max(axis=2)
                cmin = arr.min(axis=2)
                sat = (cmax - cmin) / (cmax + 1e-5)
                lum = cmax / 255.0
                neon_strength = np.clip((sat - 0.30) / 0.70, 0.0, 1.0) * np.clip((lum - 0.28) / 0.72, 0.0, 1.0)
                glow_rgb = np.clip(arr * 1.42 + 18.0, 0, 255)
                glow_alpha = np.clip((neon_strength ** 0.76) * 235.0, 0, 255)
                raw_glow = Image.fromarray(np.dstack([glow_rgb, glow_alpha]).astype(np.uint8), mode="RGBA")
                halo = raw_glow.filter(ImageFilter.GaussianBlur(radius=2.1))
                neon_layer = Image.alpha_composite(halo, raw_glow)
                glow_out = os.path.join(HUD_CACHE_DIR, f"hud_{key}_glow.png")
                neon_layer.save(glow_out, format="PNG", optimize=True, compress_level=9)
        except Exception as exc:
            print(f"[HUD PLATE WARN] Could not bake {fname}: {exc}")

    return built_any


def make_split_command_hud_svgs(cfg, live, state, theme):
    """
    Splits the Live Command HUD into 3 height-locked cyber-industrial SVG modules:
      - hud_terminal.svg (511x260 -> width="63%") -> Profile (@username)
      - hud_repos.svg    (146x260 -> width="18%") -> Repositories (?tab=repositories)
      - hud_stars.svg    (146x260 -> width="18%") -> Stars (?tab=stars)
    Mathematically matched 511 / 146 = 3.5000 == 63 / 18 so all 3 tiles align to the sub-pixel!
    Uses pre-baked 2K cyber-industrial plates from assets/live/_cache/ (pure stdlib read,
    ZERO Pillow/NumPy needed during --fast-switch), with clean vector fallback if plates
    have not been uploaded yet.
    """
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_handle = esc(cfg["username"])
    latest_repo = esc(clip(live["latest_repo"], 25))
    latest_push = esc(live["latest_push"])
    top_langs = esc(clip(live["top_langs"], 24))
    push_line = esc(clip(f"{latest_push} // {top_langs}", 34))
    last_visitor = esc(clip(state.get("last_visitor", user_handle), 16))
    overrides = int(state.get("override_count", 0))

    term_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_terminal_base.jpg"))
    term_glow_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_terminal_glow.png"))
    repos_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_repos_base.jpg"))
    repos_glow_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_repos_glow.png"))
    stars_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_stars_base.jpg"))
    stars_glow_b64 = _read_b64_file(os.path.join(HUD_CACHE_DIR, "hud_stars_glow.png"))

    p_col = theme["primary"]
    s_col = theme["secondary"]
    t_col = theme["tertiary"]

    # ---- TILE 1: COMMAND TERMINAL (511 x 260) ----
    if term_b64:
        term_glow_el = (
            f'  <image x="0" y="0" width="511" height="260" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{term_glow_b64}" xlink:href="data:image/png;base64,{term_glow_b64}">'
            f'<animate attributeName="opacity" values="0.32;0.92;0.32" dur="3.4s" repeatCount="indefinite"/>'
            f'</image>'
            if term_glow_b64
            else ""
        )
        terminal_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="511" height="260" viewBox="0 0 511 260">
  <defs>
    <linearGradient id="hudTermTrace" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{s_col}"/>
      <stop offset="50%" stop-color="{p_col}"/>
      <stop offset="100%" stop-color="{t_col}"/>
    </linearGradient>
    <linearGradient id="hudTermScan" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{p_col}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{p_col}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{p_col}" stop-opacity="0"/>
    </linearGradient>
    <filter id="hudTermGlow" x="-25%" y="-25%" width="150%" height="150%">
      <feGaussianBlur stdDeviation="2.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="hudTermOledClip">
      <rect x="24" y="45" width="463" height="193" rx="6"/>
    </clipPath>
  </defs>
  <rect x="0" y="0" width="511" height="260" fill="{CANVAS_BG}"/>
  <image x="0" y="0" width="511" height="260" preserveAspectRatio="none" href="data:image/jpeg;base64,{term_b64}" xlink:href="data:image/jpeg;base64,{term_b64}"/>
{term_glow_el}
  <!-- Active-theme voltage trace along outer rail -->
  <rect x="8" y="8" width="495" height="244" rx="12" fill="none" stroke="url(#hudTermTrace)" stroke-width="1.6" stroke-dasharray="90 1380" opacity="0.88" filter="url(#hudTermGlow)">
    <animate attributeName="stroke-dashoffset" values="1470;0" dur="5.2s" repeatCount="indefinite"/>
  </rect>
  <!-- Sweeping OLED tactical scan beam -->
  <g clip-path="url(#hudTermOledClip)" pointer-events="none">
    <rect x="24" y="45" width="463" height="26" fill="url(#hudTermScan)">
      <animate attributeName="y" values="30;242;30" dur="6.4s" repeatCount="indefinite"/>
    </rect>
  </g>
  <!-- Pulsing glows inside the 3 top-left LED bezels -->
  <circle cx="35" cy="30" r="3.6" fill="{p_col}" opacity="0.8" filter="url(#hudTermGlow)">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.0s" repeatCount="indefinite"/>
  </circle>
  <circle cx="47.5" cy="30" r="3.6" fill="{s_col}" opacity="0.8" filter="url(#hudTermGlow)">
    <animate attributeName="opacity" values="0.95;0.4;0.95" dur="2.4s" repeatCount="indefinite"/>
  </circle>
  <circle cx="60" cy="30" r="3.6" fill="{t_col}" opacity="0.8" filter="url(#hudTermGlow)">
    <animate attributeName="opacity" values="0.5;1;0.5" dur="1.8s" repeatCount="indefinite"/>
  </circle>

  <text x="76" y="34" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#d8e6ff" letter-spacing="0.4">RABBiT COMMAND HUD — SYNCED {now_str}</text>

  <text x="34" y="80" font-family="'Consolas', monospace" font-size="14.5" fill="{p_col}" font-weight="bold" filter="url(#hudTermGlow)">&gt; OPERATOR:</text>
  <text x="152" y="80" font-family="'Consolas', monospace" font-size="14.5" fill="#ffffff" font-weight="bold">@{user_handle}</text>

  <text x="34" y="114" font-family="'Consolas', monospace" font-size="14.5" fill="{s_col}" font-weight="bold" filter="url(#hudTermGlow)">&gt; LAST PUSH:</text>
  <text x="152" y="114" font-family="'Consolas', monospace" font-size="14.5" fill="{t_col}" font-weight="bold">{latest_repo}</text>

  <text x="34" y="148" font-family="'Consolas', monospace" font-size="14.5" fill="{p_col}" font-weight="bold" filter="url(#hudTermGlow)">&gt; PUSH DATE:</text>
  <text x="152" y="148" font-family="'Consolas', monospace" font-size="13" fill="#dce6ff" font-weight="bold">{push_line}</text>

  <text x="34" y="182" font-family="'Consolas', monospace" font-size="14.5" fill="{s_col}" font-weight="bold" filter="url(#hudTermGlow)">&gt; OVERRIDE:</text>
  <text x="152" y="182" font-family="'Consolas', monospace" font-size="14.5" fill="{p_col}" font-weight="bold">@{last_visitor} ({overrides} clicks)</text>

  <text x="34" y="218" font-family="'Consolas', monospace" font-size="14.5" fill="{t_col}" font-weight="bold" filter="url(#hudTermGlow)">&gt; STATUS: LIVE &amp; LISTENING</text>
  <rect x="276" y="205" width="10" height="15" rx="1.5" fill="{t_col}" filter="url(#hudTermGlow)">
    <animate attributeName="opacity" values="1;0;1" dur="0.85s" repeatCount="indefinite"/>
  </rect>
</svg>
"""
    else:
        terminal_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="511" height="260" viewBox="0 0 511 260">
  <defs>
    <linearGradient id="termBorder" gradientUnits="userSpaceOnUse" x1="6" y1="0" x2="797" y2="0">
      <stop offset="0%" stop-color="{s_col}"/>
      <stop offset="50%" stop-color="{p_col}"/>
      <stop offset="100%" stop-color="{t_col}"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="511" height="260" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="499" height="248" rx="14" fill="#0d0d17" stroke="url(#termBorder)" stroke-width="2.2"/>
  <rect x="6" y="6" width="499" height="38" rx="14" fill="#171728"/>
  <rect x="6" y="28" width="499" height="16" fill="#171728"/>
  <circle cx="28" cy="25" r="6" fill="{p_col}"/>
  <circle cx="48" cy="25" r="6" fill="{s_col}"/>
  <circle cx="68" cy="25" r="6" fill="{t_col}"/>
  <text x="88" y="30" font-family="'Consolas', monospace" font-size="12.5" font-weight="bold" fill="#c0c0dc">RABBiT COMMAND HUD — SYNCED {now_str}</text>
  <text x="26" y="84" font-family="'Consolas', monospace" font-size="15.5" fill="{p_col}" font-weight="bold">&gt; OPERATOR:</text>
  <text x="154" y="84" font-family="'Consolas', monospace" font-size="15.5" fill="#ffffff" font-weight="bold">@{user_handle}</text>
  <text x="26" y="118" font-family="'Consolas', monospace" font-size="15.5" fill="{s_col}" font-weight="bold">&gt; LAST PUSH:</text>
  <text x="154" y="118" font-family="'Consolas', monospace" font-size="15.5" fill="{t_col}" font-weight="bold">{latest_repo}</text>
  <text x="26" y="152" font-family="'Consolas', monospace" font-size="15.5" fill="{p_col}" font-weight="bold">&gt; PUSH DATE:</text>
  <text x="154" y="152" font-family="'Consolas', monospace" font-size="13.5" fill="#d4d4ee" font-weight="bold">{push_line}</text>
  <text x="26" y="186" font-family="'Consolas', monospace" font-size="15.5" fill="{s_col}" font-weight="bold">&gt; OVERRIDE:</text>
  <text x="154" y="186" font-family="'Consolas', monospace" font-size="15" fill="{p_col}" font-weight="bold">@{last_visitor} ({overrides} clicks)</text>
  <text x="26" y="222" font-family="'Consolas', monospace" font-size="15" fill="{t_col}" font-weight="bold">&gt; STATUS: LIVE &amp; LISTENING</text>
  <rect x="276" y="208" width="11" height="16" fill="{t_col}">
    <animate attributeName="opacity" values="1;0;1" dur="0.85s" repeatCount="indefinite"/>
  </rect>
</svg>
"""

    # ---- TILE 2: REPOS TELEMETRY POD (146 x 260) ----
    if repos_b64:
        repos_glow_el = (
            f'  <image x="0" y="0" width="146" height="260" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{repos_glow_b64}" xlink:href="data:image/png;base64,{repos_glow_b64}">'
            f'<animate attributeName="opacity" values="0.35;0.95;0.35" dur="2.9s" repeatCount="indefinite"/>'
            f'</image>'
            if repos_glow_b64
            else ""
        )
        repos_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="146" height="260" viewBox="0 0 146 260">
  <defs>
    <filter id="hudReposGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="hudReposBarClip">
      <rect x="24" y="224" width="98" height="10" rx="3"/>
    </clipPath>
  </defs>
  <rect x="0" y="0" width="146" height="260" fill="{CANVAS_BG}"/>
  <image x="0" y="0" width="146" height="260" preserveAspectRatio="none" href="data:image/jpeg;base64,{repos_b64}" xlink:href="data:image/jpeg;base64,{repos_b64}"/>
{repos_glow_el}
  <rect x="7" y="7" width="132" height="246" rx="10" fill="none" stroke="{p_col}" stroke-width="1.5" stroke-dasharray="55 700" opacity="0.9" filter="url(#hudReposGlow)">
    <animate attributeName="stroke-dashoffset" values="755;0" dur="3.8s" repeatCount="indefinite"/>
  </rect>
  <text x="73" y="54" text-anchor="middle" font-family="'Consolas', monospace" font-size="9.5" font-weight="bold" fill="{s_col}" letter-spacing="1.4" opacity="0.88">// PUBLIC</text>
  <text x="73" y="134" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="56" font-weight="900" fill="{p_col}" filter="url(#hudReposGlow)">{live['public_repos']}</text>
  <text x="73" y="166" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#eef4ff" letter-spacing="2.2">REPOS</text>
  <text x="73" y="196" text-anchor="middle" font-family="'Consolas', monospace" font-size="8.5" font-weight="bold" fill="{p_col}" letter-spacing="1.2">OPEN &gt;&gt;
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.2s" repeatCount="indefinite"/>
  </text>
  <g clip-path="url(#hudReposBarClip)">
    <rect x="26" y="226.5" width="94" height="5" rx="2.5" fill="#13192a"/>
    <rect x="26" y="226.5" width="38" height="5" rx="2.5" fill="{p_col}" filter="url(#hudReposGlow)">
      <animate attributeName="x" values="26;82;26" dur="2.1s" repeatCount="indefinite"/>
    </rect>
  </g>
</svg>
"""
    else:
        repos_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="146" height="260" viewBox="0 0 146 260">
  <rect x="0" y="0" width="146" height="260" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="134" height="248" rx="14" fill="#0d0d17" stroke="{p_col}" stroke-width="2.2"/>
  <rect x="16" y="48" width="114" height="176" rx="12" fill="#07070d" stroke="{p_col}" stroke-width="1.8"/>
  <text x="73" y="128" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="48" font-weight="900" fill="{p_col}">{live['public_repos']}</text>
  <text x="73" y="162" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">REPOS</text>
  <rect x="34" y="186" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="34" y="186" width="32" height="5" rx="2.5" fill="{p_col}">
    <animate attributeName="x" values="34;80;34" dur="2.1s" repeatCount="indefinite"/>
  </rect>
</svg>
"""

    # ---- TILE 3: STARS TELEMETRY POD (146 x 260) ----
    if stars_b64:
        stars_glow_el = (
            f'  <image x="0" y="0" width="146" height="260" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{stars_glow_b64}" xlink:href="data:image/png;base64,{stars_glow_b64}">'
            f'<animate attributeName="opacity" values="0.35;0.95;0.35" dur="3.2s" repeatCount="indefinite"/>'
            f'</image>'
            if stars_glow_b64
            else ""
        )
        stars_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="146" height="260" viewBox="0 0 146 260">
  <defs>
    <filter id="hudStarsGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.0" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="hudStarsBarClip">
      <rect x="28" y="220" width="90" height="12" rx="3"/>
    </clipPath>
  </defs>
  <rect x="0" y="0" width="146" height="260" fill="{CANVAS_BG}"/>
  <image x="0" y="0" width="146" height="260" preserveAspectRatio="none" href="data:image/jpeg;base64,{stars_b64}" xlink:href="data:image/jpeg;base64,{stars_b64}"/>
{stars_glow_el}
  <rect x="7" y="7" width="132" height="246" rx="10" fill="none" stroke="{s_col}" stroke-width="1.5" stroke-dasharray="55 700" opacity="0.9" filter="url(#hudStarsGlow)">
    <animate attributeName="stroke-dashoffset" values="0;755" dur="4.2s" repeatCount="indefinite"/>
  </rect>
  <text x="73" y="54" text-anchor="middle" font-family="'Consolas', monospace" font-size="9.5" font-weight="bold" fill="{t_col}" letter-spacing="1.4" opacity="0.88">// GITHUB</text>
  <text x="73" y="134" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="56" font-weight="900" fill="{s_col}" filter="url(#hudStarsGlow)">{live['total_stars']}</text>
  <text x="73" y="166" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#eef4ff" letter-spacing="2.2">STARS</text>
  <text x="73" y="196" text-anchor="middle" font-family="'Consolas', monospace" font-size="8.5" font-weight="bold" fill="{s_col}" letter-spacing="1.2">VIEW &gt;&gt;
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.5s" repeatCount="indefinite"/>
  </text>
  <g clip-path="url(#hudStarsBarClip)">
    <rect x="30" y="223.5" width="86" height="5" rx="2.5" fill="#13192a"/>
    <rect x="30" y="223.5" width="36" height="5" rx="2.5" fill="{s_col}" filter="url(#hudStarsGlow)">
      <animate attributeName="x" values="30;80;30" dur="2.5s" repeatCount="indefinite"/>
    </rect>
  </g>
</svg>
"""
    else:
        stars_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="146" height="260" viewBox="0 0 146 260">
  <rect x="0" y="0" width="146" height="260" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="134" height="248" rx="14" fill="#0d0d17" stroke="{s_col}" stroke-width="2.2"/>
  <rect x="16" y="48" width="114" height="176" rx="12" fill="#07070d" stroke="{s_col}" stroke-width="1.8"/>
  <text x="73" y="128" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="48" font-weight="900" fill="{s_col}">{live['total_stars']}</text>
  <text x="73" y="162" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">STARS</text>
  <rect x="34" y="186" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="34" y="186" width="32" height="5" rx="2.5" fill="{s_col}">
    <animate attributeName="x" values="34;80;34" dur="2.5s" repeatCount="indefinite"/>
  </rect>
</svg>
"""

    return terminal_svg, repos_svg, stars_svg


def make_section_header_svg(title, subtitle, theme, accent_key="secondary"):
    accent = theme[accent_key]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="92" viewBox="0 0 800 92">
  <rect width="800" height="92" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="80" rx="12" fill="#0d0d17" stroke="{accent}" stroke-width="1.8"/>
  <rect x="6" y="6" width="8" height="80" rx="4" fill="{accent}"/>
  <rect x="786" y="6" width="8" height="80" rx="4" fill="{accent}"/>
  <text x="400" y="41" text-anchor="middle" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="24" font-weight="900" letter-spacing="1.5" fill="#ffffff">{esc(title)}</text>
  <text x="400" y="68" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{accent}">{esc(subtitle)}</text>
</svg>
"""


def make_theme_button_svg(theme_key, theme_data, is_active):
    color = theme_data["primary"]
    label = esc(theme_data["label"])
    bg = "#160e1e" if is_active else "#0d0d17"
    stroke_w = "3" if is_active else "2"
    status_txt = "● CURRENTLY ACTIVE" if is_active else "▶ CLICK TO SWITCH LIVE"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="94" viewBox="0 0 400 94">
  <rect width="400" height="94" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="388" height="82" rx="12" fill="{bg}" stroke="{color}" stroke-width="{stroke_w}"/>
  <rect x="6" y="6" width="10" height="82" rx="5" fill="{color}"/>
  <circle cx="38" cy="47" r="9" fill="{color}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.3s" repeatCount="indefinite"/>
  </circle>
  <text x="62" y="43" font-family="'Segoe UI', Arial Black, sans-serif" font-size="22" font-weight="900" letter-spacing="1" fill="#ffffff">{label}</text>
  <text x="62" y="69" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" fill="{color}">{status_txt}</text>
  <text x="354" y="55" font-family="'Consolas', monospace" font-size="22" font-weight="bold" fill="{color}">&gt;&gt;
    <animate attributeName="x" values="348;360;348" dur="1.2s" repeatCount="indefinite"/>
  </text>
</svg>
"""


def make_track_rack_header_svg(hosted_count, total_audio_count, theme):
    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_dim = theme["video_dim"]
    count_lbl = f"{hosted_count:02d} INLINE DECKS // {total_audio_count:02d} STEREO TRACKS"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="62" viewBox="0 0 800 62">
  <defs>
    <linearGradient id="rackHeadGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{v_main}"/>
      <stop offset="50%" stop-color="{v_sec}"/>
      <stop offset="100%" stop-color="{v_main}"/>
    </linearGradient>
    <pattern id="rackGrid" width="18" height="18" patternUnits="userSpaceOnUse">
      <path d="M 18 0 L 0 0 0 18" fill="none" stroke="#1b2030" stroke-width="0.7"/>
    </pattern>
  </defs>
  <rect width="800" height="62" fill="{CANVAS_BG}"/>
  <polygon points="16,4 784,4 794,14 794,48 784,58 16,58 6,48 6,14" fill="#090a12" stroke="url(#rackHeadGrad)" stroke-width="1.8"/>
  <polygon points="17,6 783,6 792,15 792,47 783,56 17,56 8,47 8,15" fill="url(#rackGrid)"/>
  <polygon points="6,14 12,8 12,54 6,48" fill="{v_main}"/>
  <polygon points="794,14 788,8 788,54 794,48" fill="{v_sec}"/>
  <circle cx="28" cy="31" r="5" fill="{v_main}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.1s" repeatCount="indefinite"/>
  </circle>
  <text x="44" y="36" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="18" font-weight="900" letter-spacing="1.4" fill="#ffffff">INSTANT TRACK RACK</text>
  <text x="270" y="36" font-family="'Consolas', monospace" font-size="12" font-weight="bold" fill="{v_sec}">// CLICK ANY TRACK BELOW TO DROP DECK</text>
  <polygon points="564,15 776,15 782,21 782,47 558,47 558,21" fill="#05060b" stroke="{v_dim}" stroke-width="1.2"/>
  <text x="670" y="35" text-anchor="middle" font-family="'Consolas', monospace" font-size="11" font-weight="bold" fill="{v_main}">{esc(count_lbl)}</text>
</svg>
"""


def make_track_slot_svg(track, slot_num, theme):
    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]
    v_dim = theme["video_dim"]
    accent = v_main if slot_num % 2 == 0 else v_sec

    title = esc(clip(track.get("title", f"TRACK {slot_num:02d}"), 34).upper())
    style_lbl = esc(str(track.get("visual_style", "reactor_core")).upper())
    num_str = f"{slot_num:02d}"

    bars = []
    for k in range(5):
        bx = 588 + k * 9
        dur = 0.78 + (k % 3) * 0.19
        h_hi = 22 + (k % 3) * 5
        bars.append(
            f'<rect x="{bx}" y="30" width="5" height="10" fill="{accent if k % 2 == 0 else v_tert}">'
            f'<animate attributeName="height" values="6;{h_hi};9;{h_hi - 4};6" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="38;{44 - h_hi};35;{48 - h_hi};38" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="58" viewBox="0 0 800 58">
  <defs>
    <linearGradient id="slotScan{slot_num}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{accent}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="800" height="58" fill="{CANVAS_BG}"/>
  <!-- Recessed Left Docking Socket Aligned With GitHub's Inline Toggle Arrow (y=29) -->
  <polygon points="16,4 786,4 794,12 794,46 786,54 16,54 8,46 8,39 14,35 14,23 8,19 8,12" fill="#0b0c14" stroke="{accent}" stroke-opacity="0.80" stroke-width="1.6"/>
  <!-- Upper & Lower Left Clamp Rails Framing The Docked Arrow -->
  <polygon points="8,12 14,6 14,19 8,19" fill="{accent}"/>
  <polygon points="8,39 14,39 14,52 8,46" fill="{accent}"/>
  <!-- Pulsing Dock Port Contact Bar Facing The Arrow -->
  <rect x="14" y="23" width="3.5" height="12" rx="1" fill="{v_tert}">
    <animate attributeName="opacity" values="1;0.3;1" dur="1.4s" repeatCount="indefinite"/>
  </rect>
  <line x1="2" y1="29" x2="13" y2="29" stroke="{accent}" stroke-width="1.5" stroke-dasharray="3 2" opacity="0.75"/>

  <rect x="-120" y="5" width="120" height="48" fill="url(#slotScan{slot_num})">
    <animate attributeName="x" values="-120;820" dur="{3.2 + (slot_num % 3) * 0.6:.1f}s" repeatCount="indefinite"/>
  </rect>

  <!-- Track Index Badge -->
  <polygon points="26,13 80,13 86,19 86,45 26,45" fill="#05060b" stroke="{accent}" stroke-width="1.3"/>
  <text x="55" y="35" text-anchor="middle" font-family="'Consolas', monospace" font-size="17" font-weight="bold" fill="{accent}">{num_str}</text>

  <!-- Track Title + Archetype Tag -->
  <text x="100" y="29" font-family="'Segoe UI', Arial Black, sans-serif" font-size="16.5" font-weight="900" letter-spacing="0.6" fill="#ffffff">{title}</text>
  <text x="100" y="46" font-family="'Consolas', monospace" font-size="11" font-weight="bold" fill="#8b94b4">DECK_SHADER // <tspan fill="{v_sec}">{style_lbl}</tspan> // INSTANT LOAD</text>

  <!-- Live Micro Equalizer -->
  <g>{''.join(bars)}</g>

  <!-- Clean Toggle CTA -->
  <polygon points="654,14 776,14 782,20 782,44 648,44 648,20" fill="#06070d" stroke="{v_dim}" stroke-width="1.2"/>
  <text x="715" y="34" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_tert}">▼ DROP DECK</text>
</svg>
"""


def make_music_deck_svg(cfg, theme, total_tracks, has_inline):
    v_main = theme["video_main"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]
    track_badge = f"{total_tracks} TRACKS" if total_tracks != 1 else "1 TRACK"

    if has_inline:
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="74" viewBox="0 0 800 74">
  <defs>
    <linearGradient id="vizBarGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{v_main}"/>
      <stop offset="50%" stop-color="{v_sec}"/>
      <stop offset="100%" stop-color="{v_tert}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="74" fill="{CANVAS_BG}"/>
  <polygon points="16,6 784,6 794,16 794,58 784,68 16,68 6,58 6,16" fill="#0b0c15" stroke="url(#vizBarGrad)" stroke-width="2.2"/>
  <polygon points="6,16 14,8 14,66 6,58" fill="{v_main}"/>
  <circle cx="34" cy="37" r="6" fill="{v_tert}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.25s" repeatCount="indefinite"/>
  </circle>
  <text x="52" y="34" font-family="'Segoe UI', Arial Black, sans-serif" font-size="16" font-weight="900" letter-spacing="0.8" fill="#ffffff">LAUNCH FULL STEREO DJ DECK &amp; 6-MODE VISUALIZER</text>
  <text x="52" y="54" font-family="'Consolas', monospace" font-size="12" font-weight="bold" fill="{v_sec}">PLAY / PAUSE / STOP / PREV / NEXT / SHUFFLE // {esc(track_badge)} READY</text>
  <text x="748" y="44" font-family="'Consolas', monospace" font-size="21" font-weight="bold" fill="{v_tert}">&gt;&gt;
    <animate attributeName="x" values="742;756;742" dur="1.15s" repeatCount="indefinite"/>
  </text>
</svg>
"""

    music = cfg.get("music", {})
    title = esc(clip(music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"), 32))
    artist = esc(music.get("artist", cfg["brand_name"]))
    sub = (
        f"CLICK TO LAUNCH LIVE DJ DECK ({track_badge} LOADED)"
        if total_tracks > 0
        else "UPLOAD MP3 TRACKS INTO assets/music/ TO ACTIVATE"
    )

    bars = []
    colors = [theme["primary"], theme["secondary"], theme["tertiary"]]
    for i in range(8):
        bx = 636 + i * 16
        c = colors[i % 3]
        dur = 0.9 + (i % 4) * 0.22
        bars.append(
            f'<rect x="{bx}" y="62" width="10" height="40" rx="3" fill="{c}">'
            f'<animate attributeName="height" values="18;{68 + (i%3)*12};26;{56 + (i%2)*18};18" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="94;{44 - (i%3)*12};86;{56 - (i%2)*18};94" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="154" viewBox="0 0 800 154">
  <defs>
    <linearGradient id="deckGlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['primary']}"/>
      <stop offset="50%" stop-color="{theme['secondary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="800" height="154" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="142" rx="14" fill="#0d0d17" stroke="url(#deckGlow)" stroke-width="2.4"/>

  <circle cx="74" cy="77" r="44" fill="#120d1d" stroke="{theme['primary']}" stroke-width="3">
    <animate attributeName="stroke-opacity" values="1;0.35;1" dur="1.6s" repeatCount="indefinite"/>
  </circle>
  <polygon points="64,55 64,99 98,77" fill="{theme['tertiary']}"/>

  <text x="140" y="46" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{theme['secondary']}">⚡ RABBiT SOUND SYSTEM // {artist}</text>
  <text x="140" y="82" font-family="'Segoe UI', Arial Black, sans-serif" font-size="25" font-weight="900" fill="#ffffff">{title}</text>
  <text x="140" y="109" font-family="'Consolas', monospace" font-size="13" font-weight="bold" fill="{theme['tertiary']}">▶ {sub}</text>

  <rect x="140" y="124" width="470" height="6" rx="3" fill="#1e1e33"/>
  <rect x="140" y="124" width="160" height="6" rx="3" fill="url(#deckGlow)">
    <animate attributeName="x" values="140;450;140" dur="4.5s" repeatCount="indefinite"/>
  </rect>

  <g>{''.join(bars)}</g>
</svg>
"""


def make_banner_svg(cfg, theme):
    brand = esc(cfg["brand_name"])
    tagline = esc(clip(cfg["tagline"], 64))
    raw_status = str(cfg["status_text"])
    status = esc(raw_status)
    if len(raw_status) <= 50:
        status_size = 13.5
    elif len(raw_status) <= 64:
        status_size = 11.5
    elif len(raw_status) <= 78:
        status_size = 10.5
    else:
        status_size = 9.5

    css = """<![CDATA[
      @keyframes flicker {
        0%, 19%, 21%, 23%, 25%, 54%, 56%, 100% { opacity: 1; }
        20%, 24%, 55% { opacity: 0.4; }
      }
      @keyframes glitchA {
        0%, 88%, 100% { transform: translate(0px, 0px); opacity: 0.5; }
        90% { transform: translate(-4px, 1px); opacity: 0.95; }
        92% { transform: translate(3px, -2px); opacity: 0.85; }
        94% { transform: translate(-2px, 0px); opacity: 0.5; }
      }
      @keyframes glitchB {
        0%, 88%, 100% { transform: translate(0px, 0px); opacity: 0.45; }
        91% { transform: translate(4px, -1px); opacity: 0.95; }
        93% { transform: translate(-3px, 2px); opacity: 0.85; }
        95% { transform: translate(2px, 0px); opacity: 0.45; }
      }
      @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.35; }
      }
      @keyframes spinSlow {
        from { transform: rotate(0deg); }
        to { transform: rotate(360deg); }
      }
      .neon-flicker { animation: flicker 4.5s infinite; }
      .glitch-cyan { animation: glitchA 3.4s infinite; }
      .glitch-pink { animation: glitchB 3.4s infinite; }
      .pulse-eye { animation: pulse 1.5s ease-in-out infinite; }
      .halo { transform-origin: 82px 132px; animation: spinSlow 14s linear infinite; }
    ]]>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="265" viewBox="0 0 800 265">
  <defs>
    <style>{css}</style>
    <linearGradient id="bgShift" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{theme['bg_a']}">
        <animate attributeName="stop-color" values="{theme['bg_a']};{theme['bg_b']};{theme['bg_a']}" dur="7s" repeatCount="indefinite"/>
      </stop>
      <stop offset="55%" stop-color="{theme['bg_b']}">
        <animate attributeName="stop-color" values="{theme['bg_b']};{theme['bg_c']};{theme['bg_b']}" dur="7s" repeatCount="indefinite"/>
      </stop>
      <stop offset="100%" stop-color="{theme['bg_c']}">
        <animate attributeName="stop-color" values="{theme['bg_c']};{theme['bg_a']};{theme['bg_c']}" dur="7s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>

    <linearGradient id="neonFlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['primary']}">
        <animate attributeName="stop-color" values="{theme['primary']};{theme['secondary']};{theme['tertiary']};{theme['primary']}" dur="5s" repeatCount="indefinite"/>
      </stop>
      <stop offset="50%" stop-color="{theme['secondary']}">
        <animate attributeName="stop-color" values="{theme['secondary']};{theme['tertiary']};{theme['primary']};{theme['secondary']}" dur="5s" repeatCount="indefinite"/>
      </stop>
      <stop offset="100%" stop-color="{theme['tertiary']}">
        <animate attributeName="stop-color" values="{theme['tertiary']};{theme['primary']};{theme['secondary']};{theme['tertiary']}" dur="5s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>

    <linearGradient id="laserBeam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{theme['secondary']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{theme['secondary']}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="{theme['secondary']}" stop-opacity="0"/>
    </linearGradient>

    <pattern id="cyberGrid" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M 28 0 L 0 0 0 28" fill="none" stroke="{theme['secondary']}" stroke-opacity="0.09" stroke-width="1"/>
    </pattern>

    <pattern id="crtLines" width="4" height="4" patternUnits="userSpaceOnUse">
      <line x1="0" y1="0" x2="4" y2="0" stroke="#000000" stroke-opacity="0.3" stroke-width="1"/>
    </pattern>

    <filter id="glowPrimary" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="5" flood-color="{theme['primary']}" flood-opacity="0.9"/>
    </filter>
    <filter id="glowSecondary" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="{theme['secondary']}" flood-opacity="0.85"/>
    </filter>
  </defs>

  <rect width="800" height="265" fill="{CANVAS_BG}"/>

  <rect x="6" y="6" width="788" height="253" rx="14" fill="url(#bgShift)"/>
  <rect x="6" y="6" width="788" height="253" rx="14" fill="url(#cyberGrid)"/>
  <rect x="6" y="6" width="788" height="253" rx="14" fill="url(#crtLines)"/>

  <rect x="-180" y="6" width="180" height="253" fill="url(#laserBeam)">
    <animate attributeName="x" values="-180;860" dur="4s" repeatCount="indefinite"/>
  </rect>

  <g class="halo">
    <circle cx="82" cy="132" r="54" fill="none" stroke="{theme['secondary']}" stroke-width="1.8" stroke-dasharray="14 10 4 10" opacity="0.7"/>
    <circle cx="82" cy="132" r="46" fill="none" stroke="{theme['primary']}" stroke-width="1.2" stroke-dasharray="6 14" opacity="0.55"/>
  </g>
  <g transform="translate(46, 70)" class="neon-flicker" filter="url(#glowPrimary)">
    <polygon points="20,56 8,4 32,30" fill="#100818" stroke="{theme['primary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <polygon points="52,56 64,4 40,30" fill="#100818" stroke="{theme['secondary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <polygon points="15,60 36,44 57,60 50,94 36,106 22,94" fill="#0d0814" stroke="{theme['primary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <circle class="pulse-eye" cx="28" cy="74" r="4" fill="{theme['tertiary']}"/>
    <circle class="pulse-eye" cx="44" cy="74" r="4" fill="{theme['tertiary']}"/>
    <polygon points="32,86 40,86 36,92" fill="{theme['secondary']}"/>
  </g>

  <text class="glitch-cyan" x="157" y="90" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="43" font-weight="900" letter-spacing="2" fill="{theme['secondary']}">{brand}</text>
  <text class="glitch-pink" x="151" y="86" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="43" font-weight="900" letter-spacing="2" fill="{theme['primary']}">{brand}</text>
  <text x="154" y="88" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="43" font-weight="900" letter-spacing="2" fill="#ffffff" filter="url(#glowPrimary)">{brand}</text>

  <text x="156" y="124" font-family="'Segoe UI', Arial, sans-serif" font-size="14" font-weight="800" fill="{theme['secondary']}" letter-spacing="0.6">{tagline}</text>

  <rect x="156" y="144" width="548" height="36" rx="8" fill="#0a0a12" stroke="{theme['tertiary']}" stroke-width="1.6"/>
  <circle cx="172" cy="162" r="5" fill="{theme['tertiary']}">
    <animate attributeName="r" values="3.8;6;3.8" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="186" y="166" font-family="'Consolas', monospace" font-size="{status_size}" font-weight="bold" fill="{theme['tertiary']}">{status}</text>

  <rect x="156" y="192" width="212" height="32" rx="8" fill="#0a0a12" stroke="{theme['primary']}" stroke-width="1.6"/>
  <text x="262" y="213" text-anchor="middle" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" fill="{theme['primary']}">MODE: {esc(theme['label'])}</text>

  <rect x="382" y="205" width="388" height="6" rx="3" fill="#1b1b2b"/>
  <rect x="382" y="205" width="130" height="6" rx="3" fill="url(#neonFlow)">
    <animate attributeName="x" values="382;640;382" dur="3.2s" repeatCount="indefinite"/>
  </rect>

  <g transform="translate(714, 62)" filter="url(#glowSecondary)">
    <rect x="0" y="60" width="9" height="40" rx="3" fill="{theme['primary']}">
      <animate attributeName="height" values="20;76;30;62;20" dur="1.35s" repeatCount="indefinite"/>
      <animate attributeName="y" values="80;24;70;38;80" dur="1.35s" repeatCount="indefinite"/>
    </rect>
    <rect x="15" y="40" width="9" height="60" rx="3" fill="{theme['secondary']}">
      <animate attributeName="height" values="58;24;84;36;58" dur="1.1s" repeatCount="indefinite"/>
      <animate attributeName="y" values="42;76;16;64;42" dur="1.1s" repeatCount="indefinite"/>
    </rect>
    <rect x="30" y="30" width="9" height="70" rx="3" fill="{theme['tertiary']}">
      <animate attributeName="height" values="32;88;22;68;32" dur="1.55s" repeatCount="indefinite"/>
      <animate attributeName="y" values="68;12;78;32;68" dur="1.55s" repeatCount="indefinite"/>
    </rect>
    <rect x="45" y="50" width="9" height="50" rx="3" fill="{theme['primary']}">
      <animate attributeName="height" values="68;26;52;80;68" dur="1.25s" repeatCount="indefinite"/>
      <animate attributeName="y" values="32;74;48;20;32" dur="1.25s" repeatCount="indefinite"/>
    </rect>
  </g>

  <rect x="6" y="6" width="788" height="253" rx="14" fill="none" stroke="url(#neonFlow)" stroke-width="3"/>
</svg>
"""
