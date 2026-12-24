#!/usr/bin/env bash
# Comprueba el certificado TLS y lo regenera si cambió la IP de red o falta.
# Lo invoca systemd (ExecStartPre) en cada arranque del servicio.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v mkcert >/dev/null; then
  echo "[chequear] mkcert no está instalado" >&2
  exit 1
fi

LAN_IP=$(ip -4 addr show scope global 2>/dev/null | grep -oP 'inet \K[\d.]+' | head -1 || true)
LAN_IP="${LAN_IP:-127.0.0.1}"

NEED=""
if [ ! -f cert.pem ] || [ ! -f key.pem ]; then
  NEED="faltan certificados"
fi

CERT_IPS=$(openssl x509 -in cert.pem -noout -text 2>/dev/null | grep -oP 'IP Address:\K[\d.]+' | sort -u || true)
if [ -n "${NEED}" ] || ! grep -qx "${LAN_IP}" <<< "${CERT_IPS:-}"; then
  echo "[chequear] regenerando certificados (falta la IP ${LAN_IP})…"
  ./hacer.sh
fi
echo "[chequear] certificado OK (ip ${LAN_IP})"