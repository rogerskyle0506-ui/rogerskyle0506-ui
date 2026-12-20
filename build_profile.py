import base64
import html
import io
import json
import math
import os
import random
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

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


def github_request(url, method="GET", payload=None):
    headers = {
        "User-Agent": "Rabbit-Neon-Engine-V10",
        "Accept": "application/vnd.github+json",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except Exception as e:
        print(f"API note ({url}): {e}")
        return None


def load_state(default_theme, username):
    if os.path.exists("state.json"):
        try:
            with open("state.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("active_theme") in THEMES:
                    return data
        except Exception:
            pass
    return {
        "active_theme": default_theme if default_theme in THEMES else "grunge-pink",
        "last_visitor": username,
        "override_count": 0,
    }


def handle_visitor_interaction(state, username):
    if os.environ.get("GITHUB_EVENT_NAME") != "issues":
        return state

    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path or not os.path.exists(event_path):
        return state

    try:
        with open(event_path, "r", encoding="utf-8") as f:
            event = json.load(f)
    except Exception:
        return state

    issue = event.get("issue") or {}
    title = (issue.get("title") or "").strip().lower()
    issue_num = issue.get("number")
    visitor = (issue.get("user") or {}).get("login") or "guest"

    if not title.startswith("[theme]"):
        return state

    chosen = None
    for key in THEMES:
        if key in title:
            chosen = key
            break

    if chosen:
        state["active_theme"] = chosen
        state["last_visitor"] = visitor
        state["override_count"] = int(state.get("override_count", 0)) + 1

        if issue_num:
            repo_full = os.environ.get("GITHUB_REPOSITORY", f"{username}/{username}")
            label = THEMES[chosen]["label"]
            github_request(
                f"https://api.github.com/repos/{repo_full}/issues/{issue_num}/comments",
                method="POST",
                payload={
                    "body": (
                        f"⚡ **OVERRIDE ACCEPTED, @{visitor}!**\n\n"
                        f"Switched live profile lighting to **{label}** and logged your handle on the HUD. "
                        f"Head back to [`@{username}`](https://github.com/{username}) and refresh in ~15 seconds!"
                    )
                },
            )
            github_request(
                f"https://api.github.com/repos/{repo_full}/issues/{issue_num}",
                method="PATCH",
                payload={"state": "closed"},
            )

    return state


def get_live_data(username):
    user = github_request(f"https://api.github.com/users/{username}") or {}
    repos = (
        github_request(
            f"https://api.github.com/users/{username}/repos?sort=pushed&per_page=100"
        )
        or []
    )

    total_stars = sum(r.get("stargazers_count", 0) for r in repos if isinstance(r, dict))
    public_repos = user.get("public_repos", len(repos))

    latest_repo = "Initializing..."
    latest_push = "LIVE"
    repo_map = {}
    lang_counts = {}

    for r in repos:
        if not isinstance(r, dict):
            continue
        rname = r.get("name", "")
        repo_map[rname.lower()] = r
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    for r in repos:
        if not isinstance(r, dict):
            continue
        if r.get("name", "").lower() == username.lower() and len(repos) > 1:
            continue
        latest_repo = r.get("name", "Active")
        pushed = r.get("pushed_at", "")
        if pushed:
            latest_push = pushed.split("T")[0]
        break

    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:3]
    top_langs_str = (
        " / ".join(k for k, _ in top_langs) if top_langs else "Python / TypeScript / C#"
    )

    return {
        "public_repos": public_repos,
        "total_stars": total_stars,
        "latest_repo": latest_repo,
        "latest_push": latest_push,
        "top_langs": top_langs_str,
        "repo_map": repo_map,
    }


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


def make_terminal_and_control_svg(cfg, live, state, theme):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_handle = esc(cfg["username"])
    latest_repo = esc(clip(live["latest_repo"], 26))
    latest_push = esc(live["latest_push"])
    top_langs = esc(clip(live["top_langs"], 28))
    push_line = esc(clip(f"{latest_push} // {top_langs}", 40))
    last_visitor = esc(clip(state.get("last_visitor", user_handle), 18))
    overrides = int(state.get("override_count", 0))
    accent = theme["primary"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="345" viewBox="0 0 800 345">
  <defs>
    <linearGradient id="termBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['secondary']}"/>
      <stop offset="50%" stop-color="{theme['primary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="800" height="345" fill="{CANVAS_BG}"/>

  <rect x="6" y="6" width="788" height="238" rx="14" fill="#0d0d17" stroke="url(#termBorder)" stroke-width="2.2"/>
  <rect x="6" y="6" width="788" height="38" rx="14" fill="#171728"/>
  <rect x="6" y="28" width="788" height="16" fill="#171728"/>

  <circle cx="28" cy="25" r="6" fill="{theme['primary']}"/>
  <circle cx="48" cy="25" r="6" fill="{theme['secondary']}"/>
  <circle cx="68" cy="25" r="6" fill="{theme['tertiary']}"/>
  <text x="92" y="30" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#c0c0dc">RABBiT COMMAND HUD — SYNCED {now_str}</text>

  <text x="26" y="80" font-family="'Consolas', monospace" font-size="16" fill="{theme['primary']}" font-weight="bold">&gt; OPERATOR:</text>
  <text x="158" y="80" font-family="'Consolas', monospace" font-size="16" fill="#ffffff" font-weight="bold">@{user_handle}</text>

  <text x="26" y="114" font-family="'Consolas', monospace" font-size="16" fill="{theme['secondary']}" font-weight="bold">&gt; LAST PUSH:</text>
  <text x="158" y="114" font-family="'Consolas', monospace" font-size="16" fill="{theme['tertiary']}" font-weight="bold">{latest_repo}</text>

  <text x="26" y="148" font-family="'Consolas', monospace" font-size="16" fill="{theme['primary']}" font-weight="bold">&gt; PUSH DATE:</text>
  <text x="158" y="148" font-family="'Consolas', monospace" font-size="14" fill="#d4d4ee" font-weight="bold">{push_line}</text>

  <text x="26" y="182" font-family="'Consolas', monospace" font-size="16" fill="{theme['secondary']}" font-weight="bold">&gt; OVERRIDE:</text>
  <text x="158" y="182" font-family="'Consolas', monospace" font-size="16" fill="{theme['primary']}" font-weight="bold">@{last_visitor} ({overrides} clicks)</text>

  <text x="26" y="218" font-family="'Consolas', monospace" font-size="15.5" fill="{theme['tertiary']}" font-weight="bold">&gt; STATUS: LIVE &amp; LISTENING</text>
  <rect x="282" y="204" width="11" height="16" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0;1" dur="0.85s" repeatCount="indefinite"/>
  </rect>

  <rect x="536" y="60" width="116" height="164" rx="12" fill="#07070d" stroke="{theme['primary']}" stroke-width="1.8"/>
  <text x="594" y="128" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="46" font-weight="900" fill="{theme['primary']}">{live['public_repos']}</text>
  <text x="594" y="160" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">REPOS</text>
  <rect x="555" y="182" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="555" y="182" width="32" height="5" rx="2.5" fill="{theme['primary']}">
    <animate attributeName="x" values="555;601;555" dur="2.1s" repeatCount="indefinite"/>
  </rect>

  <rect x="664" y="60" width="116" height="164" rx="12" fill="#07070d" stroke="{theme['secondary']}" stroke-width="1.8"/>
  <text x="722" y="128" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="46" font-weight="900" fill="{theme['secondary']}">{live['total_stars']}</text>
  <text x="722" y="160" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">STARS</text>
  <rect x="683" y="182" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="683" y="182" width="32" height="5" rx="2.5" fill="{theme['secondary']}">
    <animate attributeName="x" values="683;729;683" dur="2.5s" repeatCount="indefinite"/>
  </rect>

  <rect x="6" y="254" width="788" height="84" rx="12" fill="#0d0d17" stroke="{accent}" stroke-width="1.8"/>
  <rect x="6" y="254" width="8" height="84" rx="4" fill="{accent}"/>
  <rect x="786" y="254" width="8" height="84" rx="4" fill="{accent}"/>
  <text x="400" y="290" text-anchor="middle" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="23" font-weight="900" letter-spacing="1.2" fill="#ffffff">⚡ LIVE NEON CONTROL — CHANGE MY PROFILE COLORS</text>
  <text x="400" y="318" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{accent}">CLICK ANY MODE BELOW &amp; HIT SUBMIT — MY BOT REPAINTS THIS WHOLE PAGE LIVE</text>
</svg>
"""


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


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


def find_asset_file(filename):
    if not filename:
        return None
    direct = os.path.join("assets", filename)
    if os.path.isfile(direct):
        return direct
    if os.path.isfile(filename):
        return filename

    target_low = os.path.basename(filename).lower()
    target_stem = os.path.splitext(target_low)[0]
    target_norm = _norm_key(target_low)

    for folder in ("assets", "."):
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
        if cat in ("gaming", "game") or any(
            k in hay for k in ("game", "gaming", "gta", "fortnite", "mod", "script", "emulator")
        ):
            bg_path = find_asset_file(pool.get("gaming", "gamingcard.jpg"))
            fx = fx or "gaming"
        elif "rabbit" in hay and "tv" in hay:
            bg_path = find_asset_file("RabbitTv2.0.jpg") or find_asset_file(
                pool.get("tv", "tvcard.jpg")
            )
            fx = fx or "rabbit_tv"
        elif any(k in hay for k in ("whatsapp", "r3dfox", "redfox", "messenger", "chat")):
            bg_path = find_asset_file("whatsappredfox.jpg")
            fx = fx or "r3dfox"
        elif any(k in hay for k in ("mirrorcast", "miracast", "cast", "portal", "fire tv")):
            bg_path = find_asset_file("miracast.jpg")
            fx = fx or "mirrorcast"
        elif any(k in hay for k in ("win7", "vxkex", "patcher", "revival", "dll")):
            bg_path = find_asset_file("win7patcher.jpg") or find_asset_file(
                pool.get("computer", "computercard.jpg")
            )
            fx = fx or "win7"
        elif cat == "tv" or any(k in hay for k in ("tv", "stream", "video", "broadcast", "media")):
            bg_path = find_asset_file(pool.get("tv", "tvcard.jpg"))
            fx = fx or "tv"
        elif cat in ("computer", "pc", "hardware") or any(
            k in hay for k in ("windows", "pc", "hardware", "kernel", "system", "linux", "cpu")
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
  <!-- RABBiT TV LIVE SHADER FX: CYBER-EYE FLARE + NEON TUBE SURGE + CRT TEAR -->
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
  <!-- WIN7 REVIVAL LIVE SHADER FX: CRACKLING HIGH-VOLTAGE CPU ARCS -->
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
  <!-- R3DFOX LIVE SHADER FX: ENCRYPTED SIGNAL PULSE + NEON FOX EYE GLINT -->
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
  <!-- MIRRORCAST LIVE SHADER FX: EXPANDING LASER TRANSMISSION RINGS + BEAM SURGE -->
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
  <!-- GAMING LIVE SHADER FX: ARCADE RIG VOLTAGE SURGE + TACTICAL CROSSHAIR -->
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
  <!-- COMPUTER LIVE SHADER FX: LIQUID COOLANT ENERGY FLOW + LOOP PULSE -->
  <g fill="none" pointer-events="none">
    <polyline points="246,56 356,30 370,70 364,178 244,176 246,56" stroke="{sec}" stroke-width="2.2" stroke-dasharray="26 520" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="546;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="246,56 356,30 370,70 364,178 244,176 246,56" stroke="#ffffff" stroke-width="1" stroke-dasharray="12 534">
      <animate attributeName="stroke-dashoffset" values="546;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
  </g>"""

    if fx == "tv":
        return f"""
  <!-- TV BROADCAST LIVE SHADER FX: CRT SWEEP + RACK SIGNAL PULSE -->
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
  <!-- GENERIC UNDERGROUND SHADER FX: HIGH-VOLTAGE CONDUIT SURGE -->
  <g fill="none" pointer-events="none">
    <polyline points="274,16 274,108 308,120 308,204" stroke="{sec}" stroke-width="2.2" stroke-dasharray="18 180" filter="url(#cardSecGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="198;0" dur="2.1s" repeatCount="indefinite"/>
    </polyline>
    <polyline points="330,16 330,90 306,120 338,142 338,204" stroke="{accent}" stroke-width="2.2" stroke-dasharray="20 190" filter="url(#cardGlow{idx})">
      <animate attributeName="stroke-dashoffset" values="210;0" dur="2.5s" repeatCount="indefinite"/>
    </polyline>
  </g>"""


def find_operator_assets():
    portrait = None
    overlay = None

    exact_portrait = os.path.join("assets", "Rabbit.jpg")
    exact_overlay = os.path.join("assets", "Rabbit border mask overlay.png")

    if os.path.exists(exact_portrait):
        portrait = exact_portrait
    if os.path.exists(exact_overlay):
        overlay = exact_overlay

    if os.path.isdir("assets"):
        for fname in sorted(os.listdir("assets")):
            low = fname.lower()
            full = os.path.join("assets", fname)
            if not os.path.isfile(full):
                continue
            if overlay is None and low.endswith(".png") and any(
                k in low for k in ("mask", "border", "overlay")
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
                    )
                )
            ):
                portrait = full

    return portrait, overlay


def _is_valid_image_file(path):
    if not path or not os.path.isfile(path):
        return False
    low = os.path.basename(path).lower()
    if low.endswith((".svg", ".py", ".json", ".yml", ".yaml", ".md", ".txt", ".mp3", ".mp4", ".html")):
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

    # Priority exact & normalized matches for "rabbit message" and related names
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

    # Smart fallback scan across assets/ first, then repo root
    for folder in ("assets", "."):
        if not os.path.isdir(folder):
            continue
        entries = sorted(os.listdir(folder))
        # Pass 1: any image containing both "rabbit" and "message"
        for fname in entries:
            full = os.path.join(folder, fname)
            norm = _norm_key(fname)
            if "rabbit" in norm and "message" in norm and _is_valid_image_file(full):
                return full
        # Pass 2: any image containing message/footer/contact/signal/bunker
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

    # 2x resolution inner canvas (matches 784x324 SVG viewport)
    W, H = 1568, 648
    GW, GH = 784, 324
    resample = getattr(Image, "Resampling", Image).LANCZOS

    c_main = np.array(hex_to_rgb(theme["video_main"]), dtype=np.float32)
    c_sec = np.array(hex_to_rgb(theme["secondary"]), dtype=np.float32)

    # 1. Procedural dark brushed gunmetal steel backdrop on full 1568x648 canvas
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

    # 2. Load & frame the high-def Roger Rabbit bunker portrait cleanly on the right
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

    # Smooth cosine dissolve along the left edge of the photo so it melts into dark steel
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

    # 3. Extract ONLY real glowing neon & monitor pixels from the portrait onto transparent live pulse layer
    p_lo_w = max(1, scale_w // 2)
    p_lo = portrait_hi.resize((p_lo_w, GH), resample)
    larr = np.array(p_lo, dtype=np.float32)
    max_c = larr.max(axis=2)
    min_c = larr.min(axis=2)
    chroma = max_c - min_c
    luma = 0.299 * larr[:, :, 0] + 0.587 * larr[:, :, 1] + 0.114 * larr[:, :, 2]

    neon_mask = np.clip((chroma - 48.0) / 100.0, 0.0, 1.0) * np.clip((max_c - 125.0) / 95.0, 0.0, 1.0)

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

  <text x="630" y="232" font-family="'Consolas', monospace" font-size="10.5" fill="#7c849e">OVERRIDES</text>
  <text x="630" y="249" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{v_sec}">{overrides} LOGGED</text>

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


def build_industrial_backdrop(W, H, cfg, theme):
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    c_main = hex_to_rgb(theme["video_main"])
    c_dim = hex_to_rgb(theme["video_dim"])
    music = cfg.get("music", {})
    title = clip(music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"), 32).upper()
    artist = clip(music.get("artist", cfg["brand_name"]), 24).upper()

    rng = np.random.default_rng(777)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[:, :, 0] = 7.0
    arr[:, :, 1] = 8.0
    arr[:, :, 2] = 11.0

    row_streaks = rng.normal(0.0, 3.2, (H, 1, 1)).astype(np.float32)
    micro_grit = rng.normal(0.0, 2.4, (H, W, 1)).astype(np.float32)
    arr += row_streaks + micro_grit

    d_reactor = np.sqrt(((xx - 166.0) / 190.0) ** 2 + ((yy - 180.0) / 160.0) ** 2)
    d_deck = np.sqrt(((xx - 790.0) / 480.0) ** 2 + ((yy - 245.0) / 145.0) ** 2)
    glow_field = (
        np.clip(1.0 - d_reactor, 0.0, 1.0) ** 2 * 0.16
        + np.clip(1.0 - d_deck, 0.0, 1.0) ** 2 * 0.10
    )
    for ch in range(3):
        arr[:, :, ch] += glow_field * c_main[ch]

    arr[0::3, :, :] *= 0.86

    vx = (xx - W * 0.5) / (W * 0.52)
    vy = (yy - H * 0.5) / (H * 0.55)
    vignette = np.clip(1.0 - 0.36 * (vx * vx + vy * vy), 0.52, 1.0)
    arr *= vignette[:, :, None]

    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(base)

    for gx in range(28, W - 20, 36):
        draw.line([(gx, 26), (gx, H - 26)], fill=(15, 17, 23), width=1)
    for gy in range(34, H - 26, 36):
        draw.line([(20, gy), (W - 20, gy)], fill=(15, 17, 23), width=1)

    for _ in range(38):
        sx = int(rng.integers(24, W - 80))
        sy = int(rng.integers(20, H - 20))
        slen = int(rng.integers(24, 140))
        dy = int(rng.integers(-6, 7))
        shade = int(rng.integers(20, 44))
        draw.line(
            [(sx, sy), (sx + slen, sy + dy)],
            fill=(shade, shade + 2, shade + 6),
            width=1,
        )

    outer = chamfer_poly(8, 8, W - 9, H - 9, 20)
    inner = chamfer_poly(13, 13, W - 14, H - 14, 17)
    draw.polygon(outer, outline=(46, 50, 62))
    draw.line(outer + [outer[0]], fill=(54, 58, 72), width=2)
    draw.line(inner + [inner[0]], fill=c_dim, width=2)

    for stripe_x in range(44, W - 56, 22):
        draw.polygon(
            [
                (stripe_x, 14),
                (stripe_x + 10, 14),
                (stripe_x + 4, 22),
                (stripe_x - 6, 22),
            ],
            fill=(26, 28, 36),
        )
        draw.polygon(
            [
                (stripe_x, H - 22),
                (stripe_x + 10, H - 22),
                (stripe_x + 4, H - 14),
                (stripe_x - 6, H - 14),
            ],
            fill=(26, 28, 36),
        )

    for sx in (44, 66, 88, W - 110, W - 88, W - 66):
        draw.polygon(
            [(sx, 14), (sx + 10, 14), (sx + 4, 22), (sx - 6, 22)], fill=c_dim
        )
        draw.polygon(
            [(sx, H - 22), (sx + 10, H - 22), (sx + 4, H - 14), (sx - 6, H - 14)],
            fill=c_dim,
        )

    for bx, by in [
        (30, 34),
        (W - 31, 34),
        (30, H - 35),
        (W - 31, H - 35),
        (314, 34),
        (314, H - 35),
    ]:
        draw.ellipse(
            (bx - 6, by - 6, bx + 6, by + 6),
            fill=(18, 20, 27),
            outline=(66, 72, 88),
            width=1,
        )
        draw.line([(bx - 3, by - 3), (bx + 3, by + 3)], fill=(95, 102, 120), width=1)

    draw.line([(314, 46), (314, H - 46)], fill=(38, 42, 54), width=2)
    draw.line([(317, 56), (317, H - 56)], fill=c_dim, width=1)

    draw.ellipse((46, 60, 286, 300), fill=(5, 6, 9), outline=(42, 46, 58), width=2)
    draw.ellipse((54, 68, 278, 292), outline=c_dim, width=1)

    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        r0 = 114 if deg % 45 == 0 else 117
        r1 = 123
        x0 = 166 + math.cos(rad) * r0
        y0 = 180 + math.sin(rad) * r0
        x1 = 166 + math.cos(rad) * r1
        y1 = 180 + math.sin(rad) * r1
        col = c_main if deg % 90 == 0 else (58, 62, 76)
        draw.line([(x0, y0), (x1, y1)], fill=col, width=2 if deg % 90 == 0 else 1)

    ear_l = [(145, 152), (120, 82), (138, 76), (146, 96), (151, 88), (160, 145)]
    ear_r = [(172, 145), (186, 82), (206, 78), (214, 108), (196, 102), (187, 152)]
    skull = [
        (124, 168),
        (143, 146),
        (189, 146),
        (208, 168),
        (200, 206),
        (182, 232),
        (150, 232),
        (132, 206),
    ]
    jaw_inner = [(146, 206), (186, 206), (178, 226), (154, 226)]

    draw.polygon(ear_l, fill=(14, 15, 22), outline=(92, 98, 118))
    draw.polygon(ear_r, fill=(14, 15, 22), outline=(92, 98, 118))
    draw.polygon(skull, fill=(16, 17, 25), outline=(105, 112, 134))
    draw.polygon(jaw_inner, fill=(8, 9, 14), outline=(58, 62, 78))

    draw.line([(132, 165), (166, 176), (200, 165)], fill=(70, 76, 94), width=2)
    for vx in (156, 166, 176):
        draw.line([(vx, 210), (vx, 223)], fill=(86, 92, 112), width=2)
    draw.polygon([(161, 194), (171, 194), (166, 202)], fill=c_main)

    static_neon = Image.new("RGB", (W, H), (0, 0, 0))
    sn = ImageDraw.Draw(static_neon)
    sn.line(ear_l + [ear_l[0]], fill=c_main, width=2)
    sn.line(ear_r + [ear_r[0]], fill=c_main, width=2)
    sn.line(skull + [skull[0]], fill=c_main, width=2)
    sn.line(outer + [outer[0]], fill=c_dim, width=2)

    osc_poly = chamfer_poly(334, 118, 1252, 188, 10)
    spec_poly = chamfer_poly(334, 196, 1252, 306, 10)
    db_poly = chamfer_poly(1078, 62, 1252, 110, 8)

    draw.polygon(osc_poly, fill=(3, 4, 6), outline=(48, 52, 66))
    draw.line(osc_poly + [osc_poly[0]], fill=(58, 62, 78), width=2)
    draw.line([(342, 153), (1244, 153)], fill=(18, 20, 28), width=1)
    for tx in range(360, 1240, 44):
        draw.line([(tx, 149), (tx, 157)], fill=(26, 29, 40), width=1)

    draw.polygon(spec_poly, fill=(3, 4, 6), outline=(48, 52, 66))
    draw.line(spec_poly + [spec_poly[0]], fill=(58, 62, 78), width=2)
    draw.line([(342, 282), (1244, 282)], fill=(38, 42, 56), width=1)

    draw.polygon(db_poly, fill=(4, 5, 8), outline=(54, 58, 72))
    draw.line(db_poly + [db_poly[0]], fill=c_dim, width=2)

    draw.rectangle((514, 315, 1252, 326), fill=(4, 5, 8), outline=(46, 50, 64), width=1)

    bold_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    ]
    f_title = load_font(bold_paths, 34)
    f_sub = load_font(mono_paths, 13)
    f_tiny = load_font(mono_paths, 11)

    draw.text(
        (336, 36),
        f"// RABBiT_AUDIO_CORE :: {artist}",
        font=f_sub,
        fill=(142, 150, 174),
    )
    draw.text(
        (1250, 36),
        "RAW_SIGNAL // 44.1KHZ // OVERDRIVE",
        font=f_sub,
        fill=(102, 110, 132),
        anchor="ra",
    )
    draw.text(
        (166, 309),
        "REACTOR // LIVE",
        font=f_tiny,
        fill=(120, 128, 152),
        anchor="ma",
    )

    draw.text((339, 69), title, font=f_title, fill=c_main)
    draw.text((334, 67), title, font=f_title, fill=(242, 245, 252))
    sn.text((336, 68), title, font=f_title, fill=c_dim)

    s_glow = (
        static_neon.resize((320, 90), getattr(Image, "Resampling", Image).BILINEAR)
        .filter(ImageFilter.GaussianBlur(radius=4))
        .resize((W, H), getattr(Image, "Resampling", Image).BILINEAR)
    )
    base = ImageChops.add(base, s_glow)
    base = ImageChops.add(base, static_neon)
    return base


def render_deck_video():
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    with open("profile_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    active_key = state["active_theme"]
    theme = THEMES[active_key]

    mp3_path = cfg.get("music", {}).get("mp3_file", "theme.mp3")
    out_path = "assets/profile_track.mp4"

    if not os.path.exists(mp3_path):
        print(f"Missing {mp3_path}; skipping video render.")
        return

    W, H = 1280, 360
    fps = 20
    sr = 22050

    c_main = hex_to_rgb(theme["video_main"])
    c_hot = hex_to_rgb(theme["video_hot"])
    c_dim = hex_to_rgb(theme["video_dim"])
    c_acc = hex_to_rgb(theme["video_accent"])

    decode = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            mp3_path,
            "-f",
            "f32le",
            "-ac",
            "1",
            "-ar",
            str(sr),
            "-",
        ],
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

    audio_kbps = 112
    target_mb = 8.4
    video_kbps = int(max(150, min(900, (target_mb * 8192.0 / duration) - audio_kbps)))
    maxrate_kbps = int(video_kbps * 1.35)
    bufsize_kbps = int(video_kbps * 2.5)
    print(
        f"Encoding {W}x{H} @ {fps}fps ({duration:.1f}s) -> video {video_kbps}k + audio {audio_kbps}k"
    )

    base_img = build_industrial_backdrop(W, H, cfg, theme)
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
    prng = random.Random(1337)
    prev_bass = 0.0
    total_m, total_s = divmod(duration, 60.0)
    total_str = f"{int(total_m):02d}:{total_s:04.1f}"

    eye_l = [(137, 171), (160, 179), (156, 188), (139, 182)]
    eye_r = [(195, 171), (172, 179), (176, 188), (193, 182)]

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

        rot1 = (i * 2.4) % 360
        rot2 = (-i * 1.7) % 360
        ring_w = 4 if bass > 0.58 else 2
        nd.arc((56, 70, 276, 290), start=rot1, end=rot1 + 78, fill=c_main, width=ring_w)
        nd.arc(
            (56, 70, 276, 290),
            start=rot1 + 180,
            end=rot1 + 258,
            fill=c_main,
            width=ring_w,
        )
        nd.arc((68, 82, 264, 278), start=rot2, end=rot2 + 54, fill=c_acc, width=2)
        nd.arc(
            (68, 82, 264, 278),
            start=rot2 + 180,
            end=rot2 + 234,
            fill=c_acc,
            width=2,
        )

        eye_col = (255, 255, 255) if bass > 0.52 else c_hot
        nd.polygon(eye_l, fill=eye_col, outline=c_main)
        nd.polygon(eye_r, fill=eye_col, outline=c_main)
        if bass > 0.62:
            nd.line([(126, 179), (206, 179)], fill=c_main, width=2)

        center_s = int((i / float(fps)) * sr)
        w_start = max(0, center_s - 256)
        w_chunk = samples[w_start : w_start + 512]
        if len(w_chunk) < 512:
            w_chunk = np.pad(w_chunk, (0, 512 - len(w_chunk)))
        w_sub = w_chunk[::4]
        amp_norm = max(0.06, float(np.max(np.abs(w_sub))))
        gain = min(1.0, frame_rms[i] * 5.2) * 27.0
        pts = []
        for idx_p in range(128):
            px = 344 + idx_p * 7.05
            py = 153.0 - (float(w_sub[idx_p]) / amp_norm) * gain
            py = max(124.0, min(182.0, py))
            pts.append((px, py))
        nd.line(pts, fill=c_main, width=3)
        nd.line(pts, fill=c_hot, width=1)

        for b in range(n_bands):
            bx = 353 + b * 20
            lvl = float(smooth[b])
            bh = max(4, int(lvl * 76))
            y_top = 280 - bh

            nd.rectangle((bx, y_top, bx + 13, 280), fill=c_main)
            if lvl > 0.55:
                hot_h = max(4, int((lvl - 0.45) * 42))
                nd.rectangle(
                    (bx + 2, y_top, bx + 11, min(280, y_top + hot_h)), fill=c_hot
                )

            pk_y = max(202, 280 - int(float(peaks[b]) * 76))
            nd.rectangle((bx, pk_y - 2, bx + 13, pk_y), fill=(255, 255, 255))

            ref_h = max(2, int(bh * 0.24))
            nd.rectangle((bx, 284, bx + 13, min(302, 284 + ref_h)), fill=c_dim)

            if lvl > 0.78 and prng.random() < 0.14 and len(sparks) < 36:
                sparks.append(
                    [
                        float(bx + 6),
                        float(y_top - 2),
                        prng.uniform(-1.6, 1.6),
                        prng.uniform(-4.2, -1.6),
                        prng.randint(8, 16),
                    ]
                )

        for slit_y in range(206, 280, 6):
            nd.line([(342, slit_y), (1244, slit_y)], fill=(0, 0, 0), width=2)

        next_sparks = []
        for sp in sparks:
            sp[0] += sp[2]
            sp[1] += sp[3]
            sp[3] += 0.24
            sp[4] -= 1
            if sp[4] > 0 and 338 < sp[0] < 1248 and 198 < sp[1] < 280:
                col_s = (255, 255, 255) if sp[4] > 6 else c_main
                nd.rectangle(
                    (sp[0] - 1, sp[1] - 1, sp[0] + 1, sp[1] + 1), fill=col_s
                )
                next_sparks.append(sp)
        sparks = next_sparks

        db_val = max(-48.0, min(0.0, 20.0 * math.log10(frame_rms[i] + 1e-6) + 6.0))
        nd.text(
            (1242, 68),
            f"{db_val:+.1f} dB",
            font=f_db,
            fill=c_hot if db_val > -4.0 else c_main,
            anchor="ra",
        )
        meter_fill = int(max(0.0, min(1.0, (db_val + 42.0) / 42.0)) * 156)
        if meter_fill > 2:
            nd.rectangle((1088, 93, 1088 + meter_fill, 101), fill=c_main)
            if meter_fill > 125:
                nd.rectangle(
                    (1088 + 125, 93, 1088 + meter_fill, 101), fill=(255, 255, 255)
                )

        cur_sec = i / float(fps)
        cm, cs = divmod(cur_sec, 60.0)
        nd.text(
            (336, 312),
            f"{int(cm):02d}:{cs:04.1f} / {total_str}",
            font=f_hud,
            fill=c_hot,
        )

        prog = i / float(max(1, n_frames - 1))
        px_end = 516 + max(6, int(prog * 734))
        nd.rectangle((516, 317, px_end, 324), fill=c_main)
        nd.rectangle((max(516, px_end - 8), 316, px_end, 325), fill=(255, 255, 255))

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
        raise RuntimeError(f"ffmpeg encode failed with exit code {rc}")
    size_mb = os.path.getsize(out_path) / (1024.0 * 1024.0)
    print(
        f"Rendered Industrial Cyber-Rabbit Deck: {out_path} ({size_mb:.2f} MB, {n_frames} frames)"
    )


def make_music_deck_svg(cfg, theme, has_mp3):
    music = cfg.get("music", {})
    has_inline = bool((music.get("inline_video_url") or "").strip())

    if has_inline:
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="72" viewBox="0 0 800 72">
  <defs>
    <linearGradient id="vizBarGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['primary']}"/>
      <stop offset="50%" stop-color="{theme['secondary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="72" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="60" rx="12" fill="#0d0d17" stroke="url(#vizBarGrad)" stroke-width="2"/>
  <circle cx="34" cy="36" r="6" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.3s" repeatCount="indefinite"/>
  </circle>
  <text x="54" y="41" font-family="'Consolas', monospace" font-size="15.5" font-weight="bold" fill="#ffffff">⚡ CLICK TO LAUNCH FULL-SCREEN INTERACTIVE AUDIO VISUALIZER</text>
  <text x="748" y="42" font-family="'Consolas', monospace" font-size="20" font-weight="bold" fill="{theme['tertiary']}">&gt;&gt;
    <animate attributeName="x" values="742;756;742" dur="1.2s" repeatCount="indefinite"/>
  </text>
</svg>
"""

    title = esc(clip(music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"), 32))
    artist = esc(music.get("artist", cfg["brand_name"]))
    sub = (
        "CLICK TO LAUNCH LIVE NEON AUDIO PLAYER &amp; VISUALIZER"
        if has_mp3
        else "UPLOAD theme.mp3 TO ACTIVATE FULL NEON AUDIO VISUALIZER"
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


def make_project_card_svg(proj, idx, live, username, theme, cfg):
    accents = [theme["primary"], theme["secondary"], theme["tertiary"], theme["primary"]]
    accent = accents[idx % len(accents)]
    sec = theme["secondary"] if accent != theme["secondary"] else theme["primary"]
    tert = theme["tertiary"]
    dim_bg = theme["video_dim"]

    name = esc(clip(proj["name"], 22))
    tag = esc(clip(proj["tag"], 15))
    repo_name = proj.get("repo", "")

    status_badge = "ACTIVE BUILD"
    meta_label = "ONLINE"
    repo_info = live["repo_map"].get(repo_name.lower())
    card_url = f"https://github.com/{username}?tab=repositories"

    if repo_info:
        card_url = repo_info.get("html_url", card_url)
        stars = int(repo_info.get("stargazers_count", 0))
        lang = repo_info.get("language") or "CODE"
        meta_label = f"{lang.upper()} // ★ {stars}" if stars > 0 else f"{lang.upper()} // LIVE"
        rel = github_request(
            f"https://api.github.com/repos/{username}/{repo_info['name']}/releases/latest"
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
            print(f"Card {idx} ({proj['name']}): wired living 2K art -> {os.path.basename(bg_path)} [fx={fx}]")
        except Exception as e:
            print(f"Card {idx} backdrop note ({bg_path}): {e}")

    surge_durs = ["3.4s", "4.1s", "3.7s", "4.5s"]
    surge_dur = surge_durs[idx % len(surge_durs)]
    trace_dur = f"{3.8 + (idx % 4) * 0.55:.2f}s"

    photo_layers = ""
    if base_b64:
        photo_layers = f"""
    <!-- 2K High-Def Underground Artwork Base -->
    <image x="7" y="7" width="386" height="214" preserveAspectRatio="xMidYMid slice"
           href="data:image/jpeg;base64,{base_b64}"
           xlink:href="data:image/jpeg;base64,{base_b64}"/>
    <!-- Python NumPy-Extracted Live Pulsing Neon Energy Map -->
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

  <polygon points="24,20 144,20 150,26 150,42 24,42" fill="#06070d" fill-opacity="0.88" stroke="{accent}" stroke-opacity="0.72" stroke-width="1.1"/>
  <text x="31" y="35" font-family="'Consolas', monospace" font-size="12" font-weight="bold" fill="{accent}">[{tag}]</text>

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


def make_stack_about_svg(cfg, theme):
    stack = cfg.get("stack", [])[:9]
    colors = [theme["primary"], theme["secondary"], theme["tertiary"]]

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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="325" viewBox="0 0 800 325">
  <rect width="800" height="325" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="313" rx="14" fill="#0d0d17" stroke="{theme['secondary']}" stroke-width="2"/>

  <text x="28" y="44" font-family="'Segoe UI', Arial Black, sans-serif" font-size="21" font-weight="900" letter-spacing="1" fill="{theme['secondary']}">⚡ CORE TECH STACK &amp; ARSENAL</text>
  {''.join(pills)}

  <line x1="28" y1="220" x2="772" y2="220" stroke="#222238" stroke-width="1.5"/>

  <text x="28" y="252" font-family="'Segoe UI', Arial Black, sans-serif" font-size="20" font-weight="900" letter-spacing="1" fill="{theme['primary']}">🐇 ABOUT RABBiT PRODUCTIONS — ONE-MAN STUDIO</text>
  <text x="28" y="280" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="#d8d8f0">Building fast, ad-free, debloated Android TV apps, Windows 7 revival patchers &amp; custom tools.</text>
  <text x="28" y="302" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="{theme['tertiary']}">100% custom Python + GitHub Actions live UI engine — zero third-party profile templates.</text>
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
    <!-- High-Def Seamless Bunker Portrait + Brushed Steel Base -->
    <image x="8" y="8" width="784" height="324" preserveAspectRatio="xMidYMid slice"
           href="data:image/jpeg;base64,{base_b64}"
           xlink:href="data:image/jpeg;base64,{base_b64}"/>
    <!-- NumPy-Extracted Live Flickering ROGER RABBIT Neon & CRT Glow Layer -->
    <image x="8" y="8" width="784" height="324" preserveAspectRatio="xMidYMid slice"
           href="data:image/png;base64,{glow_b64}"
           xlink:href="data:image/png;base64,{glow_b64}">
      <animate attributeName="opacity" values="0.40;1;0.62;1;0.24;0.96;0.40" keyTimes="0;0.22;0.44;0.50;0.54;0.78;1" dur="3.8s" repeatCount="indefinite"/>
    </image>
    <!-- Live Neon Sign High-Voltage Snap Crackle -->
    <g fill="none" stroke-linecap="round" stroke-linejoin="round" filter="url(#ftSecGlow)" opacity="0">
      <polyline points="638,44 662,38 688,36 720,40 748,50" stroke="{v_sec}" stroke-width="2.4"/>
      <polyline points="638,44 662,38 688,36 720,40 748,50" stroke="#ffffff" stroke-width="1"/>
      <animate attributeName="opacity" values="0;0;1;0.15;0.95;0;0" keyTimes="0;0.30;0.32;0.34;0.36;0.41;1" dur="4.1s" repeatCount="indefinite"/>
    </g>
    <!-- Left Comms Terminal Readability Veil -->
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

    <!-- Subtle Industrial Grid Across Left Comms Bay -->
    <rect x="8" y="8" width="490" height="324" fill="url(#ftGrid)"/>

    <!-- Slow Vertical Tactical Scanner Beam -->
    <rect x="8" y="-56" width="784" height="52" fill="url(#ftScan)">
      <animate attributeName="y" values="-56;346" dur="5.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Live Power Conduits Linking Message Panel Into Bunker -->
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

  <!-- Hazard Caution Rails Top & Bottom -->
  {''.join(hazards)}

  <!-- Chamfered Armor Chassis Frame -->
  <polygon points="{outer_pts}" fill="none" stroke="#30364a" stroke-width="2.4"/>
  <polygon points="{inner_pts}" fill="none" stroke="{v_dim}" stroke-width="1.4"/>

  <!-- Continuous High-Voltage Laser Perimeter Trace -->
  <polygon points="{outer_pts}" fill="none" stroke="{v_main}" stroke-width="2.6" stroke-dasharray="96 2080" filter="url(#ftMainGlow)">
    <animate attributeName="stroke-dashoffset" values="2176;0" dur="4.6s" repeatCount="indefinite"/>
  </polygon>
  <polygon points="{outer_pts}" fill="none" stroke="#ffffff" stroke-width="1.1" stroke-dasharray="32 2144">
    <animate attributeName="stroke-dashoffset" values="2176;0" dur="4.6s" repeatCount="indefinite"/>
  </polygon>

  <!-- Heavy Left Neon Power Rail -->
  <polygon points="6,24 13,17 13,323 6,316" fill="{v_main}"/>

  <!-- Corner Hex Armor Bolts -->
  <g fill="#10121b" stroke="#505872" stroke-width="1.2">
    <circle cx="22" cy="24" r="4.5"/><line x1="19" y1="21" x2="25" y2="27"/>
    <circle cx="778" cy="24" r="4.5"/><line x1="775" y1="21" x2="781" y2="27"/>
    <circle cx="22" cy="316" r="4.5"/><line x1="19" y1="313" x2="25" y2="319"/>
    <circle cx="778" cy="316" r="4.5"/><line x1="775" y1="313" x2="781" y2="319"/>
  </g>

  <!-- LEFT DIRECT-COMMS TERMINAL CONTENT -->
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

  <!-- Live Encrypted Transmission Trace Strip -->
  <rect x="32" y="210" width="418" height="30" fill="#04050a" fill-opacity="0.88" stroke="#22283a" stroke-width="1"/>
  <text x="44" y="229" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#8b94b4">TX_LINE</text>
  <polyline points="110,225 148,225 160,215 170,235 182,218 194,232 206,225 258,225 270,214 280,236 292,219 304,230 316,225 388,225 400,216 410,234 422,225 442,225" fill="none" stroke="{v_tert}" stroke-width="2" stroke-dasharray="360" filter="url(#ftSecGlow)">
    <animate attributeName="stroke-dashoffset" values="360;0;-360" dur="2.8s" repeatCount="indefinite"/>
  </polyline>

  <!-- Chamfered High-Voltage Clickable CTA Bar -->
  <polygon points="32,254 440,254 450,264 450,302 42,302 32,292" fill="#0c0914" stroke="url(#ftBtnGrad)" stroke-width="2.2" filter="url(#ftMainGlow)"/>
  <polygon points="32,254 42,254 42,302 32,292" fill="{v_main}"/>
  <text x="58" y="284" font-family="'Consolas', monospace" font-size="15.5" font-weight="bold" fill="#ffffff">▶ CLICK TO SEND DIRECT SIGNAL</text>
  <text x="404" y="285" font-family="'Consolas', monospace" font-size="20" font-weight="bold" fill="{v_tert}">&gt;&gt;
    <animate attributeName="x" values="398;414;398" dur="1.1s" repeatCount="indefinite"/>
  </text>
</svg>
"""


def build_music_player_page(cfg, theme):
    music = cfg.get("music", {})
    title = esc(music.get("title", "RABBiT ANTHEM"))
    artist = esc(music.get("artist", cfg["brand_name"]))
    mp3_name = music.get("mp3_file", "theme.mp3")
    username = cfg["username"]

    os.makedirs("docs", exist_ok=True)
    if os.path.exists(mp3_name):
        shutil.copyfile(mp3_name, os.path.join("docs", mp3_name))

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} // {artist}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      min-height: 100vh;
      background: radial-gradient(circle at top, {theme['bg_b']}, {theme['bg_a']} 70%);
      color: #ffffff;
      font-family: 'Segoe UI', Arial, sans-serif;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}
    .deck {{
      width: 100%;
      max-width: 780px;
      background: #07070c;
      border: 2px solid {theme['video_main']};
      padding: 28px;
      box-shadow: 0 0 40px {theme['video_main']}55;
      text-align: center;
    }}
    .tag {{
      font-family: Consolas, monospace;
      color: #9aa2b8;
      font-weight: bold;
      letter-spacing: 2px;
      font-size: 13px;
      margin-bottom: 10px;
    }}
    h1 {{
      font-size: 32px;
      font-weight: 900;
      text-shadow: 0 0 18px {theme['video_main']};
      margin-bottom: 18px;
    }}
    canvas {{
      width: 100%;
      height: 200px;
      background: #030306;
      border: 1px solid {theme['video_main']}88;
      margin-bottom: 20px;
      display: block;
    }}
    audio {{ width: 100%; margin-bottom: 18px; }}
    .btn {{
      display: inline-block;
      padding: 12px 24px;
      background: #100b14;
      border: 2px solid {theme['video_main']};
      color: #ffffff;
      text-decoration: none;
      font-family: Consolas, monospace;
      font-weight: bold;
      font-size: 14px;
      cursor: pointer;
      margin: 6px;
    }}
    .btn:hover {{ background: {theme['video_main']}; color: #050509; }}
  </style>
</head>
<body>
  <div class="deck">
    <div class="tag">// RABBiT_AUDIO_CORE :: INDUSTRIAL VISUALIZER</div>
    <h1>{title}</h1>
    <canvas id="viz" width="720" height="200"></canvas>
    <audio id="player" controls autoplay loop src="./{esc(mp3_name)}"></audio>
    <div>
      <button class="btn" onclick="startAudio()">▶ ENGAGE OVERDRIVE</button>
      <a class="btn" href="https://github.com/{esc(username)}">⬅ RETURN TO PROFILE</a>
    </div>
  </div>
  <script>
    const audio = document.getElementById('player');
    const canvas = document.getElementById('viz');
    const ctx = canvas.getContext('2d');
    let ctxAudio, analyser, dataArray, started = false;

    function startAudio() {{
      if (!started) {{
        const AC = window.AudioContext || window.webkitAudioContext;
        ctxAudio = new AC();
        const src = ctxAudio.createMediaElementSource(audio);
        analyser = ctxAudio.createAnalyser();
        analyser.fftSize = 128;
        src.connect(analyser);
        analyser.connect(ctxAudio.destination);
        dataArray = new Uint8Array(analyser.frequencyBinCount);
        started = true;
        draw();
      }}
      if (ctxAudio && ctxAudio.state === 'suspended') ctxAudio.resume();
      audio.play().catch(() => {{}});
    }}

    audio.addEventListener('play', () => {{ if (!started) startAudio(); }});

    function draw() {{
      requestAnimationFrame(draw);
      analyser.getByteFrequencyData(dataArray);
      ctx.fillStyle = '#030306';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      const barW = (canvas.width / dataArray.length) * 1.6;
      let x = 0;
      for (let i = 0; i < dataArray.length; i++) {{
        const h = (dataArray[i] / 255) * (canvas.height - 20);
        ctx.shadowColor = '{theme["video_main"]}';
        ctx.shadowBlur = 12;
        ctx.fillStyle = '{theme["video_main"]}';
        ctx.fillRect(x, canvas.height - h, barW - 3, h);
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(x, canvas.height - h - 3, barW - 3, 2);
        x += barW;
      }}
      ctx.shadowBlur = 0;
    }}
  </script>
</body>
</html>
"""
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(page_html)


def build_readme(cfg, card_urls, has_showcase):
    username = cfg["username"]
    repo_url = f"https://github.com/{username}/{username}"
    pages_url = f"https://{username}.github.io/{username}/"
    inline_video = (cfg.get("music", {}).get("inline_video_url") or "").strip()

    btn_links = {}
    for key, tdata in THEMES.items():
        title = urllib.parse.quote(f"[THEME] {key}")
        body = urllib.parse.quote(
            f"Just click the green 'Submit new issue' button below!\n\n"
            f"My GitHub bot will repaint my entire profile to {tdata['label']}, "
            f"log your username on my live HUD, and auto-close this ticket in ~15 seconds."
        )
        btn_links[key] = f"{repo_url}/issues/new?title={title}&body={body}"

    if inline_video:
        sound_section = (
            f"</div>\n\n{inline_video}\n\n<div align=\"center\">\n"
            f'<a href="{pages_url}"><img src="./assets/music_deck.svg" width="100%" alt="Launch Full-Screen Visualizer" /></a>\n'
        )
    else:
        sound_section = (
            f'<a href="{pages_url}"><img src="./assets/music_deck.svg" width="100%" alt="RABBiT Sound System" /></a>\n'
        )

    card_rows = []
    for i in range(0, len(card_urls), 2):
        if i + 1 < len(card_urls):
            card_rows.append(
                f'<a href="{card_urls[i]}"><img src="./assets/card_{i}.svg" width="50%" alt="Project {i + 1}" /></a>'
                f'<a href="{card_urls[i + 1]}"><img src="./assets/card_{i + 1}.svg" width="50%" alt="Project {i + 2}" /></a>'
            )
        else:
            card_rows.append(
                f'<a href="{card_urls[i]}"><img src="./assets/card_{i}.svg" width="50%" alt="Project {i + 1}" /></a>'
            )
    cards_block = "\n".join(card_rows) + ("\n" if card_rows else "")

    showcase_line = (
        '<img src="./assets/operator_showcase.svg" width="100%" alt="Roger Rabbit // Core Developer" />\n'
        if has_showcase
        else ""
    )

    return f"""<div align="center">
<a href="https://github.com/{username}?tab=repositories"><img src="./assets/banner.svg" width="100%" alt="RABBiT PRODUCTIONS" /></a>
<img src="./assets/hud_and_control.svg" width="100%" alt="Live Command HUD & Neon Control" />
<a href="{btn_links['grunge-pink']}"><img src="./assets/btn_grunge-pink.svg" width="50%" alt="Grunge Pink" /></a><a href="{btn_links['cyber-cyan']}"><img src="./assets/btn_cyber-cyan.svg" width="50%" alt="Cyber Cyan" /></a>
<a href="{btn_links['toxic-green']}"><img src="./assets/btn_toxic-green.svg" width="50%" alt="Toxic Green" /></a><a href="{btn_links['overdrive-red']}"><img src="./assets/btn_overdrive-red.svg" width="50%" alt="Overdrive Red" /></a>
{sound_section}<img src="./assets/projects_header.svg" width="100%" alt="Flagship Builds" />
{cards_block}{showcase_line}<img src="./assets/stack_about.svg" width="100%" alt="Core Tech Stack & Studio Bio" />
<a href="{repo_url}/issues/new?title=%5BHELLO%5D+Project+Inquiry&body=Tell+me+what+you+want+to+build!"><img src="./assets/footer.svg" width="100%" alt="Send Rabbit a Message" /></a>
</div>
"""


def main():
    if "--render-video" in sys.argv:
        render_deck_video()
        return

    with open("profile_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    state = handle_visitor_interaction(state, username)

    active_key = state["active_theme"]
    theme = THEMES[active_key]

    os.makedirs("assets", exist_ok=True)
    live = get_live_data(username)
    music = cfg.get("music", {})
    mp3_file = music.get("mp3_file", "theme.mp3")
    has_mp3 = os.path.exists(mp3_file)

    with open("assets/banner.svg", "w", encoding="utf-8") as f:
        f.write(make_banner_svg(cfg, theme))

    with open("assets/hud_and_control.svg", "w", encoding="utf-8") as f:
        f.write(make_terminal_and_control_svg(cfg, live, state, theme))

    with open("assets/projects_header.svg", "w", encoding="utf-8") as f:
        f.write(
            make_section_header_svg(
                "🚀 CLICKABLE FLAGSHIP BUILDS",
                "LIVE VERSIONS PULLED AUTOMATICALLY FROM GITHUB — CLICK ANY CARD TO LAUNCH",
                theme,
                "secondary",
            )
        )

    with open("assets/video_sig.txt", "w", encoding="utf-8") as f:
        f.write(
            f"v6-industrial|{active_key}|{music.get('title', '')}|{music.get('artist', '')}"
        )

    with open("assets/music_deck.svg", "w", encoding="utf-8") as f:
        f.write(make_music_deck_svg(cfg, theme, has_mp3))

    card_urls = []
    for idx, proj in enumerate(cfg["featured_projects"]):
        svg_code, url = make_project_card_svg(proj, idx, live, username, theme, cfg)
        with open(f"assets/card_{idx}.svg", "w", encoding="utf-8") as f:
            f.write(svg_code)
        card_urls.append(url)

    for key, tdata in THEMES.items():
        with open(f"assets/btn_{key}.svg", "w", encoding="utf-8") as f:
            f.write(make_theme_button_svg(key, tdata, key == active_key))

    showcase_svg = make_operator_showcase_svg(cfg, state, theme)
    has_showcase = showcase_svg is not None
    if has_showcase:
        with open("assets/operator_showcase.svg", "w", encoding="utf-8") as f:
            f.write(showcase_svg)

    with open("assets/stack_about.svg", "w", encoding="utf-8") as f:
        f.write(make_stack_about_svg(cfg, theme))

    with open("assets/footer.svg", "w", encoding="utf-8") as f:
        f.write(make_footer_svg(cfg, theme))

    build_music_player_page(cfg, theme)

    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(build_readme(cfg, card_urls, has_showcase))

    print(
        f"Rabbit Neon Engine v10 complete. Active theme: {active_key} | Cards: {len(card_urls)} | Showcase: {has_showcase}"
    )


if __name__ == "__main__":
    main()