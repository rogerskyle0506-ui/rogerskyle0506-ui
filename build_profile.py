import html
import json
import os
import shutil
import urllib.parse
import urllib.request
from datetime import datetime, timezone

THEMES = {
    "grunge-pink": {
        "label": "GRUNGE PINK",
        "primary": "#ff007f",
        "secondary": "#00f0ff",
        "tertiary": "#39ff14",
        "bg_a": "#09090f",
        "bg_b": "#1b0819",
        "bg_c": "#07161f",
    },
    "cyber-cyan": {
        "label": "CYBER CYAN",
        "primary": "#00f0ff",
        "secondary": "#ff007f",
        "tertiary": "#b366ff",
        "bg_a": "#070b12",
        "bg_b": "#08202b",
        "bg_c": "#180a29",
    },
    "toxic-green": {
        "label": "TOXIC GREEN",
        "primary": "#39ff14",
        "secondary": "#00f0ff",
        "tertiary": "#ff007f",
        "bg_a": "#070e08",
        "bg_b": "#0d2410",
        "bg_c": "#081c24",
    },
    "overdrive-red": {
        "label": "OVERDRIVE RED",
        "primary": "#ff2a4b",
        "secondary": "#ffae00",
        "tertiary": "#00f0ff",
        "bg_a": "#0f0709",
        "bg_b": "#29090f",
        "bg_c": "#211406",
    },
}


def esc(text):
    return html.escape(str(text), quote=True)


def clip(text, max_len):
    s = str(text)
    return s if len(s) <= max_len else s[: max_len - 3].rstrip() + "..."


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
        "User-Agent": "Rabbit-Neon-Engine-V2",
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
    tagline = esc(cfg["tagline"])
    status = esc(cfg["status_text"])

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
      .halo { transform-origin: 78px 128px; animation: spinSlow 14s linear infinite; }
    ]]>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="255" viewBox="0 0 800 255">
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

  <rect width="800" height="255" rx="16" fill="url(#bgShift)"/>
  <rect width="800" height="255" rx="16" fill="url(#cyberGrid)"/>
  <rect width="800" height="255" rx="16" fill="url(#crtLines)"/>

  <!-- Sweeping Scanner -->
  <rect x="-180" y="0" width="180" height="255" fill="url(#laserBeam)">
    <animate attributeName="x" values="-180;860" dur="4s" repeatCount="indefinite"/>
  </rect>

  <!-- Rotating Halo + Mascot -->
  <g class="halo">
    <circle cx="78" cy="128" r="54" fill="none" stroke="{theme['secondary']}" stroke-width="1.8" stroke-dasharray="14 10 4 10" opacity="0.7"/>
    <circle cx="78" cy="128" r="46" fill="none" stroke="{theme['primary']}" stroke-width="1.2" stroke-dasharray="6 14" opacity="0.55"/>
  </g>
  <g transform="translate(42, 66)" class="neon-flicker" filter="url(#glowPrimary)">
    <polygon points="20,56 8,4 32,30" fill="#100818" stroke="{theme['primary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <polygon points="52,56 64,4 40,30" fill="#100818" stroke="{theme['secondary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <polygon points="15,60 36,44 57,60 50,94 36,106 22,94" fill="#0d0814" stroke="{theme['primary']}" stroke-width="3.4" stroke-linejoin="round"/>
    <circle class="pulse-eye" cx="28" cy="74" r="4" fill="{theme['tertiary']}"/>
    <circle class="pulse-eye" cx="44" cy="74" r="4" fill="{theme['tertiary']}"/>
    <polygon points="32,86 40,86 36,92" fill="{theme['secondary']}"/>
  </g>

  <!-- Big Glitch Title -->
  <text class="glitch-cyan" x="155" y="96" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="44" font-weight="900" letter-spacing="2" fill="{theme['secondary']}">{brand}</text>
  <text class="glitch-pink" x="149" y="92" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="44" font-weight="900" letter-spacing="2" fill="{theme['primary']}">{brand}</text>
  <text x="152" y="94" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="44" font-weight="900" letter-spacing="2" fill="#ffffff" filter="url(#glowPrimary)">{brand}</text>

  <!-- Readable Tagline -->
  <text x="154" y="132" font-family="'Segoe UI', Arial, sans-serif" font-size="14.5" font-weight="800" fill="{theme['secondary']}" letter-spacing="0.8">{tagline}</text>

  <!-- Big Readable Status Pills -->
  <rect x="154" y="154" width="352" height="38" rx="8" fill="#0a0a12" stroke="{theme['tertiary']}" stroke-width="1.6"/>
  <circle cx="174" cy="173" r="6" fill="{theme['tertiary']}">
    <animate attributeName="r" values="4.5;7;4.5" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="190" y="179" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{theme['tertiary']}">{status}</text>

  <rect x="518" y="154" width="182" height="38" rx="8" fill="#0a0a12" stroke="{theme['primary']}" stroke-width="1.6"/>
  <text x="609" y="179" text-anchor="middle" font-family="'Consolas', monospace" font-size="13.5" font-weight="bold" fill="{theme['primary']}">{esc(theme['label'])}</text>

  <!-- Equalizer Bars -->
  <g transform="translate(716, 66)" filter="url(#glowSecondary)">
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

  <!-- Energy Track -->
  <rect x="154" y="214" width="614" height="5" rx="2.5" fill="#1b1b2b"/>
  <rect x="154" y="214" width="180" height="5" rx="2.5" fill="url(#neonFlow)">
    <animate attributeName="x" values="154;588;154" dur="3.4s" repeatCount="indefinite"/>
  </rect>

  <rect x="2.5" y="2.5" width="795" height="250" rx="15" fill="none" stroke="url(#neonFlow)" stroke-width="3"/>
</svg>
"""


def make_terminal_svg(cfg, live, state, theme):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_handle = esc(cfg["username"])
    latest_repo = esc(clip(live["latest_repo"], 25))
    latest_push = esc(live["latest_push"])
    top_langs = esc(clip(live["top_langs"], 26))
    last_visitor = esc(clip(state.get("last_visitor", user_handle), 18))
    overrides = int(state.get("override_count", 0))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="245" viewBox="0 0 800 245">
  <defs>
    <linearGradient id="termBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['secondary']}"/>
      <stop offset="50%" stop-color="{theme['primary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="800" height="245" rx="14" fill="#0b0b14" stroke="url(#termBorder)" stroke-width="2.2"/>
  <rect width="800" height="38" rx="14" fill="#171728"/>
  <rect y="22" width="800" height="16" fill="#171728"/>

  <circle cx="24" cy="19" r="6" fill="{theme['primary']}"/>
  <circle cx="44" cy="19" r="6" fill="{theme['secondary']}"/>
  <circle cx="64" cy="19" r="6" fill="{theme['tertiary']}"/>
  <text x="88" y="24" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#c0c0dc">RABBiT COMMAND HUD — SYNCED {now_str}</text>

  <!-- Big Crisp Zero-Overlap Lines -->
  <text x="26" y="76" font-family="'Consolas', monospace" font-size="17" fill="{theme['primary']}" font-weight="bold">&gt; OPERATOR:</text>
  <text x="166" y="76" font-family="'Consolas', monospace" font-size="17" fill="#ffffff" font-weight="bold">@{user_handle}</text>

  <text x="26" y="112" font-family="'Consolas', monospace" font-size="17" fill="{theme['secondary']}" font-weight="bold">&gt; LAST PUSH:</text>
  <text x="166" y="112" font-family="'Consolas', monospace" font-size="17" fill="{theme['tertiary']}" font-weight="bold">{latest_repo}</text>

  <text x="26" y="148" font-family="'Consolas', monospace" font-size="17" fill="{theme['primary']}" font-weight="bold">&gt; PUSH DATE:</text>
  <text x="166" y="148" font-family="'Consolas', monospace" font-size="17" fill="#d4d4ee" font-weight="bold">{latest_push}   //   {top_langs}</text>

  <text x="26" y="184" font-family="'Consolas', monospace" font-size="17" fill="{theme['secondary']}" font-weight="bold">&gt; OVERRIDE:</text>
  <text x="166" y="184" font-family="'Consolas', monospace" font-size="17" fill="{theme['primary']}" font-weight="bold">@{last_visitor} ({overrides} clicks)</text>

  <text x="26" y="220" font-family="'Consolas', monospace" font-size="16" fill="{theme['tertiary']}" font-weight="bold">&gt; STATUS: LIVE &amp; LISTENING</text>
  <rect x="292" y="205" width="11" height="17" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0;1" dur="0.85s" repeatCount="indefinite"/>
  </rect>

  <!-- Big Live Stat Pods -->
  <rect x="530" y="56" width="118" height="164" rx="12" fill="#07070d" stroke="{theme['primary']}" stroke-width="1.8"/>
  <text x="589" y="124" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="46" font-weight="900" fill="{theme['primary']}">{live['public_repos']}</text>
  <text x="589" y="156" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">REPOS</text>
  <rect x="550" y="178" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="550" y="178" width="32" height="5" rx="2.5" fill="{theme['primary']}">
    <animate attributeName="x" values="550;596;550" dur="2.1s" repeatCount="indefinite"/>
  </rect>

  <rect x="662" y="56" width="118" height="164" rx="12" fill="#07070d" stroke="{theme['secondary']}" stroke-width="1.8"/>
  <text x="721" y="124" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="46" font-weight="900" fill="{theme['secondary']}">{live['total_stars']}</text>
  <text x="721" y="156" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="#e2e2f8">STARS</text>
  <rect x="682" y="178" width="78" height="5" rx="2.5" fill="#1d1d30"/>
  <rect x="682" y="178" width="32" height="5" rx="2.5" fill="{theme['secondary']}">
    <animate attributeName="x" values="682;728;682" dur="2.5s" repeatCount="indefinite"/>
  </rect>
</svg>
"""


def make_section_header_svg(title, subtitle, theme, accent_key="primary"):
    accent = theme[accent_key]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="86" viewBox="0 0 800 86">
  <rect width="800" height="86" rx="12" fill="#0b0b14" stroke="{accent}" stroke-width="1.8"/>
  <rect x="0" y="0" width="8" height="86" rx="4" fill="{accent}"/>
  <rect x="792" y="0" width="8" height="86" rx="4" fill="{accent}"/>
  <text x="400" y="38" text-anchor="middle" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="24" font-weight="900" letter-spacing="1.5" fill="#ffffff">{esc(title)}</text>
  <text x="400" y="66" text-anchor="middle" font-family="'Consolas', monospace" font-size="14.5" font-weight="bold" fill="{accent}">{esc(subtitle)}</text>
</svg>
"""


def make_theme_button_svg(theme_key, theme_data, is_active):
    color = theme_data["primary"]
    label = esc(theme_data["label"])
    bg = "#150e1c" if is_active else "#0b0b14"
    stroke_w = "3.2" if is_active else "2"
    status_txt = "● CURRENTLY ACTIVE" if is_active else "▶ CLICK TO SWITCH LIVE"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="88" viewBox="0 0 400 88">
  <rect x="3" y="3" width="394" height="82" rx="12" fill="{bg}" stroke="{color}" stroke-width="{stroke_w}"/>
  <rect x="3" y="3" width="10" height="82" rx="5" fill="{color}"/>
  <circle cx="36" cy="44" r="9" fill="{color}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.3s" repeatCount="indefinite"/>
  </circle>
  <text x="60" y="40" font-family="'Segoe UI', Arial Black, sans-serif" font-size="23" font-weight="900" letter-spacing="1" fill="#ffffff">{label}</text>
  <text x="60" y="66" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{color}">{status_txt}</text>
  <text x="358" y="52" font-family="'Consolas', monospace" font-size="22" font-weight="bold" fill="{color}">&gt;&gt;
    <animate attributeName="x" values="352;364;352" dur="1.2s" repeatCount="indefinite"/>
  </text>
</svg>
"""


def make_music_deck_svg(cfg, theme, has_mp3):
    music = cfg.get("music", {})
    title = esc(clip(music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"), 34))
    artist = esc(music.get("artist", cfg["brand_name"]))
    sub = (
        "CLICK TO LAUNCH LIVE NEON AUDIO PLAYER &amp; VISUALIZER"
        if has_mp3
        else "UPLOAD theme.mp3 TO ACTIVATE FULL NEON AUDIO VISUALIZER"
    )

    bars = []
    colors = [theme["primary"], theme["secondary"], theme["tertiary"]]
    for i in range(8):
        bx = 638 + i * 16
        c = colors[i % 3]
        dur = 0.9 + (i % 4) * 0.22
        bars.append(
            f'<rect x="{bx}" y="60" width="10" height="40" rx="3" fill="{c}">'
            f'<animate attributeName="height" values="18;{68 + (i%3)*12};26;{56 + (i%2)*18};18" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="92;{42 - (i%3)*12};84;{54 - (i%2)*18};92" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="145" viewBox="0 0 800 145">
  <defs>
    <linearGradient id="deckGlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['primary']}"/>
      <stop offset="50%" stop-color="{theme['secondary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="800" height="145" rx="14" fill="#0b0b14" stroke="url(#deckGlow)" stroke-width="2.4"/>

  <!-- Pulsing Play Disc -->
  <circle cx="72" cy="72" r="44" fill="#120d1d" stroke="{theme['primary']}" stroke-width="3">
    <animate attributeName="stroke-opacity" values="1;0.35;1" dur="1.6s" repeatCount="indefinite"/>
  </circle>
  <polygon points="62,50 62,94 96,72" fill="{theme['tertiary']}"/>

  <!-- Track Info -->
  <text x="138" y="42" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{theme['secondary']}">⚡ RABBiT SOUND SYSTEM // {artist}</text>
  <text x="138" y="78" font-family="'Segoe UI', Arial Black, sans-serif" font-size="25" font-weight="900" fill="#ffffff">{title}</text>
  <text x="138" y="106" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{theme['tertiary']}">▶ {sub}</text>

  <!-- Live Progress Rail -->
  <rect x="138" y="120" width="475" height="6" rx="3" fill="#1e1e33"/>
  <rect x="138" y="120" width="160" height="6" rx="3" fill="url(#deckGlow)">
    <animate attributeName="x" values="138;453;138" dur="4.5s" repeatCount="indefinite"/>
  </rect>

  <!-- Equalizer Bars -->
  <g>{''.join(bars)}</g>
</svg>
"""


def make_project_card_svg(proj, idx, live, username, theme):
    accents = [theme["primary"], theme["secondary"], theme["tertiary"], theme["primary"]]
    accent = accents[idx % len(accents)]
    name = esc(clip(proj["name"], 24))
    tag = esc(clip(proj["tag"], 16))
    repo_name = proj.get("repo", "")

    status_badge = "ACTIVE BUILD"
    repo_info = live["repo_map"].get(repo_name.lower())
    card_url = f"https://github.com/{username}?tab=repositories"

    if repo_info:
        card_url = repo_info.get("html_url", card_url)
        rel = github_request(
            f"https://api.github.com/repos/{username}/{repo_info['name']}/releases/latest"
        )
        if rel and rel.get("tag_name"):
            clean_tag = rel["tag_name"].replace("-nightly", "").replace("-alpha", "")
            status_badge = clip(clean_tag, 13)
        elif repo_info.get("pushed_at"):
            status_badge = repo_info["pushed_at"].split("T")[0]

    status_badge = esc(status_badge)
    l1, l2, l3 = wrap_lines(proj["desc"], 36, max_lines=3)

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="220" viewBox="0 0 400 220">
  <defs>
    <linearGradient id="scan{idx}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{accent}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <rect x="2" y="2" width="396" height="216" rx="14" fill="#0d0d17" stroke="{accent}" stroke-width="2"/>
  <rect x="2" y="2" width="8" height="216" rx="4" fill="{accent}"/>

  <!-- Moving Neon Pulse -->
  <rect x="-130" y="2" width="130" height="4" fill="url(#scan{idx})">
    <animate attributeName="x" values="-130;420" dur="{2.7 + idx * 0.45:.2f}s" repeatCount="indefinite"/>
  </rect>

  <!-- Category Tag -->
  <text x="22" y="34" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{accent}">[{tag}]</text>

  <!-- Wide Clean Status Badge -->
  <rect x="226" y="13" width="156" height="30" rx="7" fill="#07070d" stroke="{theme['tertiary']}" stroke-width="1.4"/>
  <circle cx="242" cy="28" r="4.5" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="312" y="33" text-anchor="middle" font-family="'Consolas', monospace" font-size="13" font-weight="bold" fill="{theme['tertiary']}">{status_badge}</text>

  <!-- Big Readable Title & Description -->
  <text x="22" y="78" font-family="'Segoe UI', Arial Black, sans-serif" font-size="24" font-weight="900" fill="#ffffff">{name}</text>
  <text x="22" y="110" font-family="'Segoe UI', Arial, sans-serif" font-size="16" fill="#d4d4ec">{esc(l1)}</text>
  <text x="22" y="133" font-family="'Segoe UI', Arial, sans-serif" font-size="16" fill="#d4d4ec">{esc(l2)}</text>
  <text x="22" y="156" font-family="'Segoe UI', Arial, sans-serif" font-size="16" fill="#d4d4ec">{esc(l3)}</text>

  <!-- Clickable Footer -->
  <line x1="22" y1="172" x2="378" y2="172" stroke="#24243b" stroke-width="1.5"/>
  <text x="22" y="199" font-family="'Consolas', monospace" font-size="15.5" font-weight="bold" fill="{accent}">CLICK TO LAUNCH REPO</text>
  <text x="352" y="199" font-family="'Consolas', monospace" font-size="18" font-weight="bold" fill="{accent}">&gt;&gt;
    <animate attributeName="x" values="346;360;346" dur="1.2s" repeatCount="indefinite"/>
  </text>
</svg>
"""
    return svg, card_url


def make_stack_about_svg(cfg, theme):
    stack = cfg.get("stack", [])[:9]
    colors = [theme["primary"], theme["secondary"], theme["tertiary"]]

    pills = []
    # Lay out cleanly in rows of 3 big readable neon chips
    for i, item in enumerate(stack):
        row = i // 3
        col = i % 3
        px = 28 + col * 252
        py = 62 + row * 48
        c = colors[i % 3]
        pills.append(
            f'<rect x="{px}" y="{py}" width="236" height="36" rx="8" fill="#07070e" stroke="{c}" stroke-width="1.6"/>'
            f'<circle cx="{px + 18}" cy="{py + 18}" r="4.5" fill="{c}"/>'
            f'<text x="{px + 34}" y="{py + 23}" font-family="\'Consolas\', monospace" font-size="15.5" font-weight="bold" fill="#ffffff">{esc(clip(item, 18))}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="315" viewBox="0 0 800 315">
  <rect width="800" height="315" rx="14" fill="#0b0b14" stroke="{theme['secondary']}" stroke-width="2"/>

  <text x="28" y="40" font-family="'Segoe UI', Arial Black, sans-serif" font-size="21" font-weight="900" letter-spacing="1" fill="{theme['secondary']}">⚡ CORE TECH STACK &amp; ARSENAL</text>
  {''.join(pills)}

  <line x1="28" y1="216" x2="772" y2="216" stroke="#222238" stroke-width="1.5"/>

  <text x="28" y="248" font-family="'Segoe UI', Arial Black, sans-serif" font-size="20" font-weight="900" letter-spacing="1" fill="{theme['primary']}">🐇 ABOUT RABBiT PRODUCTIONS — ONE-MAN STUDIO</text>
  <text x="28" y="276" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="#d8d8f0">Building fast, ad-free, debloated Android TV apps, Windows 7 revival patchers &amp; custom tools.</text>
  <text x="28" y="298" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="{theme['tertiary']}">100% custom Python + GitHub Actions live UI engine — zero third-party profile templates.</text>
</svg>
"""


def make_footer_svg(theme):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="88" viewBox="0 0 800 88">
  <defs>
    <linearGradient id="footGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['primary']}"/>
      <stop offset="50%" stop-color="{theme['secondary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="88" rx="14" fill="#0b0b14" stroke="url(#footGrad)" stroke-width="2.4"/>
  <text x="400" y="38" text-anchor="middle" font-family="'Segoe UI', Arial Black, sans-serif" font-size="20" font-weight="900" fill="#ffffff">💬 WANT A CUSTOM APP, PATCHER, OR COLLAB?</text>
  <text x="400" y="66" text-anchor="middle" font-family="'Consolas', monospace" font-size="15.5" font-weight="bold" fill="{theme['tertiary']}">▶ CLICK HERE TO SEND A DIRECT SIGNAL TO RABBiT PRODUCTIONS &gt;&gt;</text>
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
      max-width: 740px;
      background: #0b0b14;
      border: 2px solid {theme['primary']};
      border-radius: 18px;
      padding: 28px;
      box-shadow: 0 0 35px {theme['primary']}55;
      text-align: center;
    }}
    .tag {{
      font-family: Consolas, monospace;
      color: {theme['secondary']};
      font-weight: bold;
      letter-spacing: 2px;
      font-size: 14px;
      margin-bottom: 10px;
    }}
    h1 {{
      font-size: 32px;
      font-weight: 900;
      text-shadow: 0 0 14px {theme['primary']};
      margin-bottom: 18px;
    }}
    canvas {{
      width: 100%;
      height: 180px;
      background: #06060b;
      border: 1px solid {theme['secondary']}88;
      border-radius: 12px;
      margin-bottom: 20px;
      display: block;
    }}
    audio {{
      width: 100%;
      margin-bottom: 18px;
    }}
    .btn {{
      display: inline-block;
      padding: 12px 24px;
      border-radius: 10px;
      background: #140e1f;
      border: 2px solid {theme['tertiary']};
      color: {theme['tertiary']};
      text-decoration: none;
      font-family: Consolas, monospace;
      font-weight: bold;
      font-size: 15px;
      cursor: pointer;
      margin: 6px;
    }}
    .btn:hover {{ background: {theme['tertiary']}; color: #050509; }}
  </style>
</head>
<body>
  <div class="deck">
    <div class="tag">⚡ RABBiT SOUND SYSTEM // LIVE VISUALIZER</div>
    <h1>{title}</h1>
    <canvas id="viz" width="680" height="180"></canvas>
    <audio id="player" controls autoplay loop src="./{esc(mp3_name)}"></audio>
    <div>
      <button class="btn" onclick="startAudio()">▶ PLAY / BOOST VISUALIZER</button>
      <a class="btn" href="https://github.com/{esc(username)}">⬅ BACK TO GITHUB PROFILE</a>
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
      ctx.fillStyle = '#06060b';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      const barW = (canvas.width / dataArray.length) * 1.6;
      let x = 0;
      const colors = ['{theme["primary"]}', '{theme["secondary"]}', '{theme["tertiary"]}'];
      for (let i = 0; i < dataArray.length; i++) {{
        const h = (dataArray[i] / 255) * (canvas.height - 16);
        ctx.fillStyle = colors[i % 3];
        ctx.fillRect(x, canvas.height - h, barW - 3, h);
        x += barW;
      }}
    }}
  </script>
</body>
</html>
"""
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(page_html)


def build_readme(cfg, card_urls):
    username = cfg["username"]
    repo_url = f"https://github.com/{username}/{username}"
    pages_url = f"https://{username}.github.io/{username}/"
    inline_video = (cfg.get("music", {}).get("inline_video_url") or "").strip()

    theme_keys = list(THEMES.keys())
    btn_links = {}
    for key in theme_keys:
        tdata = THEMES[key]
        title = urllib.parse.quote(f"[THEME] {key}")
        body = urllib.parse.quote(
            f"Just click the green 'Submit new issue' button below!\n\n"
            f"My GitHub bot will repaint my entire profile to {tdata['label']}, "
            f"log your username on my live HUD, and auto-close this ticket in ~15 seconds."
        )
        btn_links[key] = f"{repo_url}/issues/new?title={title}&body={body}"

    video_block = f"\n\n{inline_video}\n" if inline_video else ""

    return f"""<div align="center">
<a href="https://github.com/{username}?tab=repositories"><img src="./assets/banner.svg" width="100%" alt="RABBiT PRODUCTIONS" /></a>
<img src="./assets/live_terminal.svg" width="100%" alt="Live Command HUD" />
<img src="./assets/control_header.svg" width="100%" alt="Live Neon Control Deck" />
<a href="{btn_links['grunge-pink']}"><img src="./assets/btn_grunge-pink.svg" width="49.5%" alt="Grunge Pink" /></a><a href="{btn_links['cyber-cyan']}"><img src="./assets/btn_cyber-cyan.svg" width="49.5%" alt="Cyber Cyan" /></a>
<a href="{btn_links['toxic-green']}"><img src="./assets/btn_toxic-green.svg" width="49.5%" alt="Toxic Green" /></a><a href="{btn_links['overdrive-red']}"><img src="./assets/btn_overdrive-red.svg" width="49.5%" alt="Overdrive Red" /></a>
<a href="{pages_url}"><img src="./assets/music_deck.svg" width="100%" alt="RABBiT Sound System" /></a>
<img src="./assets/projects_header.svg" width="100%" alt="Flagship Builds" />
<a href="{card_urls[0]}"><img src="./assets/card_0.svg" width="49.5%" alt="Project 1" /></a><a href="{card_urls[1]}"><img src="./assets/card_1.svg" width="49.5%" alt="Project 2" /></a>
<a href="{card_urls[2]}"><img src="./assets/card_2.svg" width="49.5%" alt="Project 3" /></a><a href="{card_urls[3]}"><img src="./assets/card_3.svg" width="49.5%" alt="Project 4" /></a>
<img src="./assets/stack_about.svg" width="100%" alt="Core Tech Stack & Studio Bio" />
<a href="{repo_url}/issues/new?title=%5BHELLO%5D+Project+Inquiry&body=Tell+me+what+you+want+to+build!"><img src="./assets/footer.svg" width="100%" alt="Contact RABBiT PRODUCTIONS" /></a>
</div>{video_block}
"""


def main():
    with open("profile_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    state = handle_visitor_interaction(state, username)

    active_key = state["active_theme"]
    theme = THEMES[active_key]

    os.makedirs("assets", exist_ok=True)
    live = get_live_data(username)
    mp3_file = cfg.get("music", {}).get("mp3_file", "theme.mp3")
    has_mp3 = os.path.exists(mp3_file)

    with open("assets/banner.svg", "w", encoding="utf-8") as f:
        f.write(make_banner_svg(cfg, theme))

    with open("assets/live_terminal.svg", "w", encoding="utf-8") as f:
        f.write(make_terminal_svg(cfg, live, state, theme))

    with open("assets/control_header.svg", "w", encoding="utf-8") as f:
        f.write(
            make_section_header_svg(
                "⚡ LIVE NEON CONTROL — CHANGE MY PROFILE COLORS",
                "CLICK ANY MODE BELOW & HIT SUBMIT — MY BOT REPAINTS THIS WHOLE PAGE LIVE",
                theme,
                "primary",
            )
        )

    with open("assets/projects_header.svg", "w", encoding="utf-8") as f:
        f.write(
            make_section_header_svg(
                "🚀 CLICKABLE FLAGSHIP BUILDS",
                "LIVE VERSIONS PULLED AUTOMATICALLY FROM GITHUB — CLICK ANY CARD TO LAUNCH",
                theme,
                "secondary",
            )
        )

    with open("assets/music_deck.svg", "w", encoding="utf-8") as f:
        f.write(make_music_deck_svg(cfg, theme, has_mp3))

    card_urls = []
    for idx, proj in enumerate(cfg["featured_projects"][:4]):
        svg_code, url = make_project_card_svg(proj, idx, live, username, theme)
        with open(f"assets/card_{idx}.svg", "w", encoding="utf-8") as f:
            f.write(svg_code)
        card_urls.append(url)

    for key, tdata in THEMES.items():
        with open(f"assets/btn_{key}.svg", "w", encoding="utf-8") as f:
            f.write(make_theme_button_svg(key, tdata, key == active_key))

    with open("assets/stack_about.svg", "w", encoding="utf-8") as f:
        f.write(make_stack_about_svg(cfg, theme))

    with open("assets/footer.svg", "w", encoding="utf-8") as f:
        f.write(make_footer_svg(theme))

    build_music_player_page(cfg, theme)

    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(build_readme(cfg, card_urls))

    print(f"Rabbit Neon Engine v2 complete. Active theme: {active_key}")


if __name__ == "__main__":
    main()
