# PLAN — descarga-studio

Herramienta web propia para descargar audio en el estudio, sin anuncios ni páginas llenas de ads.

- **Autor del encargo**: dandi (usuario del estudio)
- **Fecha**: 2026-09-11
- **Estado**: plan aprobado, en implementación
- **Doc de avances**: ver `AVANCES.md`

---

## Objetivo

Una herramienta web autocontenida, servida desde el computador del estudio, con interfaz
estilo cyberpunk (identidad de los proyectos Vizcoso) que permita:

1. Descargar audio desde **YouTube** y **Spotify**.
2. Si en lugar de un enlace se escribe un **término de búsqueda**, poder elegir si se
   busca en **YouTube** o en **Spotify**.
3. Todo el audio descargado en formato **MP3 CBR 320 kbps**, con metadata y carátula embebidas.
4. Que la descarga termine en el computador que visita la página, con el **diálogo nativo
   "Guardar como"** del navegador (elección de carpeta en local).

## Requisitos fijados por el usuario

| # | Requisito | Decisión de diseño |
|---|---|---|
| R1 | Audio de YouTube | `yt-dlp` + ffmpeg, single items |
| R2 | Audio de Spotify | `spotdl` v4.5.x (match de audio en YouTube + metadata/portada de Spotify, API pública, sin premium) |
| R3 | Búsqueda libre con fuente a elección | Si el input no es URL → toggle **YOUTUBE / SPOTIFY** en la UI. YouTube usa `ytsearch1:`, Spotify acepta texto plano de búsqueda |
| R4 | MP3 CBR 320 kbps SIEMPRE | `yt-dlp -x --audio-format mp3 --audio-quality 0` y `spotdl --format mp3 --bitrate 320k`. Ambos traducen a `-b:a 320k` en ffmpeg (CBR). Sin selector de formato |
| R5 | Diálogo nativo "Guardar como" en la PC visitante | HTTPS con certs de mkcert (CA ya instalada y confiable). Frontend usa `showSaveFilePicker()` + WritableStream. Fallback a `<a download>` si el navegador no lo soporta |
| R6 | Interfaz cyberpunk estilo Vizcoso | Tema `#0a0a0f`, neón cian/magenta/ámbar, DigitalRain en canvas, glitch, scanlines, VT323/Rajdhani, sonidos Web Audio |
| R7 | Proyecto en `~/Proyectos/descarga-studio`, puerto 8765 | — |

## Alcance (MVP)

- **Items individuales**: un video de YouTube, un track/álbum/track de Spotify, o una
  búsqueda en una de las dos fuentes (mejor match).
- **Fuera de alcance por ahora**: playlists/álbumes completos como envío multi-archivo o ZIP
  (fase futura), descarga de video/SFV, flac/wav/opus (formato único MP3 320k CBR).

## Stack

| Capa | Tecnología | Justificación |
|---|---|---|
| Backend | Python 3.14 + FastAPI + uvicorn (en `.venv` del proyecto) | Orquesta yt-dlp/spotdl/ffmpeg, sirve UI, hace streaming de archivos |
| Descarga YouTube | `yt-dlp` (paquete pacman, siempre actualizado) + ffmpeg (ya instalado) | Estándar de facto para YouTube |
| Descarga Spotify | `spotdl` (pip en el venv) | Única vía legal sin premium: audio de YouTube + metadata de Spotify |
| Runtime JS opcional | `deno` (pacman) | Recomendado por spotDL para videos "made for kids" y ciertos descargables de yt-dlp |
| Frontend | `index.html` + `style.css` + `app.js` (estático servido por FastAPI) | Adapta el kit de efectos del proyecto `vizcoso` (docs/REUSE.md), sin build toolchain |
| TLS | mkcert (CA raíz ya confiable) | El diálogo nativo de guardado (`showSaveFilePicker`) exige contexto seguro (HTTPS o localhost); con HTTPS vale en toda la red |
| Puerto | `8765` HTTPS | Libre (8000 ocupado por otro servicio) |

## Arquitectura / Flujo

```
[Dispositivo cualquiera de la LAN]
   │  https://<ip-local>:8765
   ▼
[FastAPI :8765 TLS]
   ├── GET  /                      → index.html dashboard cyberpunk
   ├── GET  /static/*              → css/js
   ├── POST /api/download          {texto, fuente} → crea job {id} y lanza worker async
   ├── GET  /api/jobs/{id}/events  → SSE: líneas de log de progreso en vivo
   ├── GET  /api/jobs/{id}/file    → stream del MP3 terminado (attachment)
   └── GET  /api/jobs/{id}/meta    → info final (título, bytes, artista, thumb)
   │
   ├── detecta tipo: URL spotify / URL youtube / texto de búsqueda (+ fuente)
   ├── YouTube:  yt-dlp -x --audio-format mp3 --audio-quality 0 --add-metadata --embed-thumbnail
   ├── Spotify:  spotdl "<query>" --format mp3 --bitrate 320k --output <tmp>
   └── temp dir por job: /tmp/descarga-studio/{id}/ con auto-limpieza (30 min)
```

### Detección de entrada
1. Regex de URL:
   - `open.spotify.com/...` → tratarlo directo con Spotify (fuente forzada).
   - `youtube.com|youtu.be|music.youtube.com` (con path de video/`shorts`) → YouTube directo.
   - Otra URL (p.ej. enlace corto) → se intenta con yt-dlp genérico.
2. Si NO es URL → es término de búsqueda; se usa la fuente elegida en el toggle:
   - **YouTube**: `ytsearch1:<texto>` con yt-dlp (mejor match).
   - **Spotify**: query de texto plano a spotDL (`spotdl "<texto>"`), que resuelve el mejor match.

### Guardado en el dispositivo visitante
- Botón **GUARDAR ARCHIVO** en la UI dispara `showSaveFilePicker({suggestedName, types})`.
- El navegador **stremea** `GET /api/jobs/{id}/file` → `response.body` → `WritableStream` del
  file handle (sin cargar todo en RAM, correcto para archivos grandes).
- Fallback: si no existe `showSaveFilePicker` (Firefox/condiciones no seguras) se usa
  `<a download>` (guarda en Descargas).

### Progreso en vivo
- El worker captura stdout/stderr de yt-dlp y spotdl (progreso `[download]`, `[ExtractAudio]`, etc.)
  y lo publica por cola; el endpoint SSE reenvía cada línea al cliente, que la pinta como
  log de terminal.

## Estructura de archivos

```
~/Proyectos/descarga-studio/
├── PLAN.md          # este documento
├── AVANCES.md       # registro de avances y resultados (se actualiza en cada paso)
├── RED.md           # cómo instalar la CA mkcert en los otros computadores
├── server.py        # FastAPI: rutas, jobs, SSE, streaming
├── downloads.py     # lógica de detección y descarga (yt-dlp / spotdl)
├── start.sh         # venv + certs + lanza uvicorn; imprime URLs
├── certs/
│   ├── hacer.sh     # regenera certs mkcert (localhost + 127.0.0.1 + IP actual)
│   ├── cert.pem
│   └── key.pem
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js
└── .venv/           # venv de python (no versionado)
```

## Pasos de implementación

1. Documentar plan (este archivo) ✔
2. Instalar dependencias de sistema: `sudo pacman -S yt-dlp deno`
3. Crear venv e instalar `fastapi uvicorn spotdl` (spotdl trae su yt-dlp/ffmpeg-python)
4. Generar certs mkcert (script `certs/hacer.sh`)
5. Backend FastAPI (`server.py`, `downloads.py`)
6. Frontend (`static/index.html`, `style.css`, `app.js`) — estética Vizcoso
7. `start.sh`
8. Pruebas end-to-end en localhost:
   - URL de YouTube → MP3 320 CBR con metadata (verificar con `ffprobe` y `file`)
   - Búsqueda en YouTube
   - Búsqueda en Spotify y URL de Spotify
   - Verificación de que el MP3 es CBR 320k (`ffprobe -show_streams`)
   - Prueba del diálogo de guardado
9. Completar `AVANCES.md` y `RED.md`

## Verificación y criterios de aceptación

- [ ] `file salida.mp3` indica "MPEG audio layer 3, 320 kbps, ... "(CBR).
- [ ] `ffprobe` → `bit_rate=320000`, tag `encoder` con libmp3lame; metadata (title/artist/album) y cover presentes.
- [ ] Búsqueda en YouTube devuelve el mejor match sin URL.
- [ ] Búsqueda en Spotify devuelve el mejor match con metadata/portada de Spotify.
- [ ] URL directa de Spotify/YouTube funciona sin tocar el toggle.
- [ ] Progreso en vivo visible en la UI.
- [ ] Dialogo "Guardar como" funciona desde localhost (HTTPS), y desde otro dispositivo de la LAN con la CA instalada.

## Límites conocidos (comunicados al usuario)

- Spotify descarga audio de YouTube (128 kbps pico) con metadata de Spotify: es la única
  vía legal sin cuenta premium. SPOTDL API pública (SpotipyFree) desde v4.5.0.
- Algunos videos de YouTube requieren un runtime JS (Deno) para descargarse.
- Formato único: MP3 320k CBR.
- MVP de items individuales (sin playlists como multi-archivo).
- Uso personal/estudio. Responsabilidad legal de descargas es del usuario.