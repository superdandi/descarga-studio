#!/usr/bin/env bash
# Genera (o regenera) los certificados TLS para el servidor.
# Uso: ./certs/hacer.sh   (se llama solo desde start.sh si faltan certs o cambió la IP)
set -euo pipefail
cd "$(dirname "$0")"

LAN_IP=$(ip -4 addr show scope global 2>/dev/null | grep -oP 'inet \K[\d.]+' | head -1)

if [ -z "${LAN_IP:-}" ]; then
  LAN_IP="127.0.0.1"
fi

echo "[certs] Asegurando CA de mkcert instalada..."
# CA ya esta instalada y confiable en esta maquina (install es idempotente si no pide sudo)
mkcert -install >/dev/null 2>&1 || true

echo "[certs] Generando certificados para: localhost, 127.0.0.1, ${LAN_IP}"
mkcert -cert-file cert.pem -key-file key.pem \
  localhost 127.0.0.1 ::1 "${LAN_IP}" >/dev/null 2>&1

echo "[certs] Listo. Certificados vigentes para:"
mkcert -cert-file cert.pem -key-file key.pem \
  localhost 127.0.0.1 ::1 "${LAN_IP}" 2>&1 | grep -iE "using the local CA|accepted by" || true