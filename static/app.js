/* descarga-studio — lógica de UI (cyberpunk, estilo Vizcoso) */

(() => {
  "use strict";

  /* ============ Lluvia digital (Matrix) ============ */
  const RAIN = () => {
    const canvas = document.getElementById("rain");
    const ctx = canvas.getContext("2d");
    const KATAKANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン";
    const ASCII = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<>/{}[]|&^%$#@!";
    const CHARS = KATAKANA + ASCII;
    const FS = 14;
    let drops = [];
    let w = 0, h = 0;

    const rndChar = () => CHARS[Math.floor(Math.random() * CHARS.length)];

    const resize = () => {
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
      const cols = Math.floor(w / FS);
      drops = Array.from({ length: cols }, () => {
        const len = 8 + Math.floor(Math.random() * 9);
        return {
          x: Math.random() * cols * FS,
          y: Math.random() * h * -1,
          speed: 1.6 + Math.random() * 2.6,
          length: len,
          chars: Array.from({ length: len }, rndChar),
        };
      });
    };

    const draw = () => {
      ctx.fillStyle = "rgba(10,10,15,0.06)";
      ctx.fillRect(0, 0, w, h);
      ctx.font = FS + 'px "Courier New", monospace';
      ctx.textAlign = "left";
      for (const d of drops) {
        for (let j = 0; j < d.length; j++) {
          const y = d.y - j * FS;
          if (y < -FS || y > h + FS) continue;
          if (j > 0 && Math.random() < 0.04) d.chars[j] = rndChar();
          if (j === 0) { ctx.globalAlpha = 0.85; ctx.fillStyle = "#ffffff"; }
          else if (j < 3) { ctx.globalAlpha = 0.65; ctx.fillStyle = "#00ff41"; }
          else { ctx.globalAlpha = 0.18; ctx.fillStyle = "#00ff41"; }
          ctx.fillText(d.chars[j], d.x, y);
        }
        d.y += d.speed;
        if (d.y > h + d.length * FS) {
          d.y = -d.length * FS;
          d.length = 8 + Math.floor(Math.random() * 9);
          d.chars = Array.from({ length: d.length }, rndChar);
        }
      }
      ctx.globalAlpha = 1;
      requestAnimationFrame(draw);
    };

    window.addEventListener("resize", resize);
    resize();
    draw();
  };
  RAIN();

  /* ============ Sonidos Web Audio (blips) ============ */
  let audioCtx = null;
  const beep = (freq, dur, type = "square", vol = 0.04) => {
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === "suspended") audioCtx.resume();
      const o = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      o.frequency.value = freq;
      o.type = type;
      g.gain.setValueAtTime(vol, audioCtx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + dur);
      o.connect(g); g.connect(audioCtx.destination);
      o.start(); o.stop(audioCtx.currentTime + dur);
    } catch (e) { /* audio puede fallar, no crítico */ }
  };
  document.querySelectorAll(".btn, .chip, .terminal-input").forEach((el) => {
    el.addEventListener("mouseenter", () => beep(520, 0.06, "square", 0.02));
    el.addEventListener("click", () => beep(760, 0.1, "square", 0.04));
  });

  /* ============ Estado de la UI ============ */
  const $ = (id) => document.getElementById(id);
  const query = $("query"), btnGo = $("btn-go");
  const jobsEl = $("jobs");
  const chips = { youtube: $("src-youtube"), spotify: $("src-spotify") };
  const modeChips = { audio: $("mode-audio"), video: $("mode-video") };
  const qualityBox = $("quality-box"), qualitySel = $("quality");

  let activeSource = "youtube";
  let activeMode = "audio";

  const SPOTIFY_RE = /^https?:\/\/(?:open\.)?spotify\.com\//i;
  const YOUTUBE_RE = /^https?:\/\/(?:www\.|music\.)?(?:youtube\.com|youtu\.be)\//i;
  const ANY_URL_RE = /^https?:\/\//i;
  const URL_RE_G = /https?:\/\/[^\s<>"')\]]+/g;

  function detectKind(text) {
    const t = text.trim();
    if (SPOTIFY_RE.test(t)) return "spotify";
    if (YOUTUBE_RE.test(t)) return "youtube";
    if (ANY_URL_RE.test(t)) return "auto";
    return "search";
  }

  function trimTrailingPunct(u) { return u.replace(/[),.;:!?]+$/g, ""); }

  function parseItems(raw) {
    const items = [];
    const seen = new Set();
    const add = (text, kind) => {
      const key = text.trim();
      if (!key || seen.has(key)) return;
      seen.add(key);
      items.push({ text: key, kind });
    };
    for (const line of raw.split(/\r?\n/)) {
      const urls = (line.match(URL_RE_G) || [])
        .flatMap((u) => u.split(/(?=https?:\/\/)/i))
        .map(trimTrailingPunct).filter(Boolean);
      if (urls.length) {
        urls.forEach((u) => add(u, detectKind(u)));
      } else {
        const t = line.trim();
        if (t) add(t, "search");
      }
    }
    return items;
  }

  function refreshSourceUI() {
    chips.youtube.classList.toggle("active", activeSource === "youtube");
    chips.spotify.classList.toggle("active", activeSource === "spotify");
  }
  Object.entries(chips).forEach(([src, el]) => {
    el.addEventListener("click", () => { activeSource = src; refreshSourceUI(); });
  });
  refreshSourceUI();

  function refreshModeUI() {
    modeChips.audio.classList.toggle("active", activeMode === "audio");
    modeChips.video.classList.toggle("active", activeMode === "video");
    qualityBox.classList.toggle("hidden", activeMode !== "video");
  }
  Object.entries(modeChips).forEach(([mode, el]) => {
    el.addEventListener("click", () => { activeMode = mode; refreshModeUI(); });
  });
  refreshModeUI();

  function formatBytes(n) {
    if (!n) return "—";
    const u = ["B", "KB", "MB", "GB"];
    let i = 0;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return n.toFixed(1) + " " + u[i];
  }

  function zipName(meta) {
    const a = (meta.artist || "descarga").replace(/[\\/:*?"<>|,]/g, "_");
    const al = (meta.album || "tracks").replace(/[\\/:*?"<>|,]/g, "_");
    return (a + " - " + al) + ".zip";
  }

  /* ============ Tarjeta por job ============ */
  function createJobCard(item) {
    const card = document.createElement("section");
    card.className = "card-cyber job-card";

    const head = document.createElement("div");
    head.className = "job-head";
    const dot = document.createElement("span");
    dot.className = "pulse-dot";
    const title = document.createElement("span");
    title.className = "job-title";
    title.textContent = item.text.length > 90 ? item.text.slice(0, 87) + "…" : item.text;
    title.title = item.text;
    const src = document.createElement("span");
    const srcKind = item.kind === "search" ? activeSource : item.kind;
    src.className = "job-source " + (srcKind === "auto" ? "" : srcKind);
    src.textContent = srcKind.toUpperCase();
    const badge = document.createElement("span");
    badge.className = "state-badge";
    badge.textContent = "QUEUED";
    const toggle = document.createElement("button");
    toggle.className = "job-toggle";
    toggle.textContent = "LOG";
    const dismiss = document.createElement("button");
    dismiss.className = "job-dismiss";
    dismiss.textContent = "✕";
    dismiss.title = "Descartar tarjeta";
    head.append(dot, title, src, badge, toggle, dismiss);

    const consoleEl = document.createElement("pre");
    consoleEl.className = "job-console";
    toggle.addEventListener("click", () => consoleEl.classList.toggle("collapsed"));

    const body = document.createElement("div");
    body.className = "job-body hidden";

    card.append(head, consoleEl, body);
    jobsEl.prepend(card);

    const refs = { card, dot, title, src, badge, toggle, consoleEl, body, jobId: null, es: null };
    dismiss.addEventListener("click", () => {
      if (refs.es) { try { refs.es.close(); } catch (e) {} refs.es = null; }
      card.remove();
      beep(220, 0.08, "square", 0.03);
    });
    return refs;
  }

  function logLine(refs, text) {
    const div = document.createElement("div");
    if (/\[error\]|Error|ERROR/i.test(text)) div.className = "err";
    div.textContent = text;
    refs.consoleEl.appendChild(div);
    refs.consoleEl.scrollTop = refs.consoleEl.scrollHeight;
  }

  function setJobState(refs, state) {
    refs.badge.textContent = state.toUpperCase();
    refs.badge.classList.toggle("done", state === "done");
    refs.badge.classList.toggle("error", state === "error");
    refs.dot.classList.toggle("off", state === "done" || state === "error");
    if (state === "done" || state === "error") refs.consoleEl.classList.add("collapsed");
  }

  function renderResult(refs, meta) {
    const files = meta.files || [meta];
    const multi = files.length > 1;

    refs.body.innerHTML = "";
    refs.body.classList.remove("hidden");

    const grid = document.createElement("div");
    grid.className = "result-grid";

    const coverWrap = document.createElement("div");
    coverWrap.className = "cover-wrap";
    const cover = document.createElement("img");
    cover.className = "job-cover"; cover.alt = "carátula";
    const ph = document.createElement("div");
    ph.className = "cover-ph"; ph.textContent = "▓▓";
    if (meta.cover) {
      cover.style.display = "block"; ph.style.display = "none";
      cover.src = `/api/jobs/${refs.jobId}/cover`;
    }
    coverWrap.append(cover, ph);

    const info = document.createElement("div");
    info.className = "result-info";
    const addMeta = (label, value, cls) => {
      const line = document.createElement("div");
      line.className = "meta-line";
      const k = document.createElement("span"); k.className = "dim"; k.textContent = label;
      const v = document.createElement("span"); if (cls) v.className = cls; v.textContent = value || "—";
      line.append(k, v); info.appendChild(line);
    };
    const isVideo = meta.mode === "video";
    addMeta("TITLE", meta.title || "desconocido", "strong");
    if (isVideo) {
      addMeta("CANAL", meta.artist || "—");
      const ext = (meta.ext || "mp4").toUpperCase();
      const res = meta.width ? `${meta.width}x${meta.height}` : "?";
      addMeta("FORMAT", `${ext} · ${res} · ${meta.codec || "?"}`, "meta-format");
    } else {
      addMeta("ARTIST", meta.artist || "—");
      addMeta("ALBUM", meta.album || "—", "meta-album");
      addMeta("FORMAT", (meta.codec || "mp3").toUpperCase() + " · " + (meta.bitrate ? Math.round(meta.bitrate / 1000) + " kbps" : "? kbps") + " · CBR", "meta-format");
    }
    if (multi) {
      const totalMB = files.reduce((a, f) => a + (f.size || 0), 0);
      addMeta("SIZE", files.length + " TRACKS · " + formatBytes(totalMB), "meta-size");
    } else {
      addMeta("SIZE", formatBytes(meta.size), "meta-size");
    }
    grid.append(coverWrap, info);
    refs.body.appendChild(grid);

    const saveBtn = document.createElement("button");
    saveBtn.className = "btn btn-magenta btn-big job-save";
    const saveBox = document.createElement("div");
    saveBox.className = "save-progress hidden";
    saveBox.innerHTML = '<div class="save-bar"><span></span></div><span class="save-pct"></span>';
    const bar = saveBox.querySelector(".save-bar span");
    const pct = saveBox.querySelector(".save-pct");
    const progress = { box: saveBox, bar, pct };

    let saveSpec;
    if (multi) {
      saveBtn.textContent = "🗜 DESCARGAR TODO (.ZIP)";
      saveSpec = { url: `/api/jobs/${refs.jobId}/zip`, suggested: zipName(meta), desc: "ZIP", ext: [".zip"] };
      refs.body.appendChild(saveBtn);
      refs.body.appendChild(saveBox);
      renderTracklist(refs, files, meta, progress);
    } else if (isVideo) {
      saveBtn.textContent = "💾 GUARDAR VIDEO";
      const fn = decodeURIComponent(meta.filename || ("video." + (meta.ext || "mp4")));
      const dotExt = "." + ((meta.ext || "mp4").replace(/^\./, ""));
      saveSpec = { url: `/api/jobs/${refs.jobId}/file?name=${encodeURIComponent(fn)}`, suggested: fn, desc: "VIDEO", ext: [dotExt] };
      refs.body.appendChild(saveBtn);
      refs.body.appendChild(saveBox);
    } else {
      saveBtn.textContent = "💾 GUARDAR ARCHIVO";
      const fn = decodeURIComponent(meta.filename || "descarga.mp3");
      saveSpec = { url: `/api/jobs/${refs.jobId}/file?name=${encodeURIComponent(fn)}`, suggested: fn, desc: "MP3", ext: [".mp3"] };
      refs.body.appendChild(saveBtn);
      refs.body.appendChild(saveBox);
    }
    saveBtn.addEventListener("click", () => saveFile(saveSpec.url, saveSpec.suggested, saveSpec.desc, saveSpec.ext, progress));

    refs.title.textContent = (meta.title || refs.title.textContent);
    [523, 659, 784].forEach((f, i) => setTimeout(() => beep(f, 0.18, "square", 0.05), i * 130));
  }

  function renderTracklist(refs, files, meta, progress) {
    const wrap = document.createElement("div");
    wrap.className = "tracks-wrap";
    const head = document.createElement("div");
    head.className = "tracks-head";
    const missing = (meta && meta.missing) || [];
    const expected = (meta && meta.expected) || files.length;
    const counter = document.createElement("span");
    counter.className = "neon-amber" + (missing.length ? " warn" : "");
    counter.textContent = missing.length
      ? `${files.length}/${expected} PISTAS · FALTAN ${missing.map((n) => String(n).padStart(2, "0")).join(", ")}`
      : files.length + " ARCHIVOS";
    head.innerHTML = '<span class="dim">TRACKS ENCONTRADOS</span> ';
    head.appendChild(counter);
    wrap.appendChild(head);

    files.forEach((f, i) => {
      const row = document.createElement("div");
      row.className = "track-row";
      const name = decodeURIComponent(f.filename || ("track_" + i + ".mp3"));
      const num = document.createElement("span");
      num.className = "track-num";
      num.textContent = String(f.track_number || (i + 1)).padStart(2, "0");
      const nm = document.createElement("span");
      nm.className = "track-name";
      const b = document.createElement("b"); b.textContent = f.title || name;
      nm.appendChild(b);
      if (f.artist) nm.append(" — " + f.artist);
      const sz = document.createElement("span");
      sz.className = "track-size"; sz.textContent = formatBytes(f.size);
      const btn = document.createElement("button");
      btn.className = "track-save"; btn.textContent = "GUARDAR";
      btn.addEventListener("click", () => saveFile(
        `/api/jobs/${refs.jobId}/file?name=${encodeURIComponent(name)}`, name, "MP3", [".mp3"], progress
      ));
      row.append(num, nm, sz, btn);
      wrap.appendChild(row);
    });
    refs.body.appendChild(wrap);
  }

  /* ============ SSE por job ============ */
  function listenJob(refs) {
    const es = new EventSource(`/api/jobs/${refs.jobId}/events`);
    refs.es = es;
    es.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.state) setJobState(refs, msg.state);
      if (msg.line) logLine(refs, msg.line);
      if (msg.meta && msg.state === "done") renderResult(refs, msg.meta);
      if (msg.error) logLine(refs, "[error] " + msg.error);
    };
    es.onerror = () => {
      es.close();
      refs.es = null;
      fetch(`/api/jobs/${refs.jobId}`).then((r) => r.json()).then((j) => {
        if (j.state === "done") renderResult(refs, j.meta);
        else if (j.state === "error") setJobState(refs, "error");
      }).catch(() => {});
    };
  }

  /* ============ Inicio de descarga ============ */
  async function startDownload() {
    const raw = query.value;
    const items = parseItems(raw);
    if (!items.length) { beep(180, 0.2, "sawtooth", 0.06); query.focus(); return; }

    beep(880, 0.15, "square", 0.05);
    for (const item of items) {
      const refs = createJobCard(item);
      logLine(refs, "> iniciando descarga…");
      try {
        const source = item.kind === "search" ? activeSource : (item.kind === "auto" ? "" : item.kind);
        const quality = activeMode === "video" ? qualitySel.value : "max";
        const res = await fetch("/api/download", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: item.text, source, mode: activeMode, quality }),
        });
        if (!res.ok) throw new Error("HTTP " + res.status + " " + (await res.text()));
        const data = await res.json();
        refs.jobId = data.id;
        const label = (item.kind === "search" ? activeSource : item.kind).toUpperCase();
        refs.src.textContent = label + (activeMode === "video" ? " · VID" : "");
        listenJob(refs);
      } catch (e) {
        setJobState(refs, "error");
        logLine(refs, "[error] no se pudo lanzar la descarga: " + e.message);
      }
    }
  }

  /* ============ Guardado nativo con diálogo ============ */
  async function saveFile(url, suggested, desc, acceptExt, progress) {
    beep(760, 0.12, "square", 0.05);
    try {
      if (!window.showSaveFilePicker || !window.isSecureContext) {
        const a = document.createElement("a");
        a.href = url; a.download = suggested;
        document.body.appendChild(a); a.click(); a.remove();
        return;
      }

      const handle = await window.showSaveFilePicker({
        suggestedName: suggested,
        types: [{ description: desc, accept: { "application/octet-stream": acceptExt } }],
      });

      const res = await fetch(url);
      if (!res.ok || !res.body) throw new Error("HTTP " + res.status);
      const total = Number(res.headers.get("content-length") || 0);

      if (progress) { progress.box.classList.remove("hidden"); progress.bar.style.width = "0%"; progress.pct.textContent = ""; }
      const writable = await handle.createWritable();
      const reader = res.body.getReader();
      const writer = writable.getWriter();
      let received = 0;
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          await writer.write(value);
          received += value.length;
          if (total && progress) {
            const p = Math.min(100, Math.round((received / total) * 100));
            progress.bar.style.width = p + "%";
            progress.pct.textContent = p + "%";
          }
        }
        await writer.close();
        await writable.close();
        if (progress) {
          progress.bar.style.width = "100%";
          progress.pct.textContent = "LISTO ✓";
          beep(1046, 0.3, "square", 0.05);
          setTimeout(() => progress.box.classList.add("hidden"), 2500);
        }
      } finally {
        try { reader.cancel(); } catch (e) {}
      }
    } catch (e) {
      if (e && e.name === "AbortError") return; // usuario canceló el diálogo
      if (progress) { progress.pct.textContent = "ERROR"; progress.box.classList.remove("hidden"); }
      console.error(e);
    }
  }

  btnGo.addEventListener("click", startDownload);
  query.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); startDownload(); }
  });
})();