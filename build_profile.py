"""RABBiT PRODUCTIONS — Modular Profile Engine Orchestrator (v18.0)."""

import hashlib
import importlib
import json
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request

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

import profile_common
import command_hud_engine
import cards_engine
import bio_stack_engine
import showcase_footer_engine
import dj_web_engine

from profile_common import (
    CANVAS_BG,
    THEMES,
    _has_word,
    _norm_key,
    clip,
    esc,
    find_asset_file,
    get_playlist,
)


def github_request(url, method="GET", payload=None):
    headers = {
        "User-Agent": "Rabbit-Neon-Engine-V18.0",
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

    if _has_word(hay, ("winforge", "winforgex", "forge x")):
        return "WINDOWS FORGE", "winforge", "winforgex.jpg"
    if _has_word(hay, ("ftap", "f-tap", "f tap")):
        return "OFFLINE LOCK", "ftap", "ftap.jpg"
    if _has_word(hay, ("rabbit",)) and _has_word(hay, ("tv",)):
        return "MULTI-PLATFORM TV", "rabbit_tv", "RabbitTv2.0.jpg"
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

    bio_url = f"{repo_url}/blob/main/MANIFESTO.md" if os.path.isfile("MANIFESTO.md") else profile_url

    return f"""<div align="center">
<a href="{profile_url}"><img src="{tdir}/banner.svg" width="100%" alt="RABBiT PRODUCTIONS" /></a>
<a href="{bio_url}"><img src="{tdir}/intro_bio.svg" width="100%" alt="Rabbit Productions — Solo Developer Manifesto" /></a>
{hud_block}
<a href="{btn_links['grunge-pink']}"><img src="{tdir}/btn_grunge-pink.svg" width="50%" alt="Grunge Pink" /></a><a href="{btn_links['cyber-cyan']}"><img src="{tdir}/btn_cyber-cyan.svg" width="50%" alt="Cyber Cyan" /></a>
<a href="{btn_links['toxic-green']}"><img src="{tdir}/btn_toxic-green.svg" width="50%" alt="Toxic Green" /></a><a href="{btn_links['overdrive-red']}"><img src="{tdir}/btn_overdrive-red.svg" width="50%" alt="Overdrive Red" /></a>
{sound_section}<a href="{repos_url}"><img src="{tdir}/projects_header.svg" width="100%" alt="Flagship Builds" /></a>
{cards_block}{showcase_line}<a href="{bio_url}"><img src="{tdir}/stack_about.svg" width="100%" alt="Core Tech Stack & About Rabbit Productions" /></a>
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
    "introbiochassis",
    "stackaboutchassis2",
    "stackaboutchassis",
    "stackpillplate",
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
    "rabbitmascot",
    "cyberrabbitmascot",
    "nightlymascot",
    "mascot",
    "7685",
}

ENGINE_MODULE_FILES = (
    "header_banner_engine.py",
    "hud_fx_engine.py",
    "music_engine.py",
    "profile_common.py",
    "command_hud_engine.py",
    "cards_engine.py",
    "bio_stack_engine.py",
    "showcase_footer_engine.py",
    "dj_web_engine.py",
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
            "winforgex",
            "winforge",
            "ftap",
            "f-tap",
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

    for mod_name in (
        "music_engine",
        "hud_fx_engine",
        "header_banner_engine",
        "profile_common",
        "command_hud_engine",
        "cards_engine",
        "bio_stack_engine",
        "showcase_footer_engine",
        "dj_web_engine",
    ):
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
        for req in ("banner.svg", "intro_bio.svg", "music_deck.svg", "projects_header.svg", "footer.svg", "stack_about.svg"):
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
    hud_term_svg, hud_repos_svg, hud_stars_svg = command_hud_engine.make_split_command_hud_svgs(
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
        f.write(live_header_svg if live_header_svg is not None else command_hud_engine.make_banner_svg(cfg, theme))

    # 1b. Top Manifesto Intro Banner
    with open(os.path.join(tdir, "intro_bio.svg"), "w", encoding="utf-8") as f:
        f.write(bio_stack_engine.make_intro_bio_svg(cfg, theme))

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
                else command_hud_engine.make_theme_button_svg(bkey, bdata, bkey == theme_key)
            )

    # 4. Instant Track Rack Header + Track Slots 01..NN
    if hosted_tracks:
        with open(os.path.join(tdir, "track_rack_header.svg"), "w", encoding="utf-8") as f:
            f.write(command_hud_engine.make_track_rack_header_svg(len(hosted_tracks), web_track_count, theme))
        for idx, tr in enumerate(hosted_tracks, start=1):
            with open(os.path.join(tdir, f"track_slot_{idx:02d}.svg"), "w", encoding="utf-8") as f:
                f.write(command_hud_engine.make_track_slot_svg(tr, idx, theme))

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
            else command_hud_engine.make_music_deck_svg(cfg, theme, total_music_tracks, bool(hosted_tracks))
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
            else command_hud_engine.make_section_header_svg(
                "CLICKABLE FLAGSHIP BUILDS",
                "LIVE VERSIONS PULLED AUTOMATICALLY FROM GITHUB — CLICK ANY CARD TO LAUNCH",
                theme,
                "secondary",
            )
        )

    # 7. Flagship Project Cards (reusing cached release API lookups across all 4 themes!)
    card_urls = []

    def _cached_req(url, method="GET", payload=None):
        if method == "GET" and url in repo_releases_cache:
            return repo_releases_cache[url]
        res = github_request(url, method=method, payload=payload)
        if method == "GET":
            repo_releases_cache[url] = res
        return res

    active_projects = resolve_featured_projects(cfg, live)
    for idx, proj in enumerate(active_projects):
        svg_code, url = cards_engine.make_project_card_svg(
            proj, idx, live, cfg["username"], theme, cfg, request_fn=_cached_req
        )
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

    # 8. Operator Showcase, Stack/About, and Bunker Comms Footer
    showcase_svg = showcase_footer_engine.make_operator_showcase_svg(cfg, state, theme)
    has_showcase = showcase_svg is not None
    if has_showcase:
        with open(os.path.join(tdir, "operator_showcase.svg"), "w", encoding="utf-8") as f:
            f.write(showcase_svg)

    with open(os.path.join(tdir, "stack_about.svg"), "w", encoding="utf-8") as f:
        f.write(bio_stack_engine.make_stack_about_svg(cfg, theme))

    with open(os.path.join(tdir, "footer.svg"), "w", encoding="utf-8") as f:
        f.write(showcase_footer_engine.make_footer_svg(cfg, theme))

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
    web_track_count = dj_web_engine.build_music_player_page(cfg, active_theme)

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
    command_hud_engine.prepare_command_hud_plates()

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
        f"Rabbit Neon Engine v18.0 Modular Full Vault Build complete! Active: {active_key} | "
        f"Vaults: {len(THEMES)} | Cards: {len(card_urls)} | "
        f"Hosted Decks: {len(hosted_tracks)} | DJ Web Tracks: {web_track_count} | "
        f"Showcase: {has_showcase}"
    )


if __name__ == "__main__":
    main()
