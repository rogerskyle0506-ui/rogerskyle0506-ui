"""RABBiT PRODUCTIONS — Full Stereo DJ Deck & 6-Shader Web Visualizer (docs/index.html)."""

import json
import os
import re
import shutil

from profile_common import THEMES, esc, get_playlist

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
