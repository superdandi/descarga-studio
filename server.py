"""descarga-studio — servidor web (FastAPI) + flujo de descarga.

Arranque: uvicorn server:app --host 0.0.0.0 --port 8765
         (TLS configurado en start.sh)
"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

import downloads

PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"
TOKEN = os.environ.get("DS_TOKEN", "")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    downloads.cleanup_old()
    task = asyncio.create_task(downloads.cleanup_loop())
    task.set_name("cleanup")
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="descarga-studio", version="0.1", lifespan=lifespan)
downloads.TMP_ROOT.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# El hub público (vizcoso-tools) Consulta /api/health para saber si el visitante
# está dentro de la LAN y puede usar esta herramienta. Solo se permite ese origen.
HUB_ORIGINS = {"https://superdandi.github.io", "http://localhost:3000"}


@app.middleware("http")
async def lan_health_cors(request: Request, call_next):
    origin = request.headers.get("origin", "")
    if request.url.path == "/api/health" and origin in HUB_ORIGINS:
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Private-Network": "true",
            "Vary": "Origin",
        }
        if request.method == "OPTIONS":
            headers["Access-Control-Max-Age"] = "600"
            return Response(status_code=204, headers=headers)
        response = await call_next(request)
        for key, value in headers.items():
            response.headers[key] = value
        return response
    return await call_next(request)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _check_token(x_ds_token: str | None = None) -> None:
    if TOKEN and x_ds_token != TOKEN:
        raise HTTPException(status_code=401, detail="token inválido")


@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/download")
async def api_download(request: Request, x_ds_token: str | None = Header(default=None)):
    _check_token(x_ds_token)
    body = await request.json()
    text = (body.get("text") or "").strip()
    source = (body.get("source") or "").strip()
    mode = (body.get("mode") or "audio").strip().lower()
    quality = (body.get("quality") or "max").strip().lower()
    if not text:
        raise HTTPException(status_code=400, detail="texto vacío")
    if len(text) > 2048:
        raise HTTPException(status_code=400, detail="texto demasiado largo")
    if source not in ("", "spotify", "youtube", "auto"):
        source = ""
    if mode not in ("audio", "video"):
        mode = "audio"
    if quality not in downloads.VIDEO_QUALITIES:
        quality = "max"
    job = downloads.Job(text, source, mode=mode, quality=quality)
    downloads.JOBS[job.id] = job
    asyncio.create_task(downloads.run_job(job))
    return JSONResponse({"id": job.id, "state": job.state})


@app.get("/api/jobs/{job_id}")
async def api_job(job_id: str, request: Request):
    _check_token(request.headers.get("x-ds-token"))
    job = downloads.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job no encontrado")
    return JSONResponse(job.snapshot())


@app.get("/api/jobs/{job_id}/events")
async def api_job_events(job_id: str, request: Request):
    token = request.headers.get("x-ds-token") or request.query_params.get("token")
    _check_token(token)
    job = downloads.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job no encontrado")

    async def gen():
        q: asyncio.Queue = asyncio.Queue()
        job.queues.add(q)
        yield _sse({"state": job.state, "log": job.log[-50:]})
        try:
            while True:
                if q.empty() and job.state in ("done", "error"):
                    break
                try:
                    item = await asyncio.wait_for(q.get(), timeout=20)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if item.startswith("__state__"):
                    new_state = item[len("__state__"):]
                    yield _sse({"state": new_state})
                    if new_state in ("done", "error"):
                        break
                else:
                    yield _sse({"line": item})
        finally:
            job.queues.discard(q)
        yield _sse({
            "state": job.state,
            "log": job.log[-200:],
            "meta": job.meta,
            "error": job.error,
        })

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/api/jobs/{job_id}/meta")
async def api_job_meta(job_id: str, request: Request):
    _check_token(request.headers.get("x-ds-token"))
    job = downloads.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job no encontrado")
    return JSONResponse({"state": job.state, "meta": job.meta, "error": job.error})


@app.get("/api/jobs/{job_id}/cover")
async def api_job_cover(job_id: str, request: Request):
    _check_token(request.headers.get("x-ds-token"))
    job = downloads.get_job(job_id)
    if not job or not (job.dir / "cover.jpg").exists():
        raise HTTPException(status_code=404, detail="carátula no disponible")
    return FileResponse(job.dir / "cover.jpg", media_type="image/jpeg")


@app.get("/api/jobs/{job_id}/file")
async def api_job_file(job_id: str, request: Request):
    _check_token(request.headers.get("x-ds-token"))
    job = downloads.get_job(job_id)
    if not job or job.state != "done":
        raise HTTPException(status_code=404, detail="job no encontrado o no listo")
    name = request.query_params.get("name") or job.meta.get("filename")
    if not name:
        raise HTTPException(status_code=404, detail="archivo no disponible")
    name = Path(name).name  # evita path traversal
    target = job.dir / name
    allowed = {
        p.name
        for p in job.dir.iterdir()
        if p.is_file() and p.suffix.lower() in downloads.MEDIA_EXTS
    }
    if target.name not in allowed or not target.is_file():
        raise HTTPException(status_code=404, detail="archivo no disponible")
    media_types = {
        ".mp3": "audio/mpeg",
        ".mp4": "video/mp4",
        ".mkv": "video/x-matroska",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".m4v": "video/x-m4v",
    }
    media_type = media_types.get(target.suffix.lower(), "application/octet-stream")
    return FileResponse(target, media_type=media_type, filename=name)


@app.get("/api/jobs/{job_id}/zip")
async def api_job_zip(job_id: str, request: Request):
    _check_token(request.headers.get("x-ds-token"))
    job = downloads.get_job(job_id)
    if not job or job.state != "done":
        raise HTTPException(status_code=404, detail="job no encontrado o no listo")
    if len(job.meta.get("files", [])) < 2:
        raise HTTPException(status_code=400, detail="solo hay un archivo; usa /file")
    zf = job.dir / "_tracks.zip"
    if not zf.exists():
        await asyncio.to_thread(downloads._build_zip, job)
    return FileResponse(
        zf, media_type="application/zip", filename=downloads._zip_name(job)
    )


@app.get("/api/health")
async def api_health():
    return JSONResponse(
        {
            "ok": True,
            "app": "descarga-studio",
            "jobs": {jid: j.state for jid, j in downloads.JOBS.items()},
        }
    )