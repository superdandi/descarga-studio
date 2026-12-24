#!/usr/bin/env bash
# Descarga·Studio — arranque (HTTPS + certificados mkcert)
set -euo pipefail
cd "$(dirname "$0")"

VENV=".venv/bin"
PORT="${DS_PORT:-8765}"

if ss -tln 2>/dev/null | grep -q ":${PORT} "; then
  echo "[start] el puerto ${PORT} ya está en uso (probablemente el servicio systemd)."
  echo "[start] usar: ./service.sh {status|restart|logs}"
  exit 1
fi

command -v mkcert >/dev/null || { echo "mkcert no está instalado"; exit 1; }

# 1. Certificados
if [ ! -f certs/cert.pem ] || [ ! -f certs/key.pem ]; then
  ./certs/hacer.sh
fi
# Regenerar si cambió la IP de red (el cert incluye la IP LAN)
CERT_IP=$(openssl x509 -in certs/cert.pem -noout -text | grep -oP 'IP Address:\K[\d.]+' | head -1)
LAN_IP=$(ip -4 addr show scope global 2>/dev/null | grep -oP 'inet \K[\d.]+' | head -1 || true)
if [ -n "${LAN_IP}" ] && [ "${CERT_IP:-}" != "${LAN_IP}" ]; then
  echo "[start] la IP cambió ($CERT_IP -> $LAN_IP). Regenerando certificados…"
  ./certs/hacer.sh
fi

# 2. Lanzar servidor
LAN_HOST="${LAN_IP:-127.0.0.1}"
echo "══════════════════════════════════════════════════════════"
echo "  DESCARGA.STUDIO — MP3 320k CBR · sin anuncios"
echo "  TU PC:          https://localhost:${PORT}"
echo "  RED LOCAL:      https://${LAN_HOST}:${PORT}"
echo "  (otros computadores necesitan la CA mkcert, ver RED.md)"
echo "══════════════════════════════════════════════════════════"
exec "$VENV/uvicorn" server:app --host 0.0.0.0 --port "${PORT}" \
  --ssl-certfile certs/cert.pem --ssl-keyfile certs/key.pem "$@"