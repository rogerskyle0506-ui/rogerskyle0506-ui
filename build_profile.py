import html
import json
import os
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
        "bg_b": "#1a0818",
        "bg_c": "#07141c",
    },
    "cyber-cyan": {
        "label": "CYBER CYAN",
        "primary": "#00f0ff",
        "secondary": "#ff007f",
        "tertiary": "#a855f7",
        "bg_a": "#070b12",
        "bg_b": "#081c24",
        "bg_c": "#160a24",
    },
    "toxic-green": {
        "label": "TOXIC GREEN",
        "primary": "#39ff14",
        "secondary": "#00f0ff",
        "tertiary": "#ff007f",
        "bg_a": "#070d08",
        "bg_b": "#0c1f0e",
        "bg_c": "#081820",
    },
    "overdrive-red": {
        "label": "OVERDRIVE RED",
        "primary": "#ff2a4b",
        "secondary": "#ff9e00",
        "tertiary": "#00f0ff",
        "bg_a": "#0e0709",
        "bg_b": "#24090e",
        "bg_c": "#1c1206",
    },
}


def esc(text):
    return html.escape(str(text), quote=True)


def github_request(url, method="GET", payload=None):
    headers = {
        "User-Agent": "Rabbit-Neon-Engine",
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

    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:4]
    top_langs_str = (
        " / ".join(k for k, _ in top_langs) if top_langs else "TypeScript / Python / React"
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
        20%, 24%, 55% { opacity: 0.35; }
      }
      @keyframes glitchA {
        0%, 88%, 100% { transform: translate(0px, 0px); opacity: 0.45; }
        90% { transform: translate(-4px, 1px); opacity: 0.9; }
        92% { transform: translate(3px, -2px); opacity: 0.8; }
        94% { transform: translate(-2px, 0px); opacity: 0.5; }
      }
      @keyframes glitchB {
        0%, 88%, 100% { transform: translate(0px, 0px); opacity: 0.4; }
        91% { transform: translate(4px, -1px); opacity: 0.9; }
        93% { transform: translate(-3px, 2px); opacity: 0.85; }
        95% { transform: translate(2px, 0px); opacity: 0.4; }
      }
      @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.3; }
      }
      @keyframes spinSlow {
        from { transform: rotate(0deg); }
        to { transform: rotate(360deg); }
      }
      @keyframes floatUp {
        0% { transform: translateY(18px); opacity: 0; }
        30% { opacity: 0.85; }
        100% { transform: translateY(-28px); opacity: 0; }
      }
      .neon-flicker { animation: flicker 4.5s infinite; }
      .glitch-cyan { animation: glitchA 3.6s infinite; }
      .glitch-pink { animation: glitchB 3.6s infinite; }
      .pulse-eye { animation: pulse 1.6s ease-in-out infinite; }
      .halo { transform-origin: 84px 124px; animation: spinSlow 14s linear infinite; }
      .spark1 { animation: floatUp 3.2s linear infinite; }
      .spark2 { animation: floatUp 4.4s linear 1.1s infinite; }
      .spark3 { animation: floatUp 3.8s linear 2.2s infinite; }
    ]]>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="250" viewBox="0 0 860 250">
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
      <stop offset="50%" stop-color="{theme['secondary']}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{theme['secondary']}" stop-opacity="0"/>
    </linearGradient>

    <pattern id="cyberGrid" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M 28 0 L 0 0 0 28" fill="none" stroke="{theme['secondary']}" stroke-opacity="0.08" stroke-width="1"/>
    </pattern>

    <pattern id="crtLines" width="4" height="4" patternUnits="userSpaceOnUse">
      <line x1="0" y1="0" x2="4" y2="0" stroke="#000000" stroke-opacity="0.34" stroke-width="1"/>
    </pattern>

    <filter id="glowPrimary" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="5" flood-color="{theme['primary']}" flood-opacity="0.9"/>
    </filter>
    <filter id="glowSecondary" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="{theme['secondary']}" flood-opacity="0.85"/>
    </filter>
  </defs>

  <!-- Animated Grunge Backdrop -->
  <rect width="860" height="250" rx="16" fill="url(#bgShift)"/>
  <rect width="860" height="250" rx="16" fill="url(#cyberGrid)"/>
  <rect width="860" height="250" rx="16" fill="url(#crtLines)"/>

  <!-- Sweeping Neon Scanner Light -->
  <rect x="-180" y="0" width="180" height="250" fill="url(#laserBeam)">
    <animate attributeName="x" values="-180;920" dur="4.2s" repeatCount="indefinite"/>
  </rect>

  <!-- Floating Grunge Sparks -->
  <circle class="spark1" cx="120" cy="195" r="2.5" fill="{theme['primary']}"/>
  <circle class="spark2" cx="460" cy="215" r="2" fill="{theme['secondary']}"/>
  <circle class="spark3" cx="690" cy="190" r="2.8" fill="{theme['tertiary']}"/>

  <!-- Rotating Tech Ring Behind Rabbit -->
  <g class="halo">
    <circle cx="84" cy="124" r="54" fill="none" stroke="{theme['secondary']}" stroke-width="1.5" stroke-dasharray="14 10 4 10" opacity="0.65"/>
    <circle cx="84" cy="124" r="46" fill="none" stroke="{theme['primary']}" stroke-width="1" stroke-dasharray="6 14" opacity="0.5"/>
  </g>

  <!-- Grunge Neon Rabbit Mascot -->
  <g transform="translate(48, 62)" class="neon-flicker" filter="url(#glowPrimary)">
    <polygon points="20,56 8,4 32,30" fill="#100818" stroke="{theme['primary']}" stroke-width="3.2" stroke-linejoin="round"/>
    <polygon points="52,56 64,4 40,30" fill="#100818" stroke="{theme['secondary']}" stroke-width="3.2" stroke-linejoin="round"/>
    <polygon points="15,60 36,44 57,60 50,94 36,106 22,94" fill="#0d0814" stroke="{theme['primary']}" stroke-width="3.2" stroke-linejoin="round"/>
    <!-- Cyber Visor Slit -->
    <line x1="21" y1="74" x2="51" y2="74" stroke="{theme['secondary']}" stroke-width="1.2" opacity="0.5"/>
    <circle class="pulse-eye" cx="28" cy="74" r="3.6" fill="{theme['tertiary']}"/>
    <circle class="pulse-eye" cx="44" cy="74" r="3.6" fill="{theme['tertiary']}"/>
    <polygon points="32,86 40,86 36,92" fill="{theme['secondary']}"/>
  </g>

  <!-- RGB Glitching Brand Title -->
  <text class="glitch-cyan" x="165" y="102" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="46" font-weight="900" letter-spacing="3" fill="{theme['secondary']}">{brand}</text>
  <text class="glitch-pink" x="159" y="98" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="46" font-weight="900" letter-spacing="3" fill="{theme['primary']}">{brand}</text>
  <text x="162" y="100" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="46" font-weight="900" letter-spacing="3" fill="#ffffff" filter="url(#glowPrimary)">{brand}</text>

  <!-- Tagline -->
  <text x="164" y="136" font-family="'Consolas', 'Courier New', monospace" font-size="13.5" font-weight="bold" fill="{theme['secondary']}" letter-spacing="1.2">{tagline}</text>

  <!-- Live Status Pill -->
  <rect x="164" y="156" width="380" height="30" rx="6" fill="#0a0a12" stroke="{theme['tertiary']}" stroke-width="1.3" stroke-opacity="0.9"/>
  <circle cx="182" cy="171" r="5" fill="{theme['tertiary']}">
    <animate attributeName="r" values="4;6;4" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="196" y="175" font-family="'Consolas', monospace" font-size="12" font-weight="bold" fill="{theme['tertiary']}">{status}</text>

  <!-- Active Neon Mode Tag -->
  <rect x="556" y="156" width="170" height="30" rx="6" fill="#0a0a12" stroke="{theme['primary']}" stroke-width="1.2"/>
  <text x="641" y="175" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{theme['primary']}">MODE: {esc(theme['label'])}</text>

  <!-- Animated Equalizer Bars (Right Side) -->
  <g transform="translate(755, 68)" filter="url(#glowSecondary)">
    <rect x="0" y="60" width="8" height="40" rx="3" fill="{theme['primary']}">
      <animate attributeName="height" values="18;72;28;60;18" dur="1.4s" repeatCount="indefinite"/>
      <animate attributeName="y" values="82;28;72;40;82" dur="1.4s" repeatCount="indefinite"/>
    </rect>
    <rect x="14" y="40" width="8" height="60" rx="3" fill="{theme['secondary']}">
      <animate attributeName="height" values="55;22;80;34;55" dur="1.1s" repeatCount="indefinite"/>
      <animate attributeName="y" values="45;78;20;66;45" dur="1.1s" repeatCount="indefinite"/>
    </rect>
    <rect x="28" y="30" width="8" height="70" rx="3" fill="{theme['tertiary']}">
      <animate attributeName="height" values="30;85;20;64;30" dur="1.6s" repeatCount="indefinite"/>
      <animate attributeName="y" values="70;15;80;36;70" dur="1.6s" repeatCount="indefinite"/>
    </rect>
    <rect x="42" y="50" width="8" height="50" rx="3" fill="{theme['primary']}">
      <animate attributeName="height" values="65;24;50;78;65" dur="1.25s" repeatCount="indefinite"/>
      <animate attributeName="y" values="35;76;50;22;35" dur="1.25s" repeatCount="indefinite"/>
    </rect>
    <rect x="56" y="45" width="8" height="55" rx="3" fill="{theme['secondary']}">
      <animate attributeName="height" values="20;60;35;82;20" dur="1.5s" repeatCount="indefinite"/>
      <animate attributeName="y" values="80;40;65;18;80" dur="1.5s" repeatCount="indefinite"/>
    </rect>
  </g>

  <!-- Animated Energy Track -->
  <rect x="164" y="208" width="654" height="4" rx="2" fill="#1b1b2b"/>
  <rect x="164" y="208" width="190" height="4" rx="2" fill="url(#neonFlow)">
    <animate attributeName="x" values="164;628;164" dur="3.6s" repeatCount="indefinite"/>
  </rect>

  <!-- Flowing Neon Frame Border -->
  <rect x="2.5" y="2.5" width="855" height="245" rx="15" fill="none" stroke="url(#neonFlow)" stroke-width="3"/>
</svg>
"""


def make_terminal_svg(cfg, live, state, theme):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_handle = esc(cfg["username"])
    latest_repo = esc(live["latest_repo"])
    latest_push = esc(live["latest_push"])
    top_langs = esc(live["top_langs"])
    last_visitor = esc(state.get("last_visitor", user_handle))
    overrides = int(state.get("override_count", 0))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="210" viewBox="0 0 860 210">
  <defs>
    <linearGradient id="termBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['secondary']}"/>
      <stop offset="50%" stop-color="{theme['primary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="860" height="210" rx="14" fill="#0d0d16" stroke="url(#termBorder)" stroke-width="2"/>
  <rect width="860" height="34" rx="14" fill="#171726"/>
  <rect y="20" width="860" height="14" fill="#171726"/>

  <!-- Window Controls -->
  <circle cx="22" cy="17" r="5.5" fill="{theme['primary']}"/>
  <circle cx="40" cy="17" r="5.5" fill="{theme['secondary']}"/>
  <circle cx="58" cy="17" r="5.5" fill="{theme['tertiary']}"/>
  <text x="80" y="21" font-family="'Consolas', monospace" font-size="12" fill="#9a9ab8">rabbit@command-hud:~/live-api — synced {now_str}</text>

  <!-- Live Command Lines -->
  <text x="26" y="68" font-family="'Consolas', monospace" font-size="14" fill="{theme['primary']}" font-weight="bold">&gt; OPERATOR:</text>
  <text x="158" y="68" font-family="'Consolas', monospace" font-size="14" fill="#f5f5ff">@{user_handle} // {esc(cfg['location'])}</text>

  <text x="26" y="98" font-family="'Consolas', monospace" font-size="14" fill="{theme['secondary']}" font-weight="bold">&gt; LAST PUSH:</text>
  <text x="158" y="98" font-family="'Consolas', monospace" font-size="14" fill="{theme['tertiary']}" font-weight="bold">{latest_repo}</text>
  <text x="412" y="98" font-family="'Consolas', monospace" font-size="12.5" fill="#8b8ba8">[{latest_push}]</text>

  <text x="26" y="128" font-family="'Consolas', monospace" font-size="14" fill="{theme['primary']}" font-weight="bold">&gt; TOP CODE:</text>
  <text x="158" y="128" font-family="'Consolas', monospace" font-size="14" fill="#f5f5ff">{top_langs}</text>

  <text x="26" y="158" font-family="'Consolas', monospace" font-size="14" fill="{theme['secondary']}" font-weight="bold">&gt; LAST OVERRIDE:</text>
  <text x="174" y="158" font-family="'Consolas', monospace" font-size="14" fill="{theme['primary']}" font-weight="bold">@{last_visitor}</text>
  <text x="345" y="158" font-family="'Consolas', monospace" font-size="12.5" fill="#9a9ab8">({overrides} live clicks)</text>

  <text x="26" y="188" font-family="'Consolas', monospace" font-size="13" fill="{theme['tertiary']}">&gt; STATUS: AWAITING NEXT VISITOR SIGNAL</text>
  <rect x="336" y="176" width="9" height="14" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0;1" dur="0.9s" repeatCount="indefinite"/>
  </rect>

  <!-- Animated Stat Pods -->
  <rect x="572" y="50" width="128" height="136" rx="10" fill="#090910" stroke="{theme['primary']}" stroke-width="1.4"/>
  <text x="636" y="106" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="38" font-weight="900" fill="{theme['primary']}">{live['public_repos']}</text>
  <text x="636" y="134" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" fill="#b4b4cc">PUBLIC REPOS</text>
  <rect x="596" y="152" width="80" height="4" rx="2" fill="#1e1e30"/>
  <rect x="596" y="152" width="32" height="4" rx="2" fill="{theme['primary']}">
    <animate attributeName="x" values="596;644;596" dur="2.2s" repeatCount="indefinite"/>
  </rect>

  <rect x="712" y="50" width="128" height="136" rx="10" fill="#090910" stroke="{theme['secondary']}" stroke-width="1.4"/>
  <text x="776" y="106" text-anchor="middle" font-family="'Segoe UI', Arial, sans-serif" font-size="38" font-weight="900" fill="{theme['secondary']}">{live['total_stars']}</text>
  <text x="776" y="134" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" fill="#b4b4cc">TOTAL STARS</text>
  <rect x="736" y="152" width="80" height="4" rx="2" fill="#1e1e30"/>
  <rect x="736" y="152" width="32" height="4" rx="2" fill="{theme['secondary']}">
    <animate attributeName="x" values="736;784;736" dur="2.6s" repeatCount="indefinite"/>
  </rect>
</svg>
"""


def make_project_card_svg(proj, idx, live, username, theme):
    accents = [theme["primary"], theme["secondary"], theme["tertiary"], theme["primary"]]
    accent = accents[idx % len(accents)]
    name = esc(proj["name"])
    tag = esc(proj["tag"])
    desc = esc(proj["desc"])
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
            status_badge = f"LIVE {rel['tag_name']}"
        elif repo_info.get("pushed_at"):
            status_badge = f"UPD {repo_info['pushed_at'].split('T')[0]}"

    status_badge = esc(status_badge)

    line1, line2 = desc, ""
    if len(desc) > 46:
        cut = desc.rfind(" ", 0, 46)
        if cut == -1:
            cut = 46
        line1 = desc[:cut]
        line2 = desc[cut:].strip()

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="165" viewBox="0 0 420 165">
  <defs>
    <linearGradient id="scan{idx}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{accent}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <rect width="420" height="165" rx="12" fill="#10101b" stroke="{accent}" stroke-width="1.6" stroke-opacity="0.85"/>
  <rect x="0" y="0" width="7" height="165" rx="3.5" fill="{accent}"/>

  <!-- Moving Top Neon Pulse -->
  <rect x="-120" y="0" width="120" height="3" fill="url(#scan{idx})">
    <animate attributeName="x" values="-120;440" dur="{2.8 + idx * 0.45:.2f}s" repeatCount="indefinite"/>
  </rect>

  <!-- Category Tag -->
  <text x="22" y="30" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{accent}">[{tag}]</text>

  <!-- Live Status Badge -->
  <rect x="278" y="13" width="126" height="24" rx="6" fill="#090910" stroke="{theme['tertiary']}" stroke-width="1.1"/>
  <circle cx="292" cy="25" r="3.5" fill="{theme['tertiary']}">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.5s" repeatCount="indefinite"/>
  </circle>
  <text x="348" y="29" text-anchor="middle" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" fill="{theme['tertiary']}">{status_badge}</text>

  <!-- Project Title & Description -->
  <text x="22" y="64" font-family="'Segoe UI', Arial, sans-serif" font-size="22" font-weight="900" fill="#ffffff">{name}</text>
  <text x="22" y="92" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#b4b4cc">{line1}</text>
  <text x="22" y="112" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#b4b4cc">{line2}</text>

  <!-- Click Prompt Footer -->
  <line x1="22" y1="128" x2="398" y2="128" stroke="#222238" stroke-width="1"/>
  <text x="22" y="149" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{accent}">CLICK TO LAUNCH REPO</text>
  <text x="382" y="149" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{accent}">&gt;&gt;
    <animate attributeName="x" values="376;386;376" dur="1.2s" repeatCount="indefinite"/>
  </text>
</svg>
"""
    return svg, card_url


def make_theme_button_svg(theme_key, theme_data, is_active):
    color = theme_data["primary"]
    label = esc(theme_data["label"])
    stroke_w = "2.6" if is_active else "1.4"
    status_txt = "ACTIVE" if is_active else "CLICK"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="46" viewBox="0 0 200 46">
  <rect x="2" y="2" width="196" height="42" rx="10" fill="#0d0d16" stroke="{color}" stroke-width="{stroke_w}"/>
  <circle cx="22" cy="23" r="5" fill="{color}">
    <animate attributeName="opacity" values="1;0.25;1" dur="1.4s" repeatCount="indefinite"/>
  </circle>
  <text x="36" y="21" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="#ffffff">{label}</text>
  <text x="36" y="35" font-family="'Consolas', monospace" font-size="9.5" fill="{color}">[{status_txt}]</text>
</svg>
"""


def build_readme(cfg, card_urls, active_theme_key):
    username = cfg["username"]
    repo_url = f"https://github.com/{username}/{username}"

    buttons_html = []
    for key, tdata in THEMES.items():
        title = urllib.parse.quote(f"[THEME] {key}")
        body = urllib.parse.quote(
            f"Just hit the green 'Submit new issue' button below!\n\n"
            f"My GitHub bot will switch the live profile to {tdata['label']}, "
            f"log your username on the live HUD, and auto-close this ticket in ~15 seconds."
        )
        issue_link = f"{repo_url}/issues/new?title={title}&body={body}"
        buttons_html.append(
            f'<a href="{issue_link}"><img src="./assets/btn_{key}.svg" width="23.5%" alt="Switch to {tdata["label"]}" /></a>'
        )

    btn_row = " &nbsp; ".join(buttons_html)
    stack_line = " &nbsp;⚡&nbsp; ".join(f"**`{item}`**" for item in cfg["stack"])

    return f"""<div align="center">

<a href="https://github.com/{username}?tab=repositories">
  <img src="./assets/banner.svg" alt="{cfg['brand_name']} Animated Banner" width="100%" />
</a>

<br/>

<img src="./assets/live_terminal.svg" alt="Live Interactive HUD" width="100%" />

### ⚡ LIVE INTERACTIVE CONTROL — CLICK TO CHANGE MY PROFILE'S NEON COLOR
<sub><i>Click any mode below &amp; hit Submit — my GitHub bot redraws my whole profile live and stamps your username onto the HUD above.</i></sub>

<p align="center">
  {btn_row}
</p>

---

### 🚀 CLICKABLE FLAGSHIP BUILDS

<p align="center">
  <a href="{card_urls[0]}"><img src="./assets/card_0.svg" width="48.5%" alt="Project 1" /></a>
  &nbsp;
  <a href="{card_urls[1]}"><img src="./assets/card_1.svg" width="48.5%" alt="Project 2" /></a>
</p>
<p align="center">
  <a href="{card_urls[2]}"><img src="./assets/card_2.svg" width="48.5%" alt="Project 3" /></a>
  &nbsp;
  <a href="{card_urls[3]}"><img src="./assets/card_3.svg" width="48.5%" alt="Project 4" /></a>
</p>

</div>

---

<details>
<summary><b>🛠️ CLICK TO EXPAND — CORE TECH STACK &amp; CAPABILITIES</b></summary>
<br/>
<div align="center">

{stack_line}

<br/><br/>

- **Android &amp; Google TV Engineering:** Custom streaming apps, D-pad &amp; air-mouse UI, built-in OTA updaters, zero ads or tracking.
- **Legacy OS Revival:** Bringing modern apps, browsers, and games back to life on Windows 7 with custom patchers and DLL triage tools.
- **Cloud-Native Solo Pipeline:** 100% browser-driven CI/CD pipelines via GitHub Actions building signed APKs, Windows EXEs, and live self-updating web tools.

</div>
</details>

<details>
<summary><b>🐇 CLICK TO EXPAND — ABOUT RABBiT PRODUCTIONS &amp; CONTACT</b></summary>
<br/>

**One-man build studio based in Ontario, Canada.**  
I build fast, ad-free, debloated tools for Android, Google TV, Windows, and the web — no bloated frameworks, no trackers, and no fake templates. Everything you see on this page is generated live by my own custom Python + GitHub Actions engine.

- 💡 **Want a custom app, patcher, or collab?** [Open a quick message here]({repo_url}/issues/new?title=%5BHELLO%5D+Project+Inquiry&body=Tell+me+what+you+want+to+build!)
- 🔥 **Browse all builds:** [View all repositories](https://github.com/{username}?tab=repositories)

</details>

<br/>
<div align="center">
<sub>⚡ 100% Custom Moving Neon Engine • Zero Third-Party Profile Generators • Auto-Synced via GitHub Actions</sub>
</div>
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

    with open("assets/banner.svg", "w", encoding="utf-8") as f:
        f.write(make_banner_svg(cfg, theme))

    with open("assets/live_terminal.svg", "w", encoding="utf-8") as f:
        f.write(make_terminal_svg(cfg, live, state, theme))

    card_urls = []
    for idx, proj in enumerate(cfg["featured_projects"][:4]):
        svg_code, url = make_project_card_svg(proj, idx, live, username, theme)
        with open(f"assets/card_{idx}.svg", "w", encoding="utf-8") as f:
            f.write(svg_code)
        card_urls.append(url)

    for key, tdata in THEMES.items():
        with open(f"assets/btn_{key}.svg", "w", encoding="utf-8") as f:
            f.write(make_theme_button_svg(key, tdata, key == active_key))

    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(build_readme(cfg, card_urls, active_key))

    print(f"Rabbit Neon Engine complete. Active theme: {active_key}")


if __name__ == "__main__":
    main()
