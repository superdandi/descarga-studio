# AVANCES — descarga-studio

Registro exhaustivo de avances, decisiones y resultados de la implementación.

- **Inicio**: 2026-09-11
- **Estado final de la implementación**: ✔ COMPLETADA (pendiente revisión del usuario)

---

## Estado general

| Paso | Estado | Fecha |
|---|---|---|
| 1. Plan documentado (PLAN.md) | ✔ | 2026-09-11 |
| 2. Dependencias instaladas (deno + venv) | ✔ | 2026-09-11 |
| 3. Certificados mkcert + CA en trust store | ✔ | 2026-09-11 |
| 4. Backend FastAPI (server.py + downloads.py) | ✔ | 2026-09-11 |
| 5. Frontend cyberpunk (static/) | ✔ | 2026-09-11 |
| 6. start.sh y certs/hacer.sh | ✔ | 2026-09-11 |
| 7. Pruebas end-to-end | ✔ | 2026-09-11 |
| 8. RED.md completado | ✔ | 2026-09-11 |

---

## Bitácora

### 2026-09-11 — Plan y estructura

- Creado `~/Proyectos/descarga-studio/` con `certs/` y `static/`.
- `PLAN.md` con el plan completo aprobado: requisitos R1–R7, arquitectura, flujo de
  detección URL/búsqueda, estructura, criterios de aceptación y límites.
- Formato fijo **MP3 CBR 320 kbps**; búsqueda con toggle **YOUTUBE / SPOTIFY**.

### 2026-09-11 — Instalación de dependencias (a nivel de usuario, sin sudo)

- **deno** → instalado en `~/.deno/bin` (script oficial). Recomendado por spotDL y yt-dlp
  para videos "made for kids".
- **venv** → `.venv` del proyecto, Python 3.14.6.
- Paquetes pip: `spotdl 4.5.2`, `yt-dlp 2026.08.19`, `fastapi 0.103.2`, `uvicorn 0.23.2`.
- Verificado: `spotdl --format mp3 --bitrate 320k` soportados; ffmpeg/ffprobe v8.1.2 en `/usr/bin`.

### 2026-09-11 — Certificados mkcert (HTTPS)

- IP LAN detectada: **192.168.1.94** (wlan0).
- `certs/hacer.sh` genera certs para `localhost`, `127.0.0.1`, `::1` e IP LAN.
- Hallazgo: existía una CA mkcert vieja de `root@LOC06`; la CA actual de `dandi@LOC06` no
  estaba en el trust store. Instalada con `sudo env CAROOT=… mkcert -install`
  → `mkcert_development_CA_299414664938575729927476292841258736603.crt`.
- Certificado verificado: `openssl verify` → `cert.pem: OK`. Vigente hasta dic-2028.
- `start.sh` regenera el cert automáticamente si cambia la IP LAN.

### 2026-09-11 — Backend (server.py + downloads.py)

- **server.py**: FastAPI con lifespan de limpieza; `POST /api/download`, SSE
  `GET /api/jobs/{id}/events`, `GET /api/jobs/{id}`, `/meta`, `/cover`, `/file`, `/api/health`.
  Token opcional `DS_TOKEN` (header `x-ds-token`; SSE también acepta `?token=`).
- **downloads.py**:
  - Detección de fuente: regex de URL (Spotify/YouTube) vs término de búsqueda.
  - YouTube: `yt-dlp -x --audio-format mp3 --audio-quality 320K --add-metadata --embed-thumbnail`.
  - Spotify: `spotdl download … --format mp3 --bitrate 320k --output "<dir>/{artists} - {title}.{output-ext}"`.
  - `_finalize`: ffprobe (bitrate/CBR, tags), extrae carátula a `cover.jpg`, informa CBR.
  - Semáforo de 3 descargas concurrentes; temp en `/tmp/descarga-studio/{id}`; TTL 45 min.
- **Bug encontrado y corregido en prueba**: `--audio-quality 0` produce VBR (~139 kbps),
  NO CBR 320. Se cambió a `--audio-quality 320K` (ffmpeg `-b:a 320k` = CBR 320) → verificado.
- **Bug corregido**: la carátula extraída quedaba como `_cover.jpg` pero la ruta `/cover`
  buscaba `cover.jpg`. Unificado a `cover.jpg`.
- **Ajuste**: el check de CBR tolera `319000–321000` (spotdl emite 320198 ≈ 320k).

### 2026-09-11 — Frontend (static/index.html + style.css + app.js)

- Estética Vizcoso: fondo #0a0a0f, neón cian/magenta/ámbar, **DigitalRain en canvas**,
  glitch del título, scanlines, viñeta, tipografías VT323/Rajdhani/Exo 2, sonidos Web Audio.
- Flujo: input URL-or-búsqueda → toggle YOUTUBE/SPOTIFY (visible solo en búsqueda,
  autobloqueado al pegar un enlace) → botón DESCARGAR → consola de progreso en vivo (SSE)
  → tarjeta de resultado (carátula/título/artista/álbum/formato/tamaño) → **GUARDAR ARCHIVO**
  con `showSaveFilePicker()` + streaming a WritableStream (progreso de transferencia).
  Fallback a `<a download>` si el navegador no soporta el diálogo nativo.
- Validación sintáctica: `py_compile` + `node --check` OK.

### 2026-09-11 — Pruebas end-to-end (servidor corriendo, https://localhost:8765)

| Prueba | Entrada | Resultado |
|---|---|---|
| URL de YouTube | `https://youtu…jNQXAC9IVRw` («Me at the zoo») | ✔ done · 19s · MP3 CBR **320000** · tags (title/artist) · cover PNG embebida · `file`: "layer III, 320 kbps, 48 kHz, Stereo" |
| Búsqueda YouTube | `daft punk - one more time` (fuente youtube) | ✔ done · «Daft Punk - One More Time (Official Video)» · 321s · 320k · cover |
| URL de Spotify | `open.spotify.com/track/4uLU6hMC…` | ✔ done · «Never Gonna Give You Up» · álbum «Whenever You Need Somebody» (metadata Spotify) · 320k CBR=OK · cover · 8,6 MB |
| Búsqueda Spotify | `queen bohemian rhapsody` (fuente spotify) | ✔ done · «Bohemian Rhapsody» · álbum «A Night At The Opera» · 320k CBR=OK · cover · 14,1 MB |
| Endpoint `/file` | job Spotify | ✔ 200 · `audio/mpeg` · `filename*="Queen - Bohemian Rhapsody.mp3"` · length exacto |
| Endpoint `/cover` | job Spotify | ✔ 200 · `image/jpeg` · JPEG 640×640 |
| Endpoint `/events` (SSE) | job previo | ✔ stream de eventos JSON (log + state + meta final) |
| `curl` sintaxis | .venv | ✔ importa y responde `/api/health` |

**Nota observada**: spotDL acarrea su barra de progreso (`rich`, con `\r`); cada refresco
aparece como línea en la consola (efecto terminal). La fase "Getting audio meta" escanea
varios candidatos de YouTube y puede tardar varios minutos antes de convertir.

### 2026-09-11 — Documentación

- `RED.md`: guía para confiar la CA mkcert en los otros computadores (GNU/Linux, Arch,
  macOS, Windows, Android, iOS) + notas de IP cambiante.

---

### 2026-09-11 — FIX: álbumes/playlists (multi-archivo)

**Bug reportado por el usuario (desde su dispositivo LAN 192.168.1.85):** pegó un enlace
de álbum de Spotify; el log mostró cómo se descargó **cada track**, pero el botón
"GUARDAR ARCHIVO" solo descargó **el último** de ellos.

**Diagnóstico:** el backend solo exponía UN archivo por job (`_find_spotdl_file` elegía el
MP3 más grande; `/file` devolvía `job.path`). El álbum probado tenía **8 tracks**
(«riorio — chao te amo») y solo se servía el mayor.

**Corrección (implementada y probada):**
- `downloads._finalize` ahora recopila **todos** los `*.mp3` del job → `meta.files[]`
  (nombre, tamaño, título, artista, álbum, duración, bitrate) + `meta.count`; log con un
  listado por track.
- Endpoint `GET /api/jobs/{id}/zip` → empaqueta todos los tracks en `_tracks.zip`
  (`ZIP_STORED`) y lo sirve como `application/zip` con nombre `<artista> - <álbum>.zip`.
- `GET /api/jobs/{id}/file?name=<track>` → permite descargar un track individual; nombre
  saneado con `Path(name).name` (bloquea path traversal).
- Frontend (`app.js` + `index.html` + `style.css`): en modo multi-archivo la UI muestra
  la tarjeta «TRACKS ENCONTRADOS» con cada track (nº, título, artista, tamaño, botón
  GUARDAR) y el botón principal pasa a **«🗜 DESCARGAR TODO (.ZIP)»** (diálogo nativo +
  progreso; fallback `<a download>`). En modo monoproducto el comportamiento anterior
  queda igual.

**Prueba (TestClient con los archivos reales del álbum riorio):**
- `COUNT: 8` ✓ · `/file` (track individual) → `200 audio/mpeg` ✓
- `/zip` → `200 application/zip` con los **8 miembros** ✓
- path traversal (`name=../../etc/passwd`) → `404` ✓

**Registro en el log del servidor durante la sesión del usuario (192.168.1.85):**
4 descargas (2 de YouTube + Umberto Tozzi + el álbum riorio); la llamada
`GET /api/jobs/3aef94777914/file` quedó registrada como el evento del bug (solo
entregaba el último track).

### 2026-09-11 — Red y puerto

- `ufw`: añadida `8765/tcp ALLOW 192.168.1.0/24 # descarga-studio`; servidor escuchando en
  `0.0.0.0:8765`. El acceso del usuario desde `https://192.168.1.85:8765` quedó
  registrado en el log, confirmando accesibilidad LAN.

---

## Pendiente para la revisión del usuario

- **Re-pegar el enlace del álbum** en la UI: ahora listará TODOS los tracks y ofrecerá
  «DESCARGAR TODO (.ZIP)» + botones individuales. (El job anterior quedó en memoria con
  el código viejo; para ese álbum hay que lanzar la descarga de nuevo.)
- Probar el diálogo nativo "Guardar como" desde el dispositivo LAN (requiere CA instalada).
- Decidir si dejar el servicio autónomo (pm2/systemd) en vez de `./start.sh`.
- Fase futura posible: «rescatador» de descargas ya bajadas antes de un reinicio del servidor.
### 2026-09-11 — Bug: orden de tracks y pista faltante

**Reporte:** «el primer track no aparece, el último aparece primero».

**Causa raíz (2):**
1. `_finalize` ordenaba los MP3 **por tamaño desc** (el track más largo, el 9
   «Acabose», salía primero; el 1 «Cuán difícil» quedaba cuarto) → se ha cambiado el
   orden a **disco + número de pista** (tag `track`/`disc` de ID3), con fallback a nombre
   para los que no traen número.
2. El álbum **chao te amo** (riorio) tiene **9 pistas** y solo bajaron **8**: falta la
   **06 «Quiero»** (riorio / Me Olvidaste Todo Bien), a la que spotDL no encontró match en
   YouTube y la omitió silenciosamente (limitación del proveedor de audio, no un bug).

**Cambios:**
- `_probe_track`: extrae `track`, `track_number`, `track_total`, `disc_number`.
- `_finalize`: orden por `(trae_número, disc, track, nombre)`; detecta pistas faltantes
  comparando `x/total` contra las presentes y emite `[aviso]` + `meta.missing[]`/`expected`.
- `app.js` (`renderTracklist`): muestra el **número de pista real** y aviso
  «8/9 PISTAS · FALTAN 06» en rojo si faltan; `zipName` ya sigue el orden del disco.
- `style.css`: clase `.warn` para el contador.

**Verificación (archivos reales riorio + ffprobe):**
- Orden final: 01 Cuán difícil · 02 Ngenko · 03 Refugio · 04 Donde pueda ver las estrellas ·
  05 Latente · 07 En mi cuarto · 08 Ir y venir · 09 Acabose ✓
- `missing: [6]`, `expected: 9` ✓ · carátula embebida OK ✓
- Pista 6 identificada vía `FreeSpotify` (`com.metinza`... álbum `0uSvb14i7E4w49IzTAAF8r`).

> Nota: la pista 6 se puede lograr de forma externa (buscar «Quiero riorio Me Olvidaste
> Todo Bien» en YouTube desde la propia app), dado que spotDL no la puede bajar del
> álbum. Opcional futuro: `--use-youtube-music` como fuente secundaria.

### 2026-09-25 — Servicio persistente (systemd --user) + datos fuera de /tmp

**Problema:** el servicio moría y /tmp (tmpfs) se limpiaba → se perdían jobs y log.

**Solución:**
- **`~/.config/systemd/user/descarga-studio.service`**: unit systemd-user con
  `Restart=always`, `ExecStartPre=certs/chequear.sh` (regenera certs si falta la IP LAN
  en el SAN) y log persistente en `~/.local/state/descarga-studio/server.log`. `enable`
  + **Linger=yes** → arranca al boot y sobrevive al logout.
- **`TMP_ROOT`** movido de `/tmp/descarga-studio` a `.data/jobs` del repo
  (downloads.py). Los álbumes/playlists ya no se pierden con la limpieza de /tmp.
- **`service.sh`** reescrito como envoltorio: `{start|stop|restart|status|logs}`.
- **`certs/chequear.sh`**: compara la IP LAN actual contra *todas* las IPs del SAN
  (antes tomaba solo la primera → regeneraba siempre).
- **`start.sh`**: guarda que avisa si el servicio ya ocupa el puerto.

**Verificado:** `active (running)`, health OK en `https://localhost:8765` y
`https://192.168.1.94:8765`.

### 2026-09-25 (2) — Multi-enlace simultáneo (A + extracción en blob)

- **UI**: `#query` pasa a `<textarea>`; se quita la vista mono-job y se agrega `#jobs` con una **tarjeta por job** (badge fuente, estado, log colapsable, resultado/guardar/tracks+ZIP por tarjeta).
- **Parser**: divide por líneas y extrae todas las URLs `https?://...` incluso dentro de texto largo pegado; líneas sin URL se tratan como búsqueda (toggle YOUTUBE/SPOTIFY). Limpia puntuación final, separa URLs pegadas y deduplica.
- **Concurrencia**: 1 `POST /api/download` por ítem; SSE por job; backend ya limita con `MAX_CONCURRENT=3`. Errores aislados por tarjeta.
- **Atajo**: `Ctrl/Cmd+Enter` envía desde el textarea.
- **Archivos**: `static/index.html`, `static/app.js`, `static/style.css`. Sin cambios de backend. Verificado: `node --check` OK, parser OK (5 casos), health OK.

### 2026-12-07 — Modo VIDEO (YouTube) con selector de calidad

**Requisito:** bajar video de YouTube con máxima resolución por defecto y selector de calidad, manteniendo la música en MP3 320 CBR fijo.

**Backend**
- `downloads.py`: `Job(text, source, mode, quality)` — `mode` ∈ `{audio, video}`, `quality` ∈
  `{max, 2160, 1440, 1080, 720, 480, 360}` (validado; default `audio`/`max`). Se expone en `/api/jobs`.
- `_video_format(q)`: `max` → `bestvideo+bestaudio/best`; resto → `bestvideo[height<=N]+bestaudio/best[height<=N]/best`
  con `--merge-output-format mp4` (FFmpeg une streams; AV1/VP9 se reencapsulan en MP4).
- `_run_ytdlp` ramifica audio (igual que antes: `-x --audio-format mp3 --audio-quality 320K` + metadata/carátula)
  vs video (sin metadata/carátula). Búsqueda libre sigue funcionando con `ytsearch1:`.
- `_finalize_video` + `_probe_video`: elige el archivo de video más grande, extrae título, canal,
  resolución (`width`/`height`), codec de video/audio, tamaño y duración; sin lógica de pistas/CBR.
  `meta.files` es una **copia** (`dict(info)`) para evitar referencia circular en el JSON.
- `run_job`: VIDEO + Spotify se rechaza con error claro en esa tarjeta.
- `server.py`: `/api/download` acepta `mode`/`quality`; `/api/jobs/{id}/file` permite
  `.mp3/.mp4/.mkv/.webm/.mov/.m4v` y sirve el `Content-Type` correcto (video/mp4, video/x-matroska, …).

**Frontend**
- `index.html`: bloque **MODO** (`♪ MÚSICA (MP3)` / `▶ VIDEO (MP4)`) y `<select id="quality">`
  (MÁXIMA, 2160p, 1440p, 1080p, 720p, 480p, 360p), oculto en modo música.
- `app.js`: `activeMode` + `refreshModeUI()`; cada POST envía `mode` y `quality` (calidad solo aplica a video).
  El badge de la tarjeta muestra `· VID` en modo video. `renderResult` en video muestra
  `CANAL` y `FORMAT = MP4 · Ancho x Alto · codec`, botón **GUARDAR VIDEO** con extensión real.
- `style.css`: `.mode-box`, `.quality-box`, `.terminal-select` con estética cyberpunk.

**Unidad systemd:** descripción actualizada a «MP3 320k / YouTube video».

**Verificación**
- Video 360p (`Me at the zoo`): `state=done`, meta `mp4 · 320x240 · av1`, 475 990 B;
  `/file` responde `200` con `content-type: video/mp4` ✓
- Audio del mismo video: `mp3 · 320000 bps` ✓ (la música no cambió)
- Spotify en modo VIDEO: `error · El modo VIDEO solo está disponible para YouTube.` ✓
- `py_compile` + `node --check` OK ✓

> Bug encontrado y corregido durante la prueba: referencia circular en `meta.files`
> rompía el JSON de `/api/jobs` (el servidor devolvía 500 y el job quedaba mudo).
