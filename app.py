"""Servidor de descargas de audio para PixelPlayer.

Solo descarga desde los sitios de ALLOWED_HOSTS (por defecto archive.org y jamendo.com).
Usa yt-dlp + ffmpeg y devuelve un mp3 con etiquetas y carátula.
"""
import asyncio, hmac, os, re, shutil, tempfile, time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

import guard

API_KEY = os.getenv("API_KEY", "")
ORIGIN = os.getenv("ALLOWED_ORIGIN", "*")          # pon aquí la dirección de tu sitio en Netlify
MAX_MB = int(os.getenv("MAX_MB", "60"))
TIMEOUT = int(os.getenv("TIMEOUT", "180"))
RATE = int(os.getenv("RATE_PER_MIN", "6"))

if len(API_KEY) < 16:
    raise SystemExit("Define API_KEY (mínimo 16 caracteres) en las variables de entorno.")

app = FastAPI(title="PixelPlayer · descargas de audio", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ORIGIN],
    allow_methods=["GET", "POST"],
    allow_headers=["content-type", "x-api-key"],
    expose_headers=["content-disposition"],
)
slots = asyncio.Semaphore(2)
hits: dict[str, deque] = defaultdict(deque)


class Req(BaseModel):
    url: str


def auth(key: str | None, request: Request):
    if not key or not hmac.compare_digest(key, API_KEY):
        raise HTTPException(401, "Clave incorrecta")
    ip = request.client.host if request.client else "?"
    q, now = hits[ip], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE:
        raise HTTPException(429, "Demasiadas descargas seguidas, espera un minuto")
    q.append(now)


def safe_name(name: str, ext: str) -> str:
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", Path(name).stem).strip()[:120] or "cancion"
    return base + ext


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/allowed")
def allowed(x_api_key: str | None = Header(None), request: Request = None):
    auth(x_api_key, request)
    return {"hosts": guard.ALLOWED, "max_mb": MAX_MB}


async def direct(url: str, tmp: Path) -> Path:
    """Archivo de audio directo (revisa cada redirección contra la lista de permitidos)."""
    limit = MAX_MB * 1024 * 1024
    async with httpx.AsyncClient(follow_redirects=False, timeout=30) as c:
        for _ in range(4):
            async with c.stream("GET", url) as r:
                if r.is_redirect:
                    url = guard.check_url(str(r.next_request.url))
                    continue
                if r.status_code != 200:
                    raise HTTPException(502, f"El sitio respondió {r.status_code}")
                ctype = r.headers.get("content-type", "")
                if not (ctype.startswith("audio/") or ctype == "application/octet-stream"):
                    raise HTTPException(415, "El enlace no es un archivo de audio")
                out = tmp / safe_name(unquote(Path(urlparse(url).path).name), Path(urlparse(url).path).suffix or ".mp3")
                size = 0
                with open(out, "wb") as f:
                    async for chunk in r.aiter_bytes(65536):
                        size += len(chunk)
                        if size > limit:
                            raise HTTPException(413, f"Supera el máximo de {MAX_MB} MB")
                        f.write(chunk)
                return out
    raise HTTPException(502, "Demasiadas redirecciones")


async def with_ytdlp(url: str, tmp: Path) -> Path:
    cmd = [
        "yt-dlp", "--no-playlist", "--no-warnings", "--restrict-filenames", "--js-runtimes", "node",
        "--extractor-args", "youtube:player_client=tv,web_safari",
        "--max-filesize", f"{MAX_MB}M",
        "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "--embed-metadata", "--embed-thumbnail", "--convert-thumbnails", "jpg",
        "-o", str(tmp / "%(title).120B.%(ext)s"), "--", url,
    ]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        _, err = await asyncio.wait_for(proc.communicate(), TIMEOUT)
    except asyncio.TimeoutError:
        proc.kill()
        raise HTTPException(504, "Tardó demasiado")
    files = sorted(tmp.glob("*.mp3"), key=lambda p: p.stat().st_size, reverse=True)
    if proc.returncode != 0 or not files:
        # Conserva una pista útil del extractor para diagnosticar el fallo en Render.
        detail = err.decode("utf-8", errors="replace").strip().splitlines()
        detail = next((line for line in reversed(detail) if "ERROR:" in line), detail[-1] if detail else "yt-dlp terminó sin generar un MP3")
        detail = re.sub(r"(?i)(cookie|authorization|token|key)=\S+", r"\1=[oculto]", detail)[:350]
        raise HTTPException(422, f"No se pudo obtener el audio: {detail}")
    return files[0]


@app.post("/fetch")
async def fetch(body: Req, request: Request, x_api_key: str | None = Header(None)):
    auth(x_api_key, request)
    try:
        url = guard.check_url(body.url)
    except ValueError as e:
        raise HTTPException(400, str(e))
    tmp = Path(tempfile.mkdtemp(prefix="pp_"))
    try:
        async with slots:
            path = await (direct(url, tmp) if guard.is_direct_audio(url) else with_ytdlp(url, tmp))
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    mime = "audio/mpeg" if path.suffix == ".mp3" else "application/octet-stream"
    return FileResponse(path, media_type=mime, filename=path.name,
                        background=BackgroundTask(shutil.rmtree, tmp, True))
