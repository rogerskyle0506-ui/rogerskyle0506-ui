import base64
import hashlib
import html
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ENGINES_DIR = os.path.abspath("engines")
if os.path.isdir(ENGINES_DIR) and ENGINES_DIR not in sys.path:
    sys.path.insert(0, ENGINES_DIR)

try:
    import music_engine
except ImportError:
    music_engine = None

try:
    import hud_fx_engine
except ImportError:
    hud_fx_engine = None

try:
    import header_banner_engine
except ImportError:
    header_banner_engine = None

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
        "User-Agent": "Rabbit-Neon-Engine-V17.4.1",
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
                        f"Head back to [`@{username}`](https://github.com/{username}) and refresh in ~30 seconds!"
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
        "repos_list": [r for r in repos if isinstance(r, dict)],
    }


def _has_word(hay, keywords):
    """Word-boundary matcher so 'modular' never matches 'mod' and 'JavaScript' never matches 'script'."""
    for kw in keywords:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", hay):
            return True
    return False


def _clean_repo_title(rname):
    """Formats repo slugs cleanly (title-casing all-lowercase slugs while preserving mixed case like f-TAP)."""
    cleaned = re.sub(r"[_-]+", " ", str(rname or "REPO")).strip()
    if not cleaned:
        return "REPO"
    acronyms = {"jb", "tv", "ui", "ux", "ai", "api", "hud", "tap", "os", "pc", "wp", "hr", "cv", "win7"}
    if cleaned == cleaned.lower():
        words = []
        for w in cleaned.split():
            if w in acronyms:
                words.append("Win7" if w == "win7" else w.upper())
            else:
                words.append(w.capitalize())
        cleaned = " ".join(words)
    return clip(cleaned, 22)


def _clean_repo_desc(desc):
    """Strips leading Markdown headings (e.g. '# Win7 Revival...') from GitHub repo descriptions."""
    text = re.sub(r"^\s*#+\s*", "", str(desc or "")).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _infer_tag_and_fx_from_repo(repo_info, idx):
    name = str(repo_info.get("name", "REPO"))
    desc = _clean_repo_desc(repo_info.get("description") or "")
    lang = str(repo_info.get("language") or "")
    hay = f"{name} {desc} {lang}".lower()

    if _has_word(hay, ("rabbit",)) and _has_word(hay, ("tv",)):
        return "ANDROID & TV", "rabbit_tv", "RabbitTv2.0.jpg"
    if _has_word(hay, ("win7", "vxkex", "patcher", "revival", "dll")):
        return "WIN7 PATCHER", "win7", "win7patcher.jpg"
    if _has_word(hay, ("whatsapp", "r3dfox", "redfox", "messenger", "chat")):
        return "WIN7 ADD-ON", "r3dfox", "whatsappredfox.jpg"
    if _has_word(hay, ("mirrorcast", "miracast", "cast", "portal", "fire tv")):
        return "CASTING SUITE", "mirrorcast", "miracast.jpg"
    if _has_word(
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
        return "EMPLOYMENT SUITE", "employment", "employmentcard.jpg"
    if _has_word(hay, ("game", "gaming", "gta", "fortnite", "emulator", "unity", "godot", "arcade", "rpg", "modding")):
        return "GAMING BUILD", "gaming", "gamingcard.jpg"
    if _has_word(hay, ("tv", "stream", "streaming", "video", "broadcast", "media")):
        return "MEDIA & TV", "tv", "tvcard.jpg"
    if _has_word(hay, ("windows", "pc", "hardware", "kernel", "system", "linux", "cpu")):
        return "SYSTEM TOOL", "computer", "computercard.jpg"

    generics = ("generic1.jpg", "generic2.jpg")
    tag = (lang.upper() + " BUILD") if lang else "ACTIVE BUILD"
    return clip(tag, 15), "generic", generics[idx % len(generics)]


def _find_live_replacement_repo(proj, unmatched_repos):
    """
    If a configured featured_project repo was renamed/replaced on GitHub (which would 404),
    matches it to the live replacement repo using explicit match_keywords or distinctive token overlap.
    """
    if not unmatched_repos:
        return None

    explicit_kws = [str(k).lower().strip() for k in (proj.get("match_keywords") or []) if str(k).strip()]
    p_hay = " ".join(
        [
            str(proj.get("name", "")),
            str(proj.get("repo", "")),
            str(proj.get("tag", "")),
            str(proj.get("desc", "")),
        ]
    ).lower()
    if not explicit_kws and ("win7" in p_hay or "vxkex" in p_hay or "windows-7" in p_hay):
        explicit_kws = ["windows-7-compatib", "win7", "vxkex"]

    stop = {
        "the", "and", "for", "with", "from", "app", "tool", "tools", "build", "suite",
        "addon", "add", "modern", "fixes", "live", "active", "repo", "project", "custom",
    }
    proj_tokens = {
        t for t in re.findall(r"[a-z0-9]{3,}", f"{proj.get('repo', '')} {proj.get('name', '')}".lower())
        if t not in stop
    }

    best_repo = None
    best_score = 0
    for r in unmatched_repos:
        rname = str(r.get("name", ""))
        rdesc = str(r.get("description") or "")
        rhay = f"{rname} {rdesc}".lower()
        score = 0
        for kw in explicit_kws:
            if kw in rhay:
                score += 4
        rtokens = {
            t for t in re.findall(r"[a-z0-9]{3,}", rhay)
            if t not in stop
        }
        overlap = proj_tokens & rtokens
        score += len(overlap) * 2
        if score >= 4 and score > best_score:
            best_score = score
            best_repo = r

    return best_repo


def resolve_featured_projects(cfg, live):
    """
    Merges configured featured_projects with ANY newly created public repos
    (excluding the profile repo itself and forks/privates):
      - Automatically heals renamed/replaced featured repos (e.g. Win7 Revival -> live repo)
        so dead 404 links & duplicate cards never appear.
      - Skips dead configured repos that no longer exist on GitHub.
      - Auto-discovers new public repos with clean titles, tags, artwork, and live links.
    """
    username = str(cfg.get("username", "")).lower()
    configured = list(cfg.get("featured_projects") or [])
    repos_list = live.get("repos_list") or []

    if not repos_list:
        return configured

    live_public = [
        r for r in repos_list
        if not r.get("fork") and not r.get("private")
        and str(r.get("name", "")).lower() != username
        and r.get("name")
    ]
    live_by_lower = {str(r["name"]).lower(): r for r in live_public}

    seen_repos = set()
    merged = []

    for p in configured:
        proj = dict(p)
        repo_name = str(proj.get("repo", "")).strip()
        rlow = repo_name.lower()

        if rlow and rlow in live_by_lower:
            seen_repos.add(rlow)
            merged.append(proj)
            continue

        # Repo in config no longer exists on GitHub -> try to heal to its live replacement
        unmatched = [r for r in live_public if str(r["name"]).lower() not in seen_repos]
        replacement = _find_live_replacement_repo(proj, unmatched)
        if replacement is not None:
            rep_name = replacement["name"]
            proj["repo"] = rep_name
            seen_repos.add(rep_name.lower())
            print(f"[AUTO-HEAL] Rebound '{repo_name}' -> live repo '{rep_name}' (prevents 404 & duplicate card)")
            merged.append(proj)
        elif not live_public:
            merged.append(proj)
        else:
            print(f"[AUTO-PRUNE] Skipping missing/404 configured repo '{repo_name}'")

    candidates = [
        r for r in live_public
        if str(r["name"]).lower() not in seen_repos
    ]

    for idx, r in enumerate(candidates):
        rname = r.get("name", "")
        if not rname:
            continue
        seen_repos.add(rname.lower())
        tag, fx, bg = _infer_tag_and_fx_from_repo(r, len(merged) + idx)
        desc = _clean_repo_desc(r.get("description") or "")
        if not desc:
            lang = r.get("language") or "Custom code"
            desc = f"{lang} repository by @{cfg.get('username')} — active build & live source."
        merged.append(
            {
                "name": _clean_repo_title(rname),
                "repo": rname,
                "tag": tag,
                "bg": bg,
                "fx": fx,
                "desc": clip(desc, 96),
                "_auto_discovered": True,
            }
        )

    return merged


def get_playlist(cfg):
    pl = cfg.get("playlist")
    if isinstance(pl, list) and pl:
        return pl
    music = cfg.get("music", {})
    mp3 = music.get("mp3_file", "theme.mp3")
    url = (music.get("inline_video_url") or "").strip()
    if os.path.isfile(mp3) or url:
        return [
            {
                "id": "track_01",
                "title": music.get("title", "RABBiT ANTHEM — ORIGINAL TRACK"),
                "artist": music.get("artist", cfg.get("brand_name", "RABBiT PRODUCTIONS")),
                "mp3_file": mp3,
                "mp4_file": "assets/profile_track.mp4",
                "visual_style": "reactor_core",
                "visual_seed": 1337,
                "inline_video_url": url,
            }
        ]
    return []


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


def make_terminal_and_control_svg(cfg, live, state, theme, include_control_bar=True):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    user_handle = esc(cfg["username"])
    latest_repo = esc(clip(live["latest_repo"], 26))
    latest_push = esc(live["latest_push"])
    top_langs = esc(clip(live["top_langs"], 28))
    push_line = esc(clip(f"{latest_push} // {top_langs}", 40))
    last_visitor = esc(clip(state.get("last_visitor", user_handle), 18))
    overrides = int(state.get("override_count", 0))
    accent = theme["primary"]

    total_h = 345 if include_control_bar else 250
    control_block = (
        f"""
  <rect x="6" y="254" width="788" height="84" rx="12" fill="#0d0d17" stroke="{accent}" stroke-width="1.8"/>
  <rect x="6" y="254" width="8" height="84" rx="4" fill="{accent}"/>
  <rect x="786" y="254" width="8" height="84" rx="4" fill="{accent}"/>
  <text x="400" y="290" text-anchor="middle" font-family="'Segoe UI', Impact, Arial Black, sans-serif" font-size="23" font-weight="900" letter-spacing="1.2" fill="#ffffff">⚡ LIVE NEON CONTROL — CHANGE MY PROFILE COLORS</text>
  <text x="400" y="318" text-anchor="middle" font-family="'Consolas', monospace" font-size="14" font-weight="bold" fill="{accent}">CLICK ANY MODE BELOW &amp; HIT SUBMIT — MY BOT REPAINTS THIS WHOLE PAGE LIVE</text>"""
        if include_control_bar
        else ""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{total_h}" viewBox="0 0 800 {total_h}">
  <defs>
    <linearGradient id="termBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['secondary']}"/>
      <stop offset="50%" stop-color="{theme['primary']}"/>
      <stop offset="100%" stop-color="{theme['tertiary']}"/>
    </linearGradient>
  </defs>

  <rect width="800" height="{total_h}" fill="{CANVAS_BG}"/>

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

{control_block}
</svg>
"""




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


def _norm_key(name):
    return "".join(ch for ch in os.path.splitext(name.lower())[0] if ch.isalnum())


ASSET_SEARCH_DIRS = (
    "assets/source/cards",
    "assets/source/branding",
    "assets/source/header",
    "assets/source/hud",
    "assets/source/player",
    "assets/source/misc",
    "assets",
    ".",
)


def find_asset_file(filename):
    if not filename:
        return None
    if os.path.isfile(filename):
        return filename
    for folder in ASSET_SEARCH_DIRS:
        direct = os.path.join(folder, os.path.basename(filename)) if folder != "." else os.path.basename(filename)
        if os.path.isfile(direct):
            return direct

    target_low = os.path.basename(filename).lower()
    target_stem = os.path.splitext(target_low)[0]
    target_norm = _norm_key(target_low)

    for folder in ASSET_SEARCH_DIRS:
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


def make_project_card_svg(proj, idx, live, username, theme, cfg):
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


# -----------------------------------------------------------------------------
# 2K MODULAR TOP INTRO BANNER + DOCKED MANIFESTO DOSSIER BAR (v17.5)
# -----------------------------------------------------------------------------
_INTRO_BANNER_CACHE = None

DEFAULT_MANIFESTO_MD = """### How It Started

Rabbit Productions didn't start in a boardroom — it started out of frustration with modern tech.

It began when I was making graphics on a gaming site for just a few gaming points because everyone else was ripping people off. Then my internet started cutting out, and it hit me: after years of paying for media, I didn't actually own a single movie, show, or game. The second a connection dropped or a company changed its terms, it was gone.

So I bought a 10TB hard drive, spent years backing up my media locally (*"carbon-based,"* as I call it), and saw the bigger picture. Between addictive algorithms and cloud services holding hardware hostage, regular people — especially older folks and non-tech users — were getting taken advantage of.

That's when Rabbit Productions became a mission: **return hardware, software, and data power back to the person holding the device.**

---

### The Rules

* **Local-First, Always:** If an app touches the cloud, it's only as a bridge — never a leash. Core features and data stay on your machine so you're not stuck when a server dies or the Wi-Fi drops.
* **No Subscription Traps:** No dark patterns, no bloat, no intrusive ads, and no telemetry spying on you. Pay once — or use it free — and it's yours.
* **Keep Working Gear Alive:** Tools like *Win7 Universal Revival*, *WhatsApp for r3dfox*, *RABBiT TV*, and *Sandor's Mirrorcast* keep hardware you already paid for running instead of turning it into e-waste.
* **Built for Real People:** Software should be a useful tool, not a confusing maze built to drain the wallets of people who didn't grow up coding.

---

### The Goal

Grow Rabbit Productions into a software house that actually stands for something — big enough that when a company gets in the way of people owning their own gear, I can buy it out, strip out the corporate nonsense, and hand it straight back to the people for free.

*One developer. Zero corporate BS. Practical ownership.*"""


def load_manifesto_drawer_body():
    """Reads MANIFESTO.md from repo root (pure stdlib) and trims the top intro already shown above."""
    for candidate in ("MANIFESTO.md", "ABOUT.md"):
        if os.path.isfile(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as mf:
                    raw = mf.read().strip()
                if raw:
                    m = re.search(r"^##\s+How It Started", raw, flags=re.IGNORECASE | re.MULTILINE)
                    if m:
                        body = raw[m.start():].strip()
                    else:
                        body = raw
                    body = re.sub(r"^##\s+", "### ", body, flags=re.MULTILINE)
                    return body
            except OSError:
                pass
    return DEFAULT_MANIFESTO_MD


def _find_intro_chassis_asset():
    """Finds IntroChassis.jpg across organized and legacy asset folders."""
    exts = (".jpg", ".jpeg", ".png", ".webp")
    search_dirs = ("assets/source/hud", "assets/source", "assets", ".")
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            low = fname.lower()
            if not low.endswith(exts):
                continue
            nk = re.sub(r"[^a-z0-9]", "", os.path.splitext(low)[0])
            if nk == "introchassis":
                return os.path.join(d, fname)
    return None


def _build_intro_banner_plates():
    """Prepares 2x Retina IntroChassis base + pixel-extracted breathing neon glow (cached across themes)."""
    global _INTRO_BANNER_CACHE
    if _INTRO_BANNER_CACHE is not None:
        return _INTRO_BANNER_CACHE if _INTRO_BANNER_CACHE else None

    chassis_path = _find_intro_chassis_asset()
    if not chassis_path:
        _INTRO_BANNER_CACHE = False
        return None

    try:
        from PIL import Image, ImageOps, ImageEnhance, ImageFilter
        import numpy as np
    except ImportError:
        _INTRO_BANNER_CACHE = False
        return None

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    try:
        # 2x Retina 1600x400 mapped onto crisp 800x200 SVG viewBox (exact 4:1 ratio)
        tw, th = 1600, 400
        chassis_img = ImageOps.fit(
            Image.open(chassis_path).convert("RGB"),
            (tw, th),
            method=resample,
            centering=(0.5, 0.5),
        )
        chassis_img = ImageEnhance.Contrast(chassis_img).enhance(1.05)

        arr = np.asarray(chassis_img, dtype=np.float32)
        r_ch, g_ch, b_ch = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        sat = np.maximum(np.maximum(r_ch, g_ch), b_ch) - np.minimum(np.minimum(r_ch, g_ch), b_ch)
        val = np.maximum(np.maximum(r_ch, g_ch), b_ch)
        is_cyan = (b_ch > r_ch + 28) & (g_ch > 90) & (sat > 40) & (val > 105)
        is_mag = (r_ch > g_ch + 32) & (b_ch > 80) & (sat > 42) & (val > 105)
        mask = is_cyan | is_mag

        glow_b64 = ""
        if int(mask.sum()) > 100:
            glow_rgba = np.zeros((th, tw, 4), dtype=np.uint8)
            glow_rgba[mask, 0] = np.clip(r_ch[mask] * 1.15, 0, 255).astype(np.uint8)
            glow_rgba[mask, 1] = np.clip(g_ch[mask] * 1.15, 0, 255).astype(np.uint8)
            glow_rgba[mask, 2] = np.clip(b_ch[mask] * 1.15, 0, 255).astype(np.uint8)
            glow_rgba[mask, 3] = np.clip(sat[mask] * 1.30, 0, 230).astype(np.uint8)
            glow_pil = Image.fromarray(glow_rgba, "RGBA").filter(ImageFilter.GaussianBlur(radius=4.5))
            gbuf = io.BytesIO()
            glow_pil.save(gbuf, format="PNG", optimize=True)
            glow_b64 = base64.b64encode(gbuf.getvalue()).decode("ascii")

        bbuf = io.BytesIO()
        chassis_img.save(bbuf, format="JPEG", quality=88, optimize=True)
        base_b64 = base64.b64encode(bbuf.getvalue()).decode("ascii")

        _INTRO_BANNER_CACHE = {
            "base_b64": base_b64,
            "glow_b64": glow_b64,
        }
        print(f"Live Intro Banner: wired IntroChassis -> {chassis_path}")
        return _INTRO_BANNER_CACHE
    except Exception as e:
        print(f"Intro Banner plate error: {e}")
        _INTRO_BANNER_CACHE = False
        return None


def make_intro_banner_svg(cfg, theme):
    """Top-of-page slim 2K intro summary introducing Rabbit Productions right under the header."""
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]

    plates = _build_intro_banner_plates()
    if plates is not None:
        base_b64 = plates["base_b64"]
        glow_b64 = plates["glow_b64"]

        glow_layer = ""
        if glow_b64:
            glow_layer = f"""
  <image href="data:image/png;base64,{glow_b64}" x="0" y="0" width="800" height="200" opacity="0.55">
    <animate attributeName="opacity" values="0.32;0.88;0.42;0.80;0.32" dur="4.0s" repeatCount="indefinite"/>
  </image>"""

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="200" viewBox="0 0 800 200">
  <defs>
    <clipPath id="introOuterClip">
      <rect x="0" y="0" width="800" height="200" rx="10"/>
    </clipPath>
    <clipPath id="introBayClip">
      <rect x="66" y="28" width="680" height="144" rx="6"/>
    </clipPath>
    <linearGradient id="introScanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{c2}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="introRuleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="50%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}" stop-opacity="0.25"/>
    </linearGradient>
    <filter id="introGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect width="800" height="200" fill="{CANVAS_BG}"/>

  <g clip-path="url(#introOuterClip)">
    <image href="data:image/jpeg;base64,{base_b64}" x="0" y="0" width="800" height="200" preserveAspectRatio="none"/>{glow_layer}

    <!-- Subtle OLED Scanner Sweep Across Interior Display -->
    <g clip-path="url(#introBayClip)">
      <rect x="-150" y="28" width="150" height="144" fill="url(#introScanGrad)">
        <animate attributeName="x" values="-150;820" dur="5.8s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Top Row: Operator Tag + Local-First Status Badge -->
    <circle cx="84" cy="54" r="4.0" fill="{c1}" filter="url(#introGlow)">
      <animate attributeName="opacity" values="0.5;1;0.5" dur="2.0s" repeatCount="indefinite"/>
    </circle>
    <text x="97" y="58" font-family="'Consolas', 'Courier New', monospace" font-size="11.5" font-weight="bold" letter-spacing="1.4" fill="{c2}">// WHO IS RABBiT — SOLO DEV &amp; FOUNDER</text>

    <rect x="528" y="42" width="208" height="22" rx="4" fill="#070812" fill-opacity="0.88" stroke="{c2}" stroke-opacity="0.65" stroke-width="1"/>
    <text x="632" y="57" text-anchor="middle" font-family="'Consolas', 'Courier New', monospace" font-size="10.2" font-weight="bold" letter-spacing="0.8" fill="{c3}">LOCAL-FIRST // NO SUBS</text>

    <!-- Main Punchline Manifesto Quote -->
    <text x="78" y="93" font-family="'Segoe UI', 'Arial Black', Arial, sans-serif" font-size="16.4" font-weight="900" letter-spacing="0.4" fill="#ffffff" filter="url(#introGlow)">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY TURNS IT OFF.</text>

    <!-- Glowing Divider Rule + Pulse -->
    <line x1="78" y1="106" x2="736" y2="106" stroke="url(#introRuleGrad)" stroke-width="1.3" opacity="0.82"/>
    <rect x="78" y="104.5" width="46" height="3" rx="1.5" fill="#ffffff" opacity="0.85">
      <animate attributeName="x" values="78;690;78" dur="4.6s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.2;0.9;0.2" dur="4.6s" repeatCount="indefinite"/>
    </rect>

    <!-- Concise 2-Line Intro Summary -->
    <text x="78" y="131" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">I&#39;m Rabbit — one solo dev building local-first apps, Win7 patchers &amp; ad-free tools.</text>
    <text x="78" y="153" font-family="'Segoe UI', Arial, sans-serif" font-size="13.2" font-weight="600" fill="{c3}">Zero corporate BS, zero kill switches — click here or scroll down for the full story.</text>
  </g>
</svg>
"""

    # Clean vector fallback if IntroChassis.jpg has not been uploaded yet
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="170" viewBox="0 0 800 170">
  <rect width="800" height="170" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="158" rx="12" fill="#0d0d17" stroke="{c2}" stroke-width="1.8"/>
  <circle cx="28" cy="36" r="4.2" fill="{c1}"/>
  <text x="40" y="40" font-family="'Consolas', monospace" font-size="12" font-weight="bold" letter-spacing="1.2" fill="{c2}">// WHO IS RABBiT — SOLO DEV &amp; FOUNDER</text>
  <text x="26" y="76" font-family="'Segoe UI', Arial Black, sans-serif" font-size="17" font-weight="900" fill="#ffffff">YOU PAID FOR IT. IT SITS ON YOUR END. NOBODY TURNS IT OFF.</text>
  <line x1="26" y1="90" x2="774" y2="90" stroke="{c1}" stroke-opacity="0.5" stroke-width="1.2"/>
  <text x="26" y="116" font-family="'Segoe UI', Arial, sans-serif" font-size="13.5" fill="#e2e8f0">I&#39;m Rabbit — one solo dev building local-first apps, Win7 patchers &amp; ad-free tools.</text>
  <text x="26" y="140" font-family="'Segoe UI', Arial, sans-serif" font-size="13.2" font-weight="600" fill="{c3}">Zero corporate BS, zero kill switches — click here or scroll down for the full story.</text>
</svg>
"""


def make_dossier_bar_svg(theme):
    """Docked cyber-industrial toggle bar matching the Track Rack socket for the bottom full bio drawer."""
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]
    v_dim = theme["video_dim"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="58" viewBox="0 0 800 58">
  <defs>
    <linearGradient id="dossierScan" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{c1}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{c2}" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="800" height="58" fill="{CANVAS_BG}"/>
  <!-- Recessed Left Docking Socket Aligned With GitHub's Inline Toggle Arrow (y=29) -->
  <polygon points="16,4 786,4 794,12 794,46 786,54 16,54 8,46 8,39 14,35 14,23 8,19 8,12" fill="#0b0c14" stroke="{c1}" stroke-opacity="0.85" stroke-width="1.6"/>
  <!-- Upper & Lower Left Clamp Rails Framing The Docked Arrow -->
  <polygon points="8,12 14,6 14,19 8,19" fill="{c1}"/>
  <polygon points="8,39 14,39 14,52 8,46" fill="{c1}"/>
  <!-- Pulsing Dock Port Contact Bar Facing The Arrow -->
  <rect x="14" y="23" width="3.5" height="12" rx="1" fill="{c3}">
    <animate attributeName="opacity" values="1;0.3;1" dur="1.4s" repeatCount="indefinite"/>
  </rect>
  <line x1="2" y1="29" x2="13" y2="29" stroke="{c1}" stroke-width="1.5" stroke-dasharray="3 2" opacity="0.75"/>

  <rect x="-120" y="5" width="120" height="48" fill="url(#dossierScan)">
    <animate attributeName="x" values="-120;820" dur="4.2s" repeatCount="indefinite"/>
  </rect>

  <!-- BIO Index Badge -->
  <polygon points="26,13 84,13 90,19 90,45 26,45" fill="#05060b" stroke="{c2}" stroke-width="1.3"/>
  <text x="57" y="34" text-anchor="middle" font-family="'Consolas', monospace" font-size="14.5" font-weight="bold" fill="{c2}">BIO</text>

  <!-- Dossier Title + Subtitle -->
  <text x="104" y="28" font-family="'Segoe UI', Arial Black, sans-serif" font-size="15.5" font-weight="900" letter-spacing="0.5" fill="#ffffff">RABBiT PRODUCTIONS — FULL STORY, RULES &amp; MISSION</text>
  <text x="104" y="46" font-family="'Consolas', monospace" font-size="10.8" font-weight="bold" fill="#8b94b4">DOSSIER // <tspan fill="{c2}">HOW IT STARTED</tspan> // <tspan fill="{c3}">PRACTICAL OWNERSHIP</tspan></text>

  <!-- Right Toggle CTA -->
  <polygon points="650,14 776,14 782,20 782,44 644,44 644,20" fill="#06070d" stroke="{v_dim}" stroke-width="1.2"/>
  <text x="713" y="34" text-anchor="middle" font-family="'Consolas', monospace" font-size="11.5" font-weight="bold" fill="{c3}">▼ READ STORY</text>
</svg>
"""


_STACK_ABOUT_CACHE = {}


def _find_stack_about_asset(target_keys):
    """Locate StackAboutChassis.jpg or StackPillPlate.png across source/hud, assets, or root."""
    search_dirs = ("assets/source/hud", "assets/source", "assets", ".")
    valid_exts = (".png", ".jpg", ".jpeg", ".webp")
    for folder in search_dirs:
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            low = fname.lower()
            if not low.endswith(valid_exts):
                continue
            nk = _norm_key(fname)
            if any(k in nk for k in target_keys):
                return os.path.join(folder, fname)
    return None


def _build_stack_about_plates(pill_coords):
    """
    Mounts up to 9 instances of StackPillPlate.png directly onto the 2x Retina (1600x720)
    StackAboutChassis.jpg canvas and extracts pixel-level neon energy via NumPy so all
    outer armor rails and pill bezels breathe organically. Cached across all 4 theme vaults.
    """
    cache_key = tuple(pill_coords)
    if cache_key in _STACK_ABOUT_CACHE:
        return _STACK_ABOUT_CACHE[cache_key]

    chassis_path = _find_stack_about_asset(("stackaboutchassis", "stackchassis", "techstackchassis"))
    if not chassis_path:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    try:
        from PIL import Image, ImageOps, ImageEnhance, ImageFilter
    except ImportError:
        _STACK_ABOUT_CACHE[cache_key] = None
        return None

    try:
        import numpy as np
    except ImportError:
        np = None

    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
    W2, H2 = 1600, 720  # 2x Retina for 800x360 viewBox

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

    glow_b64 = None
    if np is not None:
        try:
            arr = np.array(base_rgb, dtype=np.float32)
            r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            cmax = np.maximum(np.maximum(r, g), b)
            cmin = np.minimum(np.minimum(r, g), b)
            chroma = cmax - cmin
            neon_mask = np.clip((chroma - 42.0) / 85.0, 0.0, 1.0) * np.clip((cmax - 75.0) / 110.0, 0.0, 1.0)
            glow_rgba = np.zeros((H2, W2, 4), dtype=np.uint8)
            glow_rgba[:, :, 0] = np.clip(r * 1.18, 0, 255).astype(np.uint8)
            glow_rgba[:, :, 1] = np.clip(g * 1.18, 0, 255).astype(np.uint8)
            glow_rgba[:, :, 2] = np.clip(b * 1.18, 0, 255).astype(np.uint8)
            glow_rgba[:, :, 3] = np.clip(neon_mask * 235.0, 0, 255).astype(np.uint8)
            glow_img = Image.fromarray(glow_rgba, mode="RGBA").filter(ImageFilter.GaussianBlur(radius=3.2))
            glow_img = glow_img.resize((800, 360), resample=resample)
            buf_glow = io.BytesIO()
            glow_img.save(buf_glow, format="PNG", optimize=True)
            glow_b64 = base64.b64encode(buf_glow.getvalue()).decode("ascii")
        except Exception:
            glow_b64 = None

    result = {
        "base_b64": base_b64,
        "glow_b64": glow_b64,
        "has_pill_plate": has_pill_plate,
        "chassis_path": chassis_path,
        "pill_path": pill_path,
    }
    _STACK_ABOUT_CACHE[cache_key] = result
    print(
        f"Live Stack & About HUD: wired 2K chassis -> {chassis_path}"
        + (f" + 9x {pill_path}" if has_pill_plate else "")
    )
    return result


def make_stack_about_svg(cfg, theme):
    stack = cfg.get("stack", [])[:9]
    c1 = theme["primary"]
    c2 = theme["secondary"]
    c3 = theme["tertiary"]
    colors = [c1, c2, c3]

    # Calibrated 3x3 pill grid inside StackAboutChassis.jpg upper tactical bay (x=46..754, y=38..210)
    pill_coords = []
    for i in range(len(stack)):
        row = i // 3
        col = i % 3
        px = 52 + col * 236
        py = 68 + row * 49
        pill_coords.append((px, py, 224, 41))

    plates = _build_stack_about_plates(pill_coords)
    if plates is not None:
        base_b64 = plates["base_b64"]
        glow_b64 = plates["glow_b64"]
        has_pill_plate = plates["has_pill_plate"]

        glow_layer = ""
        if glow_b64:
            glow_layer = f"""
  <image href="data:image/png;base64,{glow_b64}" x="0" y="0" width="800" height="360" opacity="0.55">
    <animate attributeName="opacity" values="0.32;0.88;0.40;0.78;0.32" dur="4.2s" repeatCount="indefinite"/>
  </image>"""

        pill_overlays = []
        for i, item in enumerate(stack):
            px, py, pw, ph = pill_coords[i]
            col_c = colors[i % 3]
            delay = f"{i * 0.28:.2f}s"
            label = esc(clip(item, 17))
            if has_pill_plate:
                # LED socket dead-center at x = 12.2% of tight StackPillPlate.png (px + 27.3), y = 50% (py + 20.5)
                cx = px + 27.3
                cy = py + 20.5
                pill_overlays.append(
                    f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="7.8" fill="{col_c}" opacity="0.26">'
                    f'<animate attributeName="opacity" values="0.14;0.48;0.14" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.3" fill="{col_c}" filter="url(#saGlow)">'
                    f'<animate attributeName="opacity" values="0.65;1;0.65" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <circle cx="{cx - 1.2:.1f}" cy="{cy - 1.2:.1f}" r="1.4" fill="#ffffff" opacity="0.85"/>\n'
                    f'    <text x="{px + 46}" y="{py + 25.0:.1f}" font-family="\'Consolas\', \'Courier New\', monospace" font-size="13.5" font-weight="bold" fill="#f8fafc">{label}</text>'
                )
            else:
                pill_overlays.append(
                    f'    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="7" fill="#070810" fill-opacity="0.92" stroke="{col_c}" stroke-width="1.4"/>\n'
                    f'    <circle cx="{px + 18}" cy="{py + ph / 2:.1f}" r="4.2" fill="{col_c}" filter="url(#saGlow)">'
                    f'<animate attributeName="opacity" values="0.6;1;0.6" dur="2.6s" begin="{delay}" repeatCount="indefinite"/></circle>\n'
                    f'    <text x="{px + 33}" y="{py + 25.0:.1f}" font-family="\'Consolas\', \'Courier New\', monospace" font-size="13.5" font-weight="bold" fill="#f8fafc">{label}</text>'
                )

        mod_count = len(stack)
        pills_joined = "\n".join(pill_overlays)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="360" viewBox="0 0 800 360">
  <defs>
    <clipPath id="saOuterClip">
      <rect x="0" y="0" width="800" height="360" rx="12"/>
    </clipPath>
    <clipPath id="saUpperClip">
      <rect x="44" y="36" width="712" height="174" rx="6"/>
    </clipPath>
    <linearGradient id="saScanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c2}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{c2}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{c1}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="saTraceGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="50%" stop-color="{c2}"/>
      <stop offset="100%" stop-color="{c3}"/>
    </linearGradient>
    <filter id="saGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect width="800" height="360" fill="{CANVAS_BG}"/>

  <g clip-path="url(#saOuterClip)">
    <image href="data:image/jpeg;base64,{base_b64}" x="0" y="0" width="800" height="360" preserveAspectRatio="none"/>{glow_layer}

    <!-- Sweeping tactical scanner beam inside upper bay -->
    <g clip-path="url(#saUpperClip)">
      <rect x="-180" y="36" width="180" height="174" fill="url(#saScanGrad)">
        <animate attributeName="x" values="-180;820" dur="5.8s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Active-theme high-voltage perimeter trace -->
    <rect x="3" y="3" width="794" height="354" rx="11" fill="none" stroke="url(#saTraceGrad)" stroke-width="1.6" stroke-dasharray="110 2190" stroke-linecap="round" opacity="0.88" filter="url(#saGlow)">
      <animate attributeName="stroke-dashoffset" from="0" to="-2300" dur="6.4s" repeatCount="indefinite"/>
    </rect>

    <!-- Upper Bay Header -->
    <text x="54" y="57" font-family="'Segoe UI', Arial Black, sans-serif" font-size="14.5" font-weight="900" letter-spacing="1.6" fill="{c2}" filter="url(#saGlow)">⚡ CORE TECH STACK &amp; ARSENAL</text>
    <circle cx="628" cy="52" r="3.4" fill="{c1}">
      <animate attributeName="opacity" values="0.35;1;0.35" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="638" y="56" font-family="'Consolas', monospace" font-size="10.5" font-weight="bold" letter-spacing="1" fill="{c3}">{mod_count} MODULES // ARMED</text>

    <!-- 3x3 Live Tech Stack Modules -->
{pills_joined}

    <!-- Center divider laser pulse -->
    <rect x="86" y="222" width="140" height="2" rx="1" fill="{c1}" opacity="0.85" filter="url(#saGlow)">
      <animate attributeName="x" values="86;574;86" dur="4.8s" repeatCount="indefinite"/>
    </rect>

    <!-- Lower Recessed Studio Bio Bay -->
    <text x="56" y="261" font-family="'Segoe UI', Arial Black, sans-serif" font-size="14.5" font-weight="900" letter-spacing="1.4" fill="{c1}" filter="url(#saGlow)">🐇 ABOUT RABBiT PRODUCTIONS — ONE-MAN STUDIO</text>
    <text x="56" y="285" font-family="'Segoe UI', Arial, sans-serif" font-size="13" fill="#e2e8f0">Born from frustration with cloud leashes, subscription traps &amp; working gear turned to e-waste.</text>
    <text x="56" y="306" font-family="'Segoe UI', Arial, sans-serif" font-size="13" font-weight="600" fill="{c3}">Local-first tools, zero ads, zero telemetry — return power to the person holding the device.</text>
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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="325" viewBox="0 0 800 325">
  <rect width="800" height="325" fill="{CANVAS_BG}"/>
  <rect x="6" y="6" width="788" height="313" rx="14" fill="#0d0d17" stroke="{c2}" stroke-width="2"/>

  <text x="28" y="44" font-family="'Segoe UI', Arial Black, sans-serif" font-size="21" font-weight="900" letter-spacing="1" fill="{c2}">⚡ CORE TECH STACK &amp; ARSENAL</text>
  {''.join(pills)}

  <line x1="28" y1="220" x2="772" y2="220" stroke="#222238" stroke-width="1.5"/>

  <text x="28" y="252" font-family="'Segoe UI', Arial Black, sans-serif" font-size="20" font-weight="900" letter-spacing="1" fill="{c1}">🐇 ABOUT RABBiT PRODUCTIONS — ONE-MAN STUDIO</text>
  <text x="28" y="280" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="#d8d8f0">Born from frustration with cloud leashes, subscription traps &amp; working gear turned to e-waste.</text>
  <text x="28" y="302" font-family="'Segoe UI', Arial, sans-serif" font-size="15.5" fill="{c3}">Local-first tools, zero ads, zero telemetry — return power to the person holding the device.</text>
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


def _safe_web_audio_name(idx, mp3_path):
    base = os.path.splitext(os.path.basename(mp3_path))[0].lower()
    slug = re.sub(r"[^a-z0-9]+", "_", base).strip("_") or f"track_{idx + 1:02d}"
    return f"{idx + 1:02d}_{slug}.mp3"


def build_music_player_page(cfg, theme):
    """Builds a full-control underground industrial stereo DJ deck in docs/index.html."""
    username = cfg["username"]
    brand = cfg.get("brand_name", "RABBiT PRODUCTIONS")
    playlist = get_playlist(cfg)

    os.makedirs("docs/music", exist_ok=True)
    web_tracks = []

    for idx, tr in enumerate(playlist):
        mp3_src = tr.get("mp3_file", "")
        if mp3_src and os.path.isfile(mp3_src):
            web_name = _safe_web_audio_name(idx, mp3_src)
            dst_path = os.path.join("docs", "music", web_name)
            shutil.copyfile(mp3_src, dst_path)
            web_tracks.append(
                {
                    "id": tr.get("id", f"track_{idx + 1:02d}"),
                    "num": f"{idx + 1:02d}",
                    "title": str(tr.get("title", f"TRACK {idx + 1:02d}")).upper(),
                    "artist": str(tr.get("artist", brand)).upper(),
                    "style": str(tr.get("visual_style", "reactor_core")).lower(),
                    "src": f"./music/{web_name}",
                }
            )

    # Preserve legacy root copy of theme.mp3 inside docs/ if present
    if os.path.isfile("theme.mp3"):
        shutil.copyfile("theme.mp3", os.path.join("docs", "theme.mp3"))

    tracks_json = json.dumps(web_tracks, ensure_ascii=False).replace("</", "<\\/")
    all_themes_json = json.dumps(THEMES, ensure_ascii=False).replace("</", "<\\/")
    v_main = theme["video_main"]
    v_hot = theme["video_hot"]
    v_sec = theme["secondary"]
    v_tert = theme["tertiary"]
    v_dim = theme["video_dim"]
    bg_a = theme["bg_a"]
    bg_b = theme["bg_b"]
    theme_label = esc(theme["label"])

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(brand)} // INDUSTRIAL STEREO DECK</title>
  <style>
    :root {{
      --main: {v_main};
      --hot: {v_hot};
      --sec: {v_sec};
      --tert: {v_tert};
      --dim: {v_dim};
      --bg-a: {bg_a};
      --bg-b: {bg_b};
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      min-height: 100vh;
      background:
        repeating-linear-gradient(0deg, rgba(0,0,0,0.28) 0px, rgba(0,0,0,0.28) 1px, transparent 1px, transparent 3px),
        radial-gradient(circle at 50% 0%, var(--bg-b), var(--bg-a) 72%);
      color: #eef2ff;
      font-family: 'Segoe UI', Arial, sans-serif;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 18px;
    }}
    .chassis {{
      width: 100%;
      max-width: 960px;
      background: #07080e;
      border: 2px solid #2f3548;
      box-shadow: 0 0 0 1px var(--dim), 0 0 42px rgba(0, 0, 0, 0.85), 0 0 28px {v_main}38;
      position: relative;
      padding: 20px;
    }}
    .hazard-rail {{
      height: 7px;
      background: repeating-linear-gradient(-45deg, var(--dim), var(--dim) 10px, #12141e 10px, #12141e 20px);
      margin-bottom: 14px;
    }}
    .hazard-rail.bottom {{ margin: 14px 0 0 0; }}
    .topbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      border-bottom: 1px solid #1e2334;
      padding-bottom: 12px;
      margin-bottom: 14px;
    }}
    .sys-tag {{
      font-family: Consolas, monospace;
      font-size: 12px;
      font-weight: bold;
      letter-spacing: 1.4px;
      color: var(--sec);
    }}
    .mode-pill {{
      font-family: Consolas, monospace;
      font-size: 11px;
      font-weight: bold;
      padding: 4px 10px;
      border: 1px solid var(--main);
      color: var(--hot);
      background: #0d0914;
    }}
    .now-panel {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 10px;
      margin-bottom: 12px;
    }}
    .track-title {{
      font-size: clamp(20px, 4vw, 30px);
      font-weight: 900;
      letter-spacing: 1px;
      text-shadow: 0 0 16px {v_main}aa;
      line-height: 1.15;
    }}
    .track-meta {{
      font-family: Consolas, monospace;
      font-size: 12px;
      color: #9ba5c4;
      margin-top: 4px;
    }}
    .db-readout {{
      font-family: Consolas, monospace;
      font-size: 16px;
      font-weight: bold;
      color: var(--hot);
      background: #040509;
      border: 1px solid #2b3145;
      padding: 6px 12px;
      min-width: 112px;
      text-align: right;
    }}
    .viz-frame {{
      position: relative;
      background: #030407;
      border: 1.5px solid #2c3348;
      box-shadow: inset 0 0 28px rgba(0, 0, 0, 0.9);
      margin-bottom: 14px;
    }}
    canvas {{
      width: 100%;
      height: 250px;
      display: block;
    }}
    .timeline-row {{
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
      font-family: Consolas, monospace;
      font-size: 12.5px;
      color: var(--hot);
    }}
    .scrub-bar {{
      flex: 1;
      height: 10px;
      background: #121521;
      border: 1px solid #2c3348;
      cursor: pointer;
      position: relative;
    }}
    .scrub-fill {{
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, var(--main), var(--sec));
      box-shadow: 0 0 10px var(--main);
      pointer-events: none;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 16px;
      padding: 12px;
      background: #0b0d16;
      border: 1px solid #23283b;
    }}
    .btn-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .btn {{
      background: #0f111c;
      border: 1.5px solid #353c54;
      color: #eef2ff;
      font-family: Consolas, monospace;
      font-weight: bold;
      font-size: 12.5px;
      padding: 9px 14px;
      cursor: pointer;
      text-decoration: none;
      letter-spacing: 0.6px;
      transition: all 0.14s ease;
    }}
    .btn:hover {{
      border-color: var(--main);
      color: #ffffff;
      box-shadow: 0 0 12px {v_main}66;
    }}
    .btn.primary {{
      border-color: var(--main);
      background: #190a16;
      color: var(--hot);
    }}
    .btn.active {{
      border-color: var(--tert);
      color: var(--tert);
      box-shadow: 0 0 10px {v_tert}55;
    }}
    .right-ctrl {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-family: Consolas, monospace;
      font-size: 12px;
      color: #9ba5c4;
    }}
    input[type="range"] {{
      accent-color: var(--main);
      width: 96px;
      cursor: pointer;
    }}
    select.shader-select {{
      background: #06070d;
      border: 1px solid var(--sec);
      color: var(--sec);
      font-family: Consolas, monospace;
      font-size: 12px;
      font-weight: bold;
      padding: 6px 8px;
      cursor: pointer;
    }}
    .rack-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: Consolas, monospace;
      font-size: 12px;
      font-weight: bold;
      color: var(--sec);
      margin-bottom: 8px;
      letter-spacing: 1px;
    }}
    .queue {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 8px;
      margin-bottom: 14px;
    }}
    .q-item {{
      display: flex;
      align-items: center;
      gap: 10px;
      background: #090b13;
      border: 1px solid #24293d;
      border-left: 4px solid #353c54;
      padding: 10px 12px;
      cursor: pointer;
      text-align: left;
      color: #dce2f8;
      font-family: inherit;
      transition: all 0.14s ease;
    }}
    .q-item:hover {{
      border-color: var(--sec);
      background: #0f1320;
    }}
    .q-item.playing {{
      border-color: var(--main);
      border-left-color: var(--main);
      background: #160b16;
      box-shadow: 0 0 14px {v_main}44;
    }}
    .q-num {{
      font-family: Consolas, monospace;
      font-weight: bold;
      font-size: 15px;
      color: var(--main);
      min-width: 24px;
    }}
    .q-info {{ min-width: 0; flex: 1; }}
    .q-title {{
      font-weight: 800;
      font-size: 13.5px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .q-sub {{
      font-family: Consolas, monospace;
      font-size: 10.5px;
      color: #8892b0;
      margin-top: 2px;
    }}
    .footer-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      border-top: 1px solid #1e2334;
      padding-top: 12px;
    }}
  </style>
</head>
<body>
  <div class="chassis">
    <div class="hazard-rail"></div>
    <div class="topbar">
      <div class="sys-tag">// RABBiT_AUDIO_CORE :: LIVE INDUSTRIAL STEREO DECK</div>
      <div class="mode-pill">THEME: {theme_label} // 6-SHADER ENGINE</div>
    </div>

    <div class="now-panel">
      <div>
        <div class="track-title" id="trackTitle">INITIALIZING DECK...</div>
        <div class="track-meta" id="trackMeta">SLOT 01 // READY</div>
      </div>
      <div class="db-readout" id="dbReadout">-48.0 dB</div>
    </div>

    <div class="viz-frame">
      <canvas id="viz" width="916" height="250"></canvas>
    </div>

    <div class="timeline-row">
      <span id="curTime">00:00</span>
      <div class="scrub-bar" id="scrubBar"><div class="scrub-fill" id="scrubFill"></div></div>
      <span id="durTime">00:00</span>
    </div>

    <div class="controls">
      <div class="btn-group">
        <button class="btn" id="btnPrev" title="Previous Track">&laquo; PREV</button>
        <button class="btn primary" id="btnPlay">&#9654; PLAY</button>
        <button class="btn" id="btnPause">&#10074;&#10074; PAUSE</button>
        <button class="btn" id="btnStop">&#9632; STOP</button>
        <button class="btn" id="btnNext" title="Next Track">NEXT &raquo;</button>
        <button class="btn" id="btnShuffle">SHUFFLE: OFF</button>
      </div>
      <div class="right-ctrl">
        <span>SHADER:</span>
        <select class="shader-select" id="shaderSelect">
          <option value="auto">AUTO (PER TRACK)</option>
          <option value="reactor_core">REACTOR_CORE</option>
          <option value="dual_turbine">DUAL_TURBINE</option>
          <option value="radar_intercept">RADAR_INTERCEPT</option>
          <option value="plasma_grid">PLASMA_GRID</option>
          <option value="seismic_vault">SEISMIC_VAULT</option>
          <option value="monolith_rack">MONOLITH_RACK</option>
        </select>
        <span>VOL</span>
        <input type="range" id="volSlider" min="0" max="1" step="0.02" value="0.9" />
      </div>
    </div>

    <div class="rack-head">
      <span>// INSTANT TRACK RACK QUEUE</span>
      <span id="queueCount">0 TRACKS</span>
    </div>
    <div class="queue" id="queueList"></div>

    <div class="footer-bar">
      <div class="sys-tag" style="color:#7d87a8;">AUTO-MUTES PREVIOUS TRACK // ZERO DELAY SWITCHING</div>
      <a class="btn" href="https://github.com/{esc(username)}">&larr; RETURN TO GITHUB PROFILE</a>
    </div>
    <div class="hazard-rail bottom"></div>
  </div>

  <audio id="player" preload="metadata" crossorigin="anonymous"></audio>

  <script>
    const PLAYLIST = {tracks_json};
    const ALL_THEMES = {all_themes_json};
    const urlThemeKey = new URLSearchParams(window.location.search).get('theme');
    const activeThemeData = (urlThemeKey && ALL_THEMES[urlThemeKey]) ? ALL_THEMES[urlThemeKey] : null;
    const THEME = activeThemeData ? {{
      main: activeThemeData.video_main,
      hot: activeThemeData.video_hot,
      sec: activeThemeData.secondary,
      tert: activeThemeData.tertiary,
      dim: activeThemeData.video_dim
    }} : {{
      main: "{v_main}",
      hot: "{v_hot}",
      sec: "{v_sec}",
      tert: "{v_tert}",
      dim: "{v_dim}"
    }};
    if (activeThemeData) {{
      const rs = document.documentElement.style;
      rs.setProperty('--main', activeThemeData.video_main);
      rs.setProperty('--hot', activeThemeData.video_hot);
      rs.setProperty('--sec', activeThemeData.secondary);
      rs.setProperty('--tert', activeThemeData.tertiary);
      rs.setProperty('--dim', activeThemeData.video_dim);
      rs.setProperty('--bg-a', activeThemeData.bg_a);
      rs.setProperty('--bg-b', activeThemeData.bg_b);
      const pill = document.querySelector('.mode-pill');
      if (pill) pill.textContent = 'THEME: ' + activeThemeData.label + ' // 6-SHADER ENGINE';
    }}

    const audio = document.getElementById('player');
    const canvas = document.getElementById('viz');
    const ctx = canvas.getContext('2d');
    const titleEl = document.getElementById('trackTitle');
    const metaEl = document.getElementById('trackMeta');
    const dbEl = document.getElementById('dbReadout');
    const curTimeEl = document.getElementById('curTime');
    const durTimeEl = document.getElementById('durTime');
    const scrubBar = document.getElementById('scrubBar');
    const scrubFill = document.getElementById('scrubFill');
    const queueList = document.getElementById('queueList');
    const queueCount = document.getElementById('queueCount');
    const shaderSelect = document.getElementById('shaderSelect');
    const btnShuffle = document.getElementById('btnShuffle');

    let currentIndex = 0;
    let shuffleMode = false;
    let audioCtx = null;
    let analyser = null;
    let freqData = null;
    let timeData = null;
    let peaks = new Float32Array(48);
    let frameTick = 0;

    function fmtTime(sec) {{
      if (!isFinite(sec) || sec < 0) return '00:00';
      const m = Math.floor(sec / 60);
      const s = Math.floor(sec % 60);
      return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    }}

    function initAudioGraph() {{
      if (!audioCtx) {{
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        audioCtx = new AC();
        const src = audioCtx.createMediaElementSource(audio);
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.78;
        src.connect(analyser);
        analyser.connect(audioCtx.destination);
        freqData = new Uint8Array(analyser.frequencyBinCount);
        timeData = new Uint8Array(analyser.fftSize);
      }}
      if (audioCtx && audioCtx.state === 'suspended') {{
        audioCtx.resume();
      }}
    }}

    function renderQueue() {{
      queueList.innerHTML = '';
      queueCount.textContent = PLAYLIST.length + (PLAYLIST.length === 1 ? ' TRACK LOADED' : ' TRACKS LOADED');
      if (!PLAYLIST.length) {{
        titleEl.textContent = 'NO TRACKS UPLOADED YET';
        metaEl.textContent = 'UPLOAD MP3 FILES TO assets/music/';
        return;
      }}
      PLAYLIST.forEach((tr, idx) => {{
        const btn = document.createElement('button');
        btn.className = 'q-item' + (idx === currentIndex ? ' playing' : '');
        btn.innerHTML =
          '<div class="q-num">' + tr.num + '</div>' +
          '<div class="q-info">' +
            '<div class="q-title">' + tr.title + '</div>' +
            '<div class="q-sub">' + tr.artist + ' // ' + tr.style.toUpperCase() + '</div>' +
          '</div>';
        btn.addEventListener('click', () => loadTrack(idx, true));
        queueList.appendChild(btn);
      }});
    }}

    function loadTrack(idx, autoPlay) {{
      if (!PLAYLIST.length) return;
      currentIndex = ((idx % PLAYLIST.length) + PLAYLIST.length) % PLAYLIST.length;
      const tr = PLAYLIST[currentIndex];
      audio.pause();
      audio.currentTime = 0;
      audio.src = tr.src;
      audio.load();
      titleEl.textContent = tr.title;
      metaEl.textContent = 'SLOT ' + tr.num + ' / ' + String(PLAYLIST.length).padStart(2, '0') + ' // ' + tr.artist + ' // SHADER: ' + tr.style.toUpperCase();
      scrubFill.style.width = '0%';
      curTimeEl.textContent = '00:00';
      durTimeEl.textContent = '00:00';
      peaks.fill(0);
      renderQueue();
      if (autoPlay) {{
        initAudioGraph();
        audio.play().catch(() => {{}});
      }}
    }}

    function nextTrack() {{
      if (PLAYLIST.length <= 1) {{
        loadTrack(0, true);
        return;
      }}
      if (shuffleMode) {{
        let pick = currentIndex;
        while (pick === currentIndex) pick = Math.floor(Math.random() * PLAYLIST.length);
        loadTrack(pick, true);
      }} else {{
        loadTrack(currentIndex + 1, true);
      }}
    }}

    function prevTrack() {{
      if (audio.currentTime > 3) {{
        audio.currentTime = 0;
        return;
      }}
      loadTrack(currentIndex - 1, true);
    }}

    document.getElementById('btnPlay').addEventListener('click', () => {{
      if (!PLAYLIST.length) return;
      initAudioGraph();
      audio.play().catch(() => {{}});
    }});
    document.getElementById('btnPause').addEventListener('click', () => audio.pause());
    document.getElementById('btnStop').addEventListener('click', () => {{
      audio.pause();
      audio.currentTime = 0;
      scrubFill.style.width = '0%';
      curTimeEl.textContent = '00:00';
    }});
    document.getElementById('btnNext').addEventListener('click', nextTrack);
    document.getElementById('btnPrev').addEventListener('click', prevTrack);
    btnShuffle.addEventListener('click', () => {{
      shuffleMode = !shuffleMode;
      btnShuffle.textContent = shuffleMode ? 'SHUFFLE: ON' : 'SHUFFLE: OFF';
      btnShuffle.classList.toggle('active', shuffleMode);
    }});
    document.getElementById('volSlider').addEventListener('input', (e) => {{
      audio.volume = parseFloat(e.target.value);
    }});
    scrubBar.addEventListener('click', (e) => {{
      if (!isFinite(audio.duration) || audio.duration <= 0) return;
      const rect = scrubBar.getBoundingClientRect();
      const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      audio.currentTime = ratio * audio.duration;
    }});
    audio.addEventListener('timeupdate', () => {{
      curTimeEl.textContent = fmtTime(audio.currentTime);
      durTimeEl.textContent = fmtTime(audio.duration);
      if (isFinite(audio.duration) && audio.duration > 0) {{
        scrubFill.style.width = ((audio.currentTime / audio.duration) * 100).toFixed(2) + '%';
      }}
    }});
    audio.addEventListener('ended', nextTrack);

    function activeShader() {{
      if (shaderSelect.value !== 'auto') return shaderSelect.value;
      return PLAYLIST[currentIndex] ? PLAYLIST[currentIndex].style : 'reactor_core';
    }}

    function drawLoop() {{
      requestAnimationFrame(drawLoop);
      frameTick++;
      const W = canvas.width;
      const H = canvas.height;

      ctx.fillStyle = '#030407';
      ctx.fillRect(0, 0, W, H);

      // Subtle tactical grid
      ctx.strokeStyle = 'rgba(32, 38, 56, 0.45)';
      ctx.lineWidth = 1;
      for (let gx = 28; gx < W; gx += 36) {{
        ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, H); ctx.stroke();
      }}
      for (let gy = 25; gy < H; gy += 36) {{
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W, gy); ctx.stroke();
      }}

      let bass = 0.08;
      let rms = 0.002;
      const bars = 44;
      const levels = new Float32Array(bars);

      if (analyser && !audio.paused) {{
        analyser.getByteFrequencyData(freqData);
        analyser.getByteTimeDomainData(timeData);
        let sumSq = 0;
        for (let t = 0; t < timeData.length; t++) {{
          const v = (timeData[t] - 128) / 128;
          sumSq += v * v;
        }}
        rms = Math.sqrt(sumSq / timeData.length);
        for (let b = 0; b < bars; b++) {{
          const idx = Math.min(freqData.length - 1, Math.floor((b / bars) * (freqData.length * 0.78)));
          levels[b] = freqData[idx] / 255;
        }}
        bass = (levels[0] + levels[1] + levels[2] + levels[3]) / 4;
      }} else {{
        // Idle standby pulse so the deck looks alive before play
        for (let b = 0; b < bars; b++) {{
          levels[b] = 0.06 + 0.04 * Math.sin(frameTick * 0.05 + b * 0.35);
        }}
      }}

      for (let b = 0; b < bars; b++) {{
        peaks[b] = levels[b] >= peaks[b] ? levels[b] : Math.max(levels[b], peaks[b] - 0.015);
      }}

      const db = Math.max(-48, Math.min(0, 20 * Math.log10(rms + 1e-6) + 6));
      dbEl.textContent = (db >= 0 ? '+' : '') + db.toFixed(1) + ' dB';

      const style = activeShader();
      ctx.save();
      ctx.shadowBlur = 12;

      if (style === 'dual_turbine') {{
        const cy = H / 2;
        [108, W - 108].forEach((cx, side) => {{
          const col = side === 0 ? THEME.main : THEME.sec;
          const dir = side === 0 ? 1 : -1;
          const rot = frameTick * 0.04 * dir;
          ctx.strokeStyle = col;
          ctx.shadowColor = col;
          ctx.lineWidth = bass > 0.55 ? 4 : 2;
          ctx.beginPath();
          ctx.arc(cx, cy, 74, rot, rot + 1.4);
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(cx, cy, 74, rot + Math.PI, rot + Math.PI + 1.4);
          ctx.stroke();
          ctx.beginPath();
          ctx.arc(cx, cy, 24 + bass * 38, 0, Math.PI * 2);
          ctx.stroke();
        }});
        const bw = (W - 440) / bars;
        for (let b = 0; b < bars; b++) {{
          const bx = 220 + b * bw;
          const bh = Math.max(4, levels[b] * 92);
          ctx.fillStyle = b < bars / 2 ? THEME.main : THEME.sec;
          ctx.shadowColor = ctx.fillStyle;
          ctx.fillRect(bx, cy - bh, bw - 3, bh);
          ctx.fillStyle = THEME.dim;
          ctx.fillRect(bx, cy + 2, bw - 3, bh * 0.72);
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(bx, cy - peaks[b] * 92 - 2, bw - 3, 2);
        }}
      }} else if (style === 'radar_intercept') {{
        const cx = 124, cy = H / 2, r = 92;
        ctx.strokeStyle = THEME.sec;
        ctx.shadowColor = THEME.sec;
        ctx.lineWidth = 1.5;
        [30, 60, r].forEach((rr) => {{
          ctx.beginPath(); ctx.arc(cx, cy, rr, 0, Math.PI * 2); ctx.stroke();
        }});
        const ang = (frameTick * 0.055) % (Math.PI * 2);
        ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(ang) * r, cy + Math.sin(ang) * r); ctx.stroke();
        for (let b = 0; b < bars; b += 3) {{
          if (levels[b] > 0.25) {{
            const a = (b * 0.5 + frameTick * 0.01);
            const d = 18 + levels[b] * 70;
            ctx.fillStyle = levels[b] > 0.65 ? '#ffffff' : THEME.main;
            ctx.fillRect(cx + Math.cos(a) * d - 2, cy + Math.sin(a) * d - 2, 5, 5);
          }}
        }}
        const bw = (W - 280) / bars;
        for (let b = 0; b < bars; b++) {{
          const bx = 256 + b * bw;
          const bh = Math.max(4, levels[b] * 170);
          ctx.fillStyle = b % 4 === 0 ? THEME.sec : THEME.main;
          ctx.shadowColor = ctx.fillStyle;
          ctx.fillRect(bx, H - 22 - bh, bw - 3, bh);
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(bx, H - 22 - peaks[b] * 170 - 2, bw - 3, 2);
        }}
      }} else if (style === 'plasma_grid') {{
        const hy = H * 0.56;
        ctx.strokeStyle = THEME.dim;
        ctx.lineWidth = 1.2;
        for (let k = -8; k <= 8; k++) {{
          ctx.beginPath(); ctx.moveTo(W / 2 + k * 34, hy); ctx.lineTo(W / 2 + k * 105, H); ctx.stroke();
        }}
        const sc = (frameTick * 0.03) % 1;
        for (let r = 0; r < 5; r++) {{
          const ry = hy + Math.pow((r + sc) / 5, 1.6) * (H - hy);
          ctx.strokeStyle = r >= 3 ? THEME.main : THEME.dim;
          ctx.beginPath(); ctx.moveTo(0, ry); ctx.lineTo(W, ry); ctx.stroke();
        }}
        const bw = (W - 40) / bars;
        for (let b = 0; b < bars; b++) {{
          const bx = 20 + b * bw;
          const bh = Math.max(4, levels[b] * 112);
          ctx.fillStyle = THEME.main;
          ctx.shadowColor = THEME.main;
          ctx.fillRect(bx, hy - bh, bw - 4, bh);
          ctx.fillStyle = THEME.sec;
          ctx.fillRect(bx, 12, bw - 4, bh * 0.55);
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(bx, hy - peaks[b] * 112 - 2, bw - 4, 2);
        }}
      }} else if (style === 'seismic_vault') {{
        const cx = W - 126, cy = H / 2;
        for (let b = 0; b < bars; b++) {{
          const a = (b / bars) * Math.PI * 2 + frameTick * 0.015;
          const r0 = 36, r1 = 40 + levels[b] * 62;
          ctx.strokeStyle = levels[b] > 0.65 ? THEME.hot : THEME.main;
          ctx.shadowColor = THEME.main;
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
          ctx.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
          ctx.stroke();
        }}
        const bands = [
          {{ y: 54, col: THEME.main, lvl: bass, mult: 1.0 }},
          {{ y: 126, col: THEME.sec, lvl: levels[16], mult: 2.0 }},
          {{ y: 198, col: THEME.tert, lvl: levels[32], mult: 3.4 }}
        ];
        bands.forEach((bd) => {{
          ctx.strokeStyle = bd.col;
          ctx.shadowColor = bd.col;
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          for (let px = 18; px < W - 266; px += 6) {{
            const wave = Math.sin(px * 0.04 * bd.mult + frameTick * 0.16) * (6 + bd.lvl * 26);
            if (px === 18) ctx.moveTo(px, bd.y - wave);
            else ctx.lineTo(px, bd.y - wave);
          }}
          ctx.stroke();
        }});
      }} else if (style === 'monolith_rack') {{
        const cols = 32;
        const colW = (W - 44) / cols;
        for (let c = 0; c < cols; c++) {{
          const lvl = levels[Math.min(bars - 1, Math.floor((c / cols) * bars))];
          const pk = peaks[Math.min(bars - 1, Math.floor((c / cols) * bars))];
          const bx = 22 + c * colW;
          const segs = 18;
          const lit = Math.max(1, Math.round(lvl * segs));
          for (let s = 0; s < lit; s++) {{
            const sy = H - 22 - s * 11;
            ctx.fillStyle = s >= 14 ? THEME.hot : (s >= 10 ? THEME.sec : THEME.main);
            ctx.shadowColor = ctx.fillStyle;
            ctx.fillRect(bx, sy, colW - 5, 7);
          }}
          const py = H - 22 - Math.round(pk * segs) * 11;
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(bx, py, colW - 5, 3);
        }}
      }} else {{
        // reactor_core default: rotating left core + live oscilloscope + segmented bars
        const cx = 114, cy = H / 2;
        const rot = frameTick * 0.032;
        ctx.strokeStyle = THEME.main;
        ctx.shadowColor = THEME.main;
        ctx.lineWidth = bass > 0.55 ? 4 : 2.5;
        ctx.beginPath(); ctx.arc(cx, cy, 80, rot, rot + 1.5); ctx.stroke();
        ctx.beginPath(); ctx.arc(cx, cy, 80, rot + Math.PI, rot + Math.PI + 1.5); ctx.stroke();
        ctx.strokeStyle = THEME.sec;
        ctx.shadowColor = THEME.sec;
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(cx, cy, 62, -rot * 1.3, -rot * 1.3 + 1.2); ctx.stroke();
        ctx.beginPath(); ctx.arc(cx, cy, 22 + bass * 34, 0, Math.PI * 2); ctx.stroke();

        // Upper oscilloscope
        ctx.strokeStyle = THEME.sec;
        ctx.shadowColor = THEME.sec;
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        for (let px = 228; px < W - 18; px += 5) {{
          const tIdx = timeData ? Math.floor(((px - 228) / (W - 246)) * timeData.length) : 0;
          const sampleV = timeData && !audio.paused ? (timeData[tIdx] - 128) / 128 : Math.sin(px * 0.04 + frameTick * 0.1) * 0.14;
          const py = 54 - sampleV * 36;
          if (px === 228) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }}
        ctx.stroke();

        // Lower spectrum bars
        const bw = (W - 246) / bars;
        for (let b = 0; b < bars; b++) {{
          const bx = 228 + b * bw;
          const bh = Math.max(4, levels[b] * 126);
          ctx.fillStyle = THEME.main;
          ctx.shadowColor = THEME.main;
          ctx.fillRect(bx, H - 22 - bh, bw - 3, bh);
          if (levels[b] > 0.55) {{
            ctx.fillStyle = THEME.hot;
            ctx.fillRect(bx + 1, H - 22 - bh, bw - 5, Math.min(bh, 18));
          }}
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(bx, H - 22 - peaks[b] * 126 - 2, bw - 3, 2);
        }}
      }}
      ctx.restore();
    }}

    if (PLAYLIST.length) {{
      loadTrack(0, false);
    }} else {{
      renderQueue();
    }}
    drawLoop();
  </script>
</body>
</html>
"""
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(page_html)
    return len(web_tracks)


def build_readme(
    cfg,
    card_urls,
    has_showcase,
    hosted_tracks,
    has_live_neon_control=False,
    active_key="grunge-pink",
):
    username = cfg["username"]
    profile_url = f"https://github.com/{username}"
    repos_url = f"https://github.com/{username}?tab=repositories"
    stars_url = f"https://github.com/{username}?tab=stars"
    repo_url = f"https://github.com/{username}/{username}"
    pages_url = f"https://{username}.github.io/{username}/?theme={urllib.parse.quote(active_key)}"
    tdir = f"./assets/themes/{active_key}"

    btn_links = {}
    for key, tdata in THEMES.items():
        title = urllib.parse.quote(f"[THEME] {key}")
        body = urllib.parse.quote(
            f"Just click the green 'Submit new issue' button below!\n\n"
            f"My GitHub bot will repaint my entire profile to {tdata['label']}, "
            f"log your username on my live HUD, and auto-close this ticket in ~30 seconds."
        )
        btn_links[key] = f"{repo_url}/issues/new?title={title}&body={body}"

    if hosted_tracks:
        rack_drawers = [
            '<div align="center">\n'
            f'<a href="{pages_url}"><img src="{tdir}/track_rack_header.svg" width="100%" alt="Instant Track Rack" /></a>\n'
            "</div>\n"
        ]
        for idx, tr in enumerate(hosted_tracks, start=1):
            slot_svg = f"{tdir}/track_slot_{idx:02d}.svg"
            tr_title = esc(clip(tr.get("title", f"Track {idx:02d}"), 36).upper())
            tr_url = tr["inline_video_url"].strip()
            open_attr = ""
            rack_drawers.append(
                f'<details{open_attr}>\n'
                f'<summary><picture>'
                f'<source media="(prefers-color-scheme: dark)" srcset="{slot_svg}" />'
                f'<source media="(prefers-color-scheme: light)" srcset="{slot_svg}" />'
                f'<img src="{slot_svg}" width="93%" align="middle" alt="Track {idx:02d} — {tr_title}" />'
                f'</picture></summary>\n\n'
                f'{tr_url}\n\n'
                f'</details>\n'
            )
        rack_block = "\n".join(rack_drawers)
        sound_section = (
            f"</div>\n\n"
            f"{rack_block}"
            f'<div align="center">\n'
            f'<a href="{pages_url}"><img src="{tdir}/music_deck.svg" width="100%" alt="Launch Full Stereo DJ Deck" /></a>\n'
        )
    else:
        sound_section = (
            f'<a href="{pages_url}"><img src="{tdir}/music_deck.svg" width="100%" alt="RABBiT Sound System" /></a>\n'
        )

    card_rows = []
    for i in range(0, len(card_urls), 2):
        if i + 1 < len(card_urls):
            card_rows.append(
                f'<a href="{card_urls[i]}"><img src="{tdir}/card_{i}.svg" width="50%" alt="Project {i + 1}" /></a>'
                f'<a href="{card_urls[i + 1]}"><img src="{tdir}/card_{i + 1}.svg" width="50%" alt="Project {i + 2}" /></a>'
            )
        else:
            card_rows.append(
                f'<a href="{card_urls[i]}"><img src="{tdir}/card_{i}.svg" width="50%" alt="Project {i + 1}" /></a>'
            )
    cards_block = "\n".join(card_rows) + ("\n" if card_rows else "")

    hud_tiles_row = (
        f'<a href="{profile_url}"><img src="./assets/live/hud_terminal.svg" width="63%" alt="Live Command HUD" /></a>'
        f'<a href="{repos_url}"><img src="./assets/live/hud_repos.svg" width="18%" alt="Public Repositories" /></a>'
        f'<a href="{stars_url}"><img src="./assets/live/hud_stars.svg" width="18%" alt="GitHub Stars" /></a>'
    )
    hud_block = (
        f'{hud_tiles_row}\n'
        f'<a href="{profile_url}"><img src="{tdir}/neon_control.svg" width="100%" alt="Live Neon Control" /></a>'
        if has_live_neon_control
        else hud_tiles_row
    )

    showcase_line = (
        f'<a href="{profile_url}"><img src="{tdir}/operator_showcase.svg" width="100%" alt="Roger Rabbit // Core Developer" /></a>\n'
        if has_showcase
        else ""
    )

    manifesto_url = f"{repo_url}/blob/main/MANIFESTO.md"
    dossier_body = load_manifesto_drawer_body()
    dossier_svg = f"{tdir}/dossier_bar.svg"

    return f"""<div align="center">
<a href="{profile_url}"><img src="{tdir}/banner.svg" width="100%" alt="RABBiT PRODUCTIONS" /></a>
<a href="{manifesto_url}"><img src="{tdir}/intro_banner.svg" width="100%" alt="About Rabbit Productions — Intro" /></a>
{hud_block}
<a href="{btn_links['grunge-pink']}"><img src="{tdir}/btn_grunge-pink.svg" width="50%" alt="Grunge Pink" /></a><a href="{btn_links['cyber-cyan']}"><img src="{tdir}/btn_cyber-cyan.svg" width="50%" alt="Cyber Cyan" /></a>
<a href="{btn_links['toxic-green']}"><img src="{tdir}/btn_toxic-green.svg" width="50%" alt="Toxic Green" /></a><a href="{btn_links['overdrive-red']}"><img src="{tdir}/btn_overdrive-red.svg" width="50%" alt="Overdrive Red" /></a>
{sound_section}<a href="{repos_url}"><img src="{tdir}/projects_header.svg" width="100%" alt="Flagship Builds" /></a>
{cards_block}{showcase_line}<a href="{manifesto_url}"><img src="{tdir}/stack_about.svg" width="100%" alt="Core Tech Stack & Studio Bio" /></a>
</div>

<details>
<summary><picture><source media="(prefers-color-scheme: dark)" srcset="{dossier_svg}" /><source media="(prefers-color-scheme: light)" srcset="{dossier_svg}" /><img src="{dossier_svg}" width="93%" align="middle" alt="Rabbit Productions — Full Story, Rules & Mission" /></picture></summary>

{dossier_body}

</details>

<div align="center">
<a href="{repo_url}/issues/new?title=%5BHELLO%5D+Project+Inquiry&body=Tell+me+what+you+want+to+build!"><img src="{tdir}/footer.svg" width="100%" alt="Send Rabbit a Message" /></a>
</div>
"""



# =============================================================================
# REPO AUTO-ORGANIZER, 4-THEME VAULT BUILDER & EXPRESS SWITCH LANE (v17)
# =============================================================================

HEADER_ASSET_KEYS = {
    "headerchassis",
    "logohalomask",
    "rabbitlogo",
    "headertitle",
    "statusbarplate",
    "modebadgeplate",
    "energyrailplate",
    "eqbayplate",
}

HUD_ASSET_KEYS = {
    "neoncontrolbanner",
    "grungepink",
    "cybercyan",
    "toxicgreen",
    "overdrivered",
    "djdeckbanner",
    "flagshipbanner",
    "commandhudterminal",
    "commandhudrepos",
    "commandhudstars",
    "stackaboutchassis",
    "stackpillplate",
    "introchassis",
}

PLAYER_ASSET_KEYS = {
    "rabbitplayer",
    "playerdeck",
    "musicplayer",
    "audiodeck",
}

BRANDING_ASSET_KEYS = {
    "rabbit",
    "rabbitmessage",
    "rabbitbordermaskoverlay",
    "7685",
}

ENGINE_MODULE_FILES = (
    "header_banner_engine.py",
    "hud_fx_engine.py",
    "music_engine.py",
)


def _classify_source_image(filename, card_norms):
    nk = _norm_key(filename)
    low = filename.lower()
    if nk in HEADER_ASSET_KEYS:
        return "assets/source/header"
    if nk in HUD_ASSET_KEYS:
        return "assets/source/hud"
    if nk in PLAYER_ASSET_KEYS or ("rabbit" in nk and "player" in nk):
        return "assets/source/player"
    if nk in card_norms or any(
        k in nk
        for k in (
            "rabbittv",
            "win7",
            "whatsapp",
            "redfox",
            "miracast",
            "mirrorcast",
            "gamingcard",
            "employmentcard",
            "jbcareer",
            "computercard",
            "tvcard",
            "generic",
        )
    ):
        return "assets/source/cards"
    if nk in BRANDING_ASSET_KEYS or any(
        k in low for k in ("mask", "border", "overlay", "message", "footer", "contact", "bunker")
    ):
        return "assets/source/branding"
    return "assets/source/misc"


def _patch_engine_search_paths(engine_path):
    """Updates asset search folder tuples inside moved engines cleanly & idempotently."""
    if not os.path.isfile(engine_path):
        return False
    with open(engine_path, "r", encoding="utf-8") as f:
        txt = f.read()

    orig = txt
    fname = os.path.basename(engine_path)

    if fname == "hud_fx_engine.py":
        new_dirs = '("assets/source/hud", "assets/source/header", "assets/source/branding", "assets/source/cards", "assets/source/player", "assets", ".")'
        txt = txt.replace('for folder in ("assets", "."):', f"for folder in {new_dirs}:")
    elif fname == "header_banner_engine.py":
        new_dirs = '("assets/source/header", "assets/source/hud", "assets/source/branding", "assets/source/cards", "assets/source/player", "assets", ".")'
        txt = txt.replace('for folder in ("assets", "."):', f"for folder in {new_dirs}:")
    elif fname == "music_engine.py":
        new_dirs = '("assets/source/player", "assets/source/branding", "assets", ".")'
        txt = txt.replace('for base_dir in ("assets", "."):', f"for base_dir in {new_dirs}:")
        txt = txt.replace('for folder in ("assets", "."):', f"for folder in {new_dirs}:")

    if txt != orig:
        with open(engine_path, "w", encoding="utf-8") as f:
            f.write(txt)
        print(f"[ORGANIZER] Updated asset search paths inside {engine_path}")
        return True
    return False


def organize_repo_structure(cfg_path="profile_config.json"):
    """
    Keeps the repository clean and professional automatically:
      1. Moves engine modules into engines/ (with engines/__init__.py) and updates their search paths.
      2. Sorts all raw source images from assets/ into categorized assets/source/{header,hud,cards,branding,player,misc}/ folders.
      3. Leaves assets/music/, assets/music_videos/, assets/profile_track.mp4, and hashes intact so zero videos re-render.
    """
    global music_engine, hud_fx_engine, header_banner_engine

    moved_count = 0

    # 1. Organize Python engines into engines/
    os.makedirs("engines", exist_ok=True)
    init_py = os.path.join("engines", "__init__.py")
    if not os.path.isfile(init_py):
        with open(init_py, "w", encoding="utf-8") as f:
            f.write('"""RABBiT PRODUCTIONS — Modular Profile Rendering Engines."""\n')

    for mod_file in ENGINE_MODULE_FILES:
        dst = os.path.join("engines", mod_file)
        if os.path.isfile(mod_file):
            if os.path.isfile(dst):
                # Root copy is newly uploaded — replace engines/ copy cleanly
                os.replace(mod_file, dst)
            else:
                shutil.move(mod_file, dst)
            moved_count += 1
            print(f"[ORGANIZER] Moved {mod_file} -> {dst}")
        if os.path.isfile(dst):
            _patch_engine_search_paths(dst)

    # Ensure engines/ is first on sys.path and reload any newly organized modules
    engines_abs = os.path.abspath("engines")
    if engines_abs not in sys.path:
        sys.path.insert(0, engines_abs)

    import importlib

    for mod_name in ("music_engine", "hud_fx_engine", "header_banner_engine"):
        try:
            if mod_name in sys.modules:
                mod_obj = importlib.reload(sys.modules[mod_name])
            else:
                mod_obj = importlib.import_module(mod_name)
            globals()[mod_name] = mod_obj
        except ImportError:
            pass

    # 2. Collect card background names from profile_config.json for accurate classification
    card_norms = set()
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for proj in cfg.get("featured_projects", []):
                bg = (proj.get("bg") or "").strip()
                if bg:
                    card_norms.add(_norm_key(bg))
            pool = cfg.get("background_pool", {})
            for val in pool.values():
                if isinstance(val, str):
                    card_norms.add(_norm_key(val))
                elif isinstance(val, list):
                    for item in val:
                        card_norms.add(_norm_key(item))
        except Exception:
            pass

    # 3. Sort loose image files sitting directly inside assets/ into assets/source/<category>/
    valid_img_exts = (".jpg", ".jpeg", ".png", ".webp")
    if os.path.isdir("assets"):
        for fname in sorted(os.listdir("assets")):
            src_path = os.path.join("assets", fname)
            if not os.path.isfile(src_path):
                continue
            ext = os.path.splitext(fname.lower())[1]
            if ext not in valid_img_exts:
                continue
            target_dir = _classify_source_image(fname, card_norms)
            os.makedirs(target_dir, exist_ok=True)
            dst_path = os.path.join(target_dir, fname)
            if os.path.abspath(src_path) != os.path.abspath(dst_path):
                if os.path.isfile(dst_path):
                    os.replace(src_path, dst_path)
                else:
                    shutil.move(src_path, dst_path)
                moved_count += 1
                print(f"[ORGANIZER] Sorted {src_path} -> {dst_path}")

    print(f"[ORGANIZER] Repo structure check complete ({moved_count} files organized).")
    return moved_count


def cleanup_legacy_root_svgs():
    """Removes old pre-vault loose SVGs from assets/ once assets/themes/ & assets/live/ are built."""
    if not os.path.isdir("assets"):
        return
    removed = 0
    for fname in sorted(os.listdir("assets")):
        if fname.endswith(".svg"):
            full = os.path.join("assets", fname)
            if os.path.isfile(full):
                os.remove(full)
                removed += 1
    if removed:
        print(f"[CLEANUP] Removed {removed} legacy root SVGs from assets/ (now inside assets/themes/ & assets/live/).")


def vault_is_complete(theme_keys=None):
    keys = theme_keys or list(THEMES.keys())
    for k in keys:
        tdir = os.path.join("assets", "themes", k)
        for req in ("banner.svg", "intro_banner.svg", "music_deck.svg", "projects_header.svg", "footer.svg", "stack_about.svg", "dossier_bar.svg"):
            if not os.path.isfile(os.path.join(tdir, req)):
                return False
    return True


def compute_live_stats_snapshot(cfg, live):
    """Computes a stable hash of live GitHub stats & project release versions for smart 6h checks."""
    username = cfg["username"]
    proj_meta = []
    for proj in resolve_featured_projects(cfg, live):
        rname = (proj.get("repo") or "").lower()
        rinfo = live["repo_map"].get(rname) or {}
        rel_tag = ""
        if rinfo.get("name"):
            rel = github_request(
                f"https://api.github.com/repos/{username}/{rinfo['name']}/releases/latest"
            )
            if rel and rel.get("tag_name"):
                rel_tag = rel["tag_name"]
        proj_meta.append(
            {
                "repo": rname,
                "name": proj.get("name", ""),
                "desc": proj.get("desc", ""),
                "stars": int(rinfo.get("stargazers_count", 0)),
                "lang": rinfo.get("language") or "",
                "pushed_at": (rinfo.get("pushed_at") or "").split("T")[0],
                "release": rel_tag,
            }
        )

    snap = {
        "public_repos": int(live.get("public_repos", 0)),
        "total_stars": int(live.get("total_stars", 0)),
        "latest_repo": live.get("latest_repo", ""),
        "latest_push": live.get("latest_push", ""),
        "top_langs": live.get("top_langs", ""),
        "projects": proj_meta,
    }
    raw = json.dumps(snap, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20], snap


def write_live_hud_tiles(cfg, live, state, theme):
    """Writes the 3 lightweight, pure-XML Command HUD tiles into assets/live/ (<0.05s)."""
    os.makedirs("assets/live", exist_ok=True)
    hud_term_svg, hud_repos_svg, hud_stars_svg = make_split_command_hud_svgs(
        cfg, live, state, theme
    )
    with open("assets/live/hud_terminal.svg", "w", encoding="utf-8") as f:
        f.write(hud_term_svg)
    with open("assets/live/hud_repos.svg", "w", encoding="utf-8") as f:
        f.write(hud_repos_svg)
    with open("assets/live/hud_stars.svg", "w", encoding="utf-8") as f:
        f.write(hud_stars_svg)


def render_theme_vault_folder(theme_key, cfg, live, state, hosted_tracks, web_track_count, repo_releases_cache):
    """Pre-builds every themed SVG for one color mode into assets/themes/<theme_key>/."""
    theme = THEMES[theme_key]
    tdir = os.path.join("assets", "themes", theme_key)
    os.makedirs(tdir, exist_ok=True)

    # 1. Modular 2K Living Header Banner
    live_header_svg = (
        header_banner_engine.make_live_header_banner_svg(cfg, theme)
        if header_banner_engine is not None
        else None
    )
    with open(os.path.join(tdir, "banner.svg"), "w", encoding="utf-8") as f:
        f.write(live_header_svg if live_header_svg is not None else make_banner_svg(cfg, theme))

    # 1b. Top Intro Summary Banner
    with open(os.path.join(tdir, "intro_banner.svg"), "w", encoding="utf-8") as f:
        f.write(make_intro_banner_svg(cfg, theme))

    # 2. Live Neon Control Header
    live_neon_ctrl_svg = (
        hud_fx_engine.make_live_neon_control_svg(theme)
        if hud_fx_engine is not None
        else None
    )
    has_live_neon_control = live_neon_ctrl_svg is not None
    if has_live_neon_control:
        with open(os.path.join(tdir, "neon_control.svg"), "w", encoding="utf-8") as f:
            f.write(live_neon_ctrl_svg)

    # 3. 4 Theme Switcher Buttons (with THIS theme_key lit up as LIVE MODE!)
    for bkey, bdata in THEMES.items():
        live_btn_svg = (
            hud_fx_engine.make_live_theme_button_svg(bkey, bdata, bkey == theme_key)
            if hud_fx_engine is not None
            else None
        )
        with open(os.path.join(tdir, f"btn_{bkey}.svg"), "w", encoding="utf-8") as f:
            f.write(
                live_btn_svg
                if live_btn_svg is not None
                else make_theme_button_svg(bkey, bdata, bkey == theme_key)
            )

    # 4. Instant Track Rack Header + Track Slots 01..NN
    if hosted_tracks:
        with open(os.path.join(tdir, "track_rack_header.svg"), "w", encoding="utf-8") as f:
            f.write(make_track_rack_header_svg(len(hosted_tracks), web_track_count, theme))
        for idx, tr in enumerate(hosted_tracks, start=1):
            with open(os.path.join(tdir, f"track_slot_{idx:02d}.svg"), "w", encoding="utf-8") as f:
                f.write(make_track_slot_svg(tr, idx, theme))

    # 5. Full Stereo DJ Deck Launcher Banner
    total_music_tracks = max(web_track_count, len(hosted_tracks))
    live_dj_svg = (
        hud_fx_engine.make_live_dj_deck_banner_svg(theme, total_music_tracks)
        if hud_fx_engine is not None
        else None
    )
    with open(os.path.join(tdir, "music_deck.svg"), "w", encoding="utf-8") as f:
        f.write(
            live_dj_svg
            if live_dj_svg is not None
            else make_music_deck_svg(cfg, theme, total_music_tracks, bool(hosted_tracks))
        )

    # 6. Flagship Builds Header
    live_flagship_svg = (
        hud_fx_engine.make_live_flagship_banner_svg(theme)
        if hud_fx_engine is not None
        else None
    )
    with open(os.path.join(tdir, "projects_header.svg"), "w", encoding="utf-8") as f:
        f.write(
            live_flagship_svg
            if live_flagship_svg is not None
            else make_section_header_svg(
                "CLICKABLE FLAGSHIP BUILDS",
                "LIVE VERSIONS PULLED AUTOMATICALLY FROM GITHUB — CLICK ANY CARD TO LAUNCH",
                theme,
                "secondary",
            )
        )

    # 7. Flagship Project Cards (reusing cached release API lookups across all 4 themes!)
    card_urls = []
    orig_req = github_request

    def _cached_req(url, method="GET", payload=None):
        if method == "GET" and url in repo_releases_cache:
            return repo_releases_cache[url]
        res = orig_req(url, method=method, payload=payload)
        if method == "GET":
            repo_releases_cache[url] = res
        return res

    globals()["github_request"] = _cached_req
    try:
        active_projects = resolve_featured_projects(cfg, live)
        for idx, proj in enumerate(active_projects):
            svg_code, url = make_project_card_svg(proj, idx, live, cfg["username"], theme, cfg)
            with open(os.path.join(tdir, f"card_{idx}.svg"), "w", encoding="utf-8") as f:
                f.write(svg_code)
            card_urls.append(url)
        # Prune stale card_N.svg files if repo count decreased (e.g., after healing a duplicate 404 card)
        for fname in os.listdir(tdir):
            m = re.match(r"^card_(\d+)\.svg$", fname)
            if m and int(m.group(1)) >= len(active_projects):
                try:
                    os.remove(os.path.join(tdir, fname))
                except OSError:
                    pass
    finally:
        globals()["github_request"] = orig_req

    # 8. Operator Showcase, Stack/About, and Bunker Comms Footer
    showcase_svg = make_operator_showcase_svg(cfg, state, theme)
    has_showcase = showcase_svg is not None
    if has_showcase:
        with open(os.path.join(tdir, "operator_showcase.svg"), "w", encoding="utf-8") as f:
            f.write(showcase_svg)

    with open(os.path.join(tdir, "stack_about.svg"), "w", encoding="utf-8") as f:
        f.write(make_stack_about_svg(cfg, theme))

    with open(os.path.join(tdir, "dossier_bar.svg"), "w", encoding="utf-8") as f:
        f.write(make_dossier_bar_svg(theme))

    with open(os.path.join(tdir, "footer.svg"), "w", encoding="utf-8") as f:
        f.write(make_footer_svg(cfg, theme))

    return card_urls, has_showcase, has_live_neon_control


def run_fast_theme_switch():
    """
    EXPRESS SWITCH LANE (pure Python stdlib, ZERO Pillow/NumPy, < 0.5 seconds):
      - Accepts the visitor's [THEME] issue, posts reply, closes ticket.
      - Updates ONLY the 3 pure-XML live HUD tiles (assets/live/hud_*.svg) with
        the visitor's handle, click counter, and new active color.
      - Repoints README.md straight to the pre-baked assets/themes/<chosen>/ vault.
      - Never touches docs/index.html so GitHub Pages does NOT trigger a second workflow.
    Returns True if express switch succeeded, False if the 4-theme vault needs a full build.
    """
    with open("profile_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    state = handle_visitor_interaction(state, username)
    active_key = state["active_theme"]

    if not vault_is_complete([active_key]):
        print(f"[EXPRESS] Pre-baked vault missing for '{active_key}'; falling back to full build.")
        return False

    theme = THEMES[active_key]
    cached_live = state.get("cached_live") or {
        "public_repos": 0,
        "total_stars": 0,
        "latest_repo": "RABBiT-TV-2.0",
        "latest_push": "LIVE",
        "top_langs": "Python / TypeScript / C#",
    }

    write_live_hud_tiles(cfg, cached_live, state, theme)

    playlist = get_playlist(cfg)
    hosted_tracks = [t for t in playlist if (t.get("inline_video_url") or "").strip()]
    card_urls = state.get("card_urls") or [
        f"https://github.com/{username}/{p.get('repo', '')}"
        if p.get("repo")
        else f"https://github.com/{username}?tab=repositories"
        for p in cfg.get("featured_projects", [])
    ]
    has_showcase = bool(
        state.get(
            "has_showcase",
            os.path.isfile(os.path.join("assets", "themes", active_key, "operator_showcase.svg")),
        )
    )
    has_live_neon_control = bool(
        state.get(
            "has_live_neon_control",
            os.path.isfile(os.path.join("assets", "themes", active_key, "neon_control.svg")),
        )
    )

    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(
            build_readme(
                cfg,
                card_urls,
                has_showcase,
                hosted_tracks,
                has_live_neon_control,
                active_key=active_key,
            )
        )

    print(
        f"[EXPRESS SWITCH COMPLETE] Theme -> {active_key} | "
        f"Visitor: @{state.get('last_visitor')} ({state.get('override_count')} clicks) | "
        f"0 images re-rendered!"
    )
    return True


def run_check_stats():
    """Checks whether GitHub stats changed or the 4-theme vault is incomplete (for 6h cron)."""
    with open("profile_config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    needs_vault = not vault_is_complete()
    live = get_live_data(username)
    new_hash, _ = compute_live_stats_snapshot(cfg, live)
    stats_changed = (state.get("stats_hash") != new_hash) or needs_vault

    out_path = os.environ.get("GITHUB_OUTPUT")
    val = "true" if stats_changed else "false"
    if out_path:
        with open(out_path, "a", encoding="utf-8") as out:
            out.write(f"needs_rebuild={val}\n")

    print(
        f"[STATS CHECK] needs_rebuild={val} "
        f"(vault_complete={not needs_vault}, prev_hash={state.get('stats_hash')}, cur_hash={new_hash})"
    )
    return stats_changed


def main():
    if "--organize-repo" in sys.argv:
        organize_repo_structure("profile_config.json")
        return

    if "--check-stats" in sys.argv:
        run_check_stats()
        return

    if "--fast-switch" in sys.argv:
        ok = run_fast_theme_switch()
        if not ok:
            sys.exit(2)
        return

    if "--render-video" in sys.argv:
        organize_repo_structure("profile_config.json")
        if music_engine is not None:
            force_all = "--force-all" in sys.argv
            music_engine.render_new_or_changed_tracks(
                cfg_path="profile_config.json",
                themes_dict=THEMES,
                force_all=force_all,
            )
        else:
            print("music_engine.py not found; skipping video render.")
        return

    # Full Vault Build: organize repo, sync playlist, pre-bake all 4 theme vaults, update live HUD & DJ deck
    organize_repo_structure("profile_config.json")

    if music_engine is not None:
        cfg, _ = music_engine.sync_playlist_config("profile_config.json")
    else:
        with open("profile_config.json", "r", encoding="utf-8") as f:
            cfg = json.load(f)

    username = cfg["username"]
    state = load_state(cfg.get("default_theme", "grunge-pink"), username)
    state = handle_visitor_interaction(state, username)

    active_key = state["active_theme"]
    active_theme = THEMES[active_key]

    os.makedirs("assets", exist_ok=True)
    live = get_live_data(username)
    playlist = get_playlist(cfg)
    hosted_tracks = [t for t in playlist if (t.get("inline_video_url") or "").strip()]

    # Build Full Stereo DJ Deck web page once (supports live ?theme= URL switching in browser!)
    web_track_count = build_music_player_page(cfg, active_theme)

    # Pre-bake ALL 4 theme vaults so visitor color clicks take ~0.5s with zero image rendering!
    repo_releases_cache = {}
    card_urls = []
    has_showcase = False
    has_live_neon_control = False

    for tkey in THEMES:
        print(f"--- Building Theme Vault [{tkey}] ---")
        c_urls, h_show, h_neon = render_theme_vault_folder(
            tkey, cfg, live, state, hosted_tracks, web_track_count, repo_releases_cache
        )
        if tkey == active_key or not card_urls:
            card_urls = c_urls
            has_showcase = h_show
            has_live_neon_control = h_neon

    # Pre-bake 2K Command HUD plates into assets/live/_cache/ (used by both Full Build & Express Switch!)
    prepare_command_hud_plates()

    # Write the 3 live-updating Command HUD tiles into assets/live/
    write_live_hud_tiles(cfg, live, state, active_theme)

    # Remove old pre-vault root SVGs from assets/ so the folder tree stays spotless
    cleanup_legacy_root_svgs()

    # Save live stats snapshot & metadata in state.json for instant Express Switches & 6h smart checks
    stats_hash, _ = compute_live_stats_snapshot(cfg, live)
    state["stats_hash"] = stats_hash
    state["cached_live"] = {
        "public_repos": live["public_repos"],
        "total_stars": live["total_stars"],
        "latest_repo": live["latest_repo"],
        "latest_push": live["latest_push"],
        "top_langs": live["top_langs"],
    }
    state["card_urls"] = card_urls
    state["has_showcase"] = has_showcase
    state["has_live_neon_control"] = has_live_neon_control

    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    with open("README.md", "w", encoding="utf-8") as f:
        f.write(
            build_readme(
                cfg,
                card_urls,
                has_showcase,
                hosted_tracks,
                has_live_neon_control,
                active_key=active_key,
            )
        )

    print(
        f"Rabbit Neon Engine v17.4.1 Full Vault Build complete! Active: {active_key} | "
        f"Vaults: {len(THEMES)} | Cards: {len(card_urls)} | "
        f"Hosted Decks: {len(hosted_tracks)} | DJ Web Tracks: {web_track_count} | "
        f"Showcase: {has_showcase}"
    )


if __name__ == "__main__":
    main()