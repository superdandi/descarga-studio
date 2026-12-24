"""descarga-studio — lógica de descarga (yt-dlp / spotdl).

Modo música (default): MP3 320 kbps CBR con metadata y carátula embebidas.
Modo video: MP4 (mejor video+audio, o hasta la altura elegida).
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
VENV_BIN = PROJECT_DIR / ".venv" / "bin"
YTDLP = str(VENV_BIN / "yt-dlp")
SPOTDL = str(VENV_BIN / "spotdl")
FFPROBE = "/usr/bin/ffprobe"
FFMPEG = "/usr/bin/ffmpeg"
DENO_BIN = str(Path.home() / ".deno" / "bin")
TMP_ROOT = Path(__file__).resolve().parent / ".data" / "jobs"
MP3_QUALITY = "320"  # 320 kbps CBR
VIDEO_QUALITIES = {"max", "2160", "1440", "1080", "720", "480", "360"}
AUDIO_EXTS = {".mp3"}
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
MEDIA_EXTS = AUDIO_EXTS | VIDEO_EXTS
TTL_SECONDS = 45 * 60
MAX_LOG_LINES = 4000
MAX_CONCURRENT = 3

SPOTIFY_RE = re.compile(
    r"https?://(?:open\.)?spotify\.com/(?:intl-[a-z0-9-]+/)?(?:track|album|playlist|artist|show|episode|user)/",
    re.IGNORECASE,
)
YOUTUBE_RE = re.compile(
    r"https?://(?:www\.|music\.)?(youtube\.com|youtu\.be)", re.IGNORECASE
)
URL_RE = re.compile(r"^https?://", re.IGNORECASE)


def _env() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = f"{VENV_BIN}:{DENO_BIN}:{env.get('PATH', '')}"
    env["HOME"] = str(Path.home())
    return env


def detect_source(text: str, forced: str | None = None) -> str:
    """Devuelve 'spotify' | 'youtube' | 'auto' según el texto ingresado."""
    if forced in ("spotify", "youtube"):
        return forced
    if not URL_RE.match(text):
        return "auto"  # término de búsqueda
    if SPOTIFY_RE.search(text):
        return "spotify"
    if YOUTUBE_RE.search(text):
        return "youtube"
    return "auto"  # otro enlace: lo intenta yt-dlp


class Job:
    def __init__(
        self,
        text: str,
        forced_source: str,
        mode: str = "audio",
        quality: str = "max",
    ):
        self.id = uuid.uuid4().hex[:12]
        self.text = text.strip()
        self.forced_source = forced_source
        self.mode = mode if mode in ("audio", "video") else "audio"
        self.quality = quality if quality in VIDEO_QUALITIES else "max"
        self.source = detect_source(self.text, forced_source)
        self.state = "queued"  # queued|running|done|error
        self.log: list[str] = []
        self.queues: set[asyncio.Queue] = set()
        self.path: Path | None = None
        self.meta: dict = {}
        self.error: str | None = None
        self.created = time.time()
        self.dir = TMP_ROOT / self.id
        self.dir.mkdir(parents=True, exist_ok=True)

    def emit(self, line: str) -> None:
        line = line.strip("\r\n")
        self.log.append(line)
        if len(self.log) > MAX_LOG_LINES:
            del self.log[: len(self.log) - MAX_LOG_LINES]
        for q in list(self.queues):
            q.put_nowait(line)

    def snapshot(self) -> dict:
        return {
            "id": self.id,
            "text": self.text,
            "source": self.source,
            "mode": self.mode,
            "quality": self.quality,
            "state": self.state,
            "error": self.error,
            "log": self.log,
            "meta": self.meta,
        }

    def set_state(self, state: str) -> None:
        self.state = state
        for q in list(self.queues):
            q.put_nowait("__state__" + state)


JOBS: dict[str, Job] = {}
_SEM = asyncio.Semaphore(MAX_CONCURRENT)


def get_job(job_id: str) -> Job | None:
    return JOBS.get(job_id)


async def _stream_cmd(job: Job, cmd: list[str], cwd: Path) -> int:
    job.emit("$ " + " ".join(cmd))
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=_env(),
        )
    except FileNotFoundError as exc:
        job.emit(f"[error] comando no encontrado: {exc}")
        return 127
    assert proc.stdout is not None
    while True:
        raw = await proc.stdout.readline()
        if not raw:
            break
        line = raw.decode(errors="replace").rstrip("\r\n")
        if line.strip():
            job.emit(line)
    return await proc.wait()


def _probe(path: Path) -> dict:
    try:
        out = subprocess_run(
            [FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(path)]
        )
        return json.loads(out) if out else {}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def subprocess_run(cmd: list[str], timeout: int = 60) -> str:
    import subprocess

    return subprocess.run(
        cmd, capture_output=True, text=True, timeout=timeout, env=_env()
    ).stdout


def _extract_cover(job: Job, mp3: Path) -> Path | None:
    """Extrae la carátula embebida a un archivo para mostrar en la UI."""
    out = job.dir / "cover.jpg"
    if out.exists():
        return out
    try:
        import subprocess

        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-i", str(mp3),
             "-map", "0:v:0", "-frames:v", "1", str(out)],
            capture_output=True, timeout=90, env=_env(),
        )
        if out.exists() and out.stat().st_size > 0:
            return out
    except Exception as exc:  # noqa: BLE001
        job.emit(f"[cover] no se pudo extraer carátula: {exc}")
    return None


def _num(value, idx: int = 0) -> int:
    """Extrae el número de un tag tipo '3/9' (idx=0 → 3, idx=1 → 9)."""
    if not value:
        return 0
    parts = str(value).split("/")
    try:
        return int(parts[idx].strip())
    except (IndexError, ValueError):
        return 0


def _probe_track(path: Path) -> dict:
    """Extrae metadata de un archivo MP3 individual."""
    data = _probe(path)
    fmt = data.get("format", {})
    tags = fmt.get("tags", {}) or {}
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    bit_rate = int(audio.get("bit_rate") or fmt.get("bit_rate") or 0)
    tk = tags.get("track") or tags.get("track_number") or ""
    disc = tags.get("disc") or tags.get("disc_number") or ""
    return {
        "filename": path.name,
        "size": path.stat().st_size,
        "title": tags.get("title", path.stem),
        "artist": tags.get("artist", ""),
        "album": tags.get("album", ""),
        "duration": fmt.get("duration", ""),
        "bitrate": bit_rate,
        "codec": audio.get("codec_name", ""),
        "track": tk,
        "track_number": _num(tk),
        "track_total": _num(tk, 1),
        "disc_number": _num(disc) or 1,
    }


def _probe_video(path: Path) -> dict:
    """Extrae metadata básica de un archivo de video."""
    data = _probe(path)
    fmt = data.get("format", {})
    tags = fmt.get("tags", {}) or {}
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    return {
        "filename": path.name,
        "size": path.stat().st_size,
        "title": tags.get("title", path.stem),
        "artist": tags.get("artist") or tags.get("uploader") or "",
        "album": "",
        "duration": fmt.get("duration", ""),
        "bitrate": int(fmt.get("bit_rate") or video.get("bit_rate") or 0),
        "codec": video.get("codec_name", ""),
        "audio_codec": audio.get("codec_name", ""),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "ext": path.suffix.lower().lstrip("."),
        "mode": "video",
    }


def _finalize_video(job: Job) -> None:
    files = [
        p for p in job.dir.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS and not p.name.startswith("_")
    ]
    if not files:
        raise RuntimeError("No se encontró ningún video generado.")
    video = max(files, key=lambda p: p.stat().st_size)
    job.path = video
    info = _probe_video(video)
    info["files"] = [dict(info)]
    info["count"] = 1
    job.meta = info
    res = f"{info['width']}x{info['height']}" if info["width"] else "?"
    job.emit(
        f"[final] video {info['filename']} "
        f"({round(info['size'] / 1024 / 1024, 1)} MB, {res}, {info['codec'] or '?'})"
    )


def _finalize(job: Job) -> None:
    if job.mode == "video":
        _finalize_video(job)
        return
    files = list(job.dir.glob("*.mp3"))
    if not files:
        raise RuntimeError("No se encontró ningún archivo MP3 generado.")
    tracks = [_probe_track(p) for p in files]

    # Orden por disco y número de pista (los sin número van al final, por nombre)
    def sort_key(t: dict):
        numbered = 1 if t["track_number"] > 0 else 0
        return (0 if numbered else 1, t["disc_number"], t["track_number"], t["filename"].lower())

    tracks.sort(key=sort_key)
    primary = tracks[0]
    job.path = job.dir / primary["filename"]
    jmeta = dict(primary)
    jmeta["files"] = tracks
    jmeta["count"] = len(tracks)

    # Detección de pistas faltantes (el tag 'x/total' dice cuántas debía tener el disco)
    totals = [t["track_total"] for t in tracks if t["track_total"]]
    expected = max(totals) if totals else 0
    if expected > len(tracks):
        present = {t["track_number"] for t in tracks}
        missing = [n for n in range(1, expected + 1) if n not in present]
        if missing:
            jmeta["expected"] = expected
            jmeta["missing"] = missing
            job.emit(f"[aviso] el disco tiene {expected} pistas; faltan {len(missing)}: {missing}")

    cbr_ok = all(319000 <= t["bitrate"] <= 321000 for t in tracks)
    if len(tracks) > 1:
        job.emit(f"[final] {len(tracks)} tracks generados")
    for t in tracks:
        label = f"{t['track_number']:02d}" if t["track_number"] else "--"
        job.emit(f"[final] · {label}. {t['filename']} ({round(t['size']/1024/1024, 1)} MB, {t['bitrate']} bps, {round(float(t['duration'] or 0)/60, 2)} min)")
    job.emit(f"[final] codec={jmeta['codec']} bitrate={jmeta['bitrate']} CBR320={'OK' if cbr_ok else 'mixto'}")
    cover = _extract_cover(job, job.path)
    if cover:
        jmeta["cover"] = True
        job.emit("[final] carátula embebida OK")
    job.meta = jmeta


def _zip_name(job: Job) -> str:
    """Nombre sugerido del ZIP, basado en artist/album del primer track."""
    t = (job.meta.get("files") or [{}])[0]
    artist = t.get("artist") or "descarga"
    album = t.get("album") or "tracks"
    base = f"{artist} - {album}".strip()
    base = re.sub(r'[\\/:*?"<>|,]', "_", base).strip()
    return (base or "descarga-studio") + ".zip"


def _build_zip(job: Job) -> Path:
    """Empaqueta todos los mp3 del job en /_tracks.zip (ZIP_STORED, rápido)."""
    zf = job.dir / "_tracks.zip"
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_STORED) as z:
        for t in job.meta.get("files", []):
            p = job.dir / t["filename"]
            if p.exists():
                z.write(p, t["filename"])
    job.emit(f"[zip] paquete listo: {round(zf.stat().st_size/1024/1024, 1)} MB")
    return zf


def _find_spotdl_file(job: Job) -> None:
    files = sorted(job.dir.glob("*.mp3"), key=lambda p: p.stat().st_size, reverse=True)
    if files:
        job.path = files[0]


async def run_job(job: Job) -> None:
    JOBS[job.id] = job
    job.set_state("running")
    async with _SEM:
        try:
            if job.mode == "video" and job.source == "spotify":
                raise RuntimeError("El modo VIDEO solo está disponible para YouTube.")
            if job.source == "spotify":
                await _run_spotify(job)
            else:
                await _run_ytdlp(job)
            job.set_state("running")
            _finalize(job)
            job.set_state("done")
            job.emit("[ok] Descarga lista. Pulsa GUARDAR ARCHIVO.")
        except asyncio.CancelledError:
            job.emit("[cancelado]")
            job.set_state("error")
        except Exception as exc:  # noqa: BLE001
            job.error = str(exc)
            job.emit(f"[error] {exc}")
            job.set_state("error")


def _video_format(quality: str) -> str:
    if quality == "max":
        return "bestvideo+bestaudio/best"
    h = int(quality)
    return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"


async def _run_ytdlp(job: Job) -> None:
    query = job.text if URL_RE.match(job.text) else f"ytsearch1:{job.text}"
    out_pattern = "%(artist,uploader)s - %(title)s.%(ext)s"
    common = [
        YTDLP,
        "--ignore-config",
        "--no-warnings",
        "--no-playlist",
        "-o", out_pattern,
        "--no-mtime",
    ]
    if job.mode == "video":
        fmt = _video_format(job.quality)
        cmd = common + [
            "-f", fmt,
            "--merge-output-format", "mp4",
            query,
        ]
        job.emit(f"[video] calidad={job.quality} formato={fmt}")
    else:
        cmd = common + [
            "-x",
            "--audio-format", "mp3",
            "--audio-quality", "320K",
            "--add-metadata",
            "--embed-thumbnail",
            query,
        ]
    job.emit(f"[youtube] búsqueda: {query}")
    rc = await _stream_cmd(job, cmd, job.dir)
    if rc != 0:
        raise RuntimeError(f"yt-dlp terminó con código {rc}")


async def _run_spotify(job: Job) -> None:
    out_tpl = f"{job.dir}/{{artists}} - {{title}}.{{output-ext}}"
    cmd = [
        SPOTDL,
        "download",
        job.text,
        "--format", "mp3",
        "--bitrate", f"{MP3_QUALITY}k",
        "--output", out_tpl,
        "--overwrite", "skip",
        "--no-cache",
        "--print-errors",
        "--log-level", "INFO",
    ]
    job.emit("[spotify] resolviendo en Spotify y buscando audio (fuente: YouTube)")
    rc = await _stream_cmd(job, cmd, job.dir)
    _find_spotdl_file(job)
    if rc != 0 and job.path is None:
        raise RuntimeError(f"spotdl terminó con código {rc}")


def cleanup_old() -> None:
    """Limpia jobs y carpetas temporales viejos. Verificar en cada arranque."""
    now = time.time()
    for jid in list(JOBS):
        j = JOBS[jid]
        if now - j.created > TTL_SECONDS:
            JOBS.pop(jid, None)
            _rmtree(j.dir)
    if TMP_ROOT.exists():
        for d in TMP_ROOT.iterdir():
            if d.is_dir() and now - d.stat().st_mtime > TTL_SECONDS:
                _rmtree(d)


def _rmtree(path: Path) -> None:
    import shutil

    shutil.rmtree(path, ignore_errors=True)


async def cleanup_loop() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            cleanup_old()
        except Exception:  # noqa: BLE001
            pass