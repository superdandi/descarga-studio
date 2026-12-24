#!/usr/bin/env bash
# Descarga·Studio — control del servicio (systemd --user)
# Uso: ./service.sh {start|stop|restart|status|logs}
set -euo pipefail
cd "$(dirname "$0")"

UNIT="descarga-studio"
LOG="$HOME/.local/state/descarga-studio/server.log"
PORT="${DS_PORT:-8765}"

case "${1:-status}" in
  start)
    systemctl --user start "${UNIT}.service"
    sleep 2
    if curl -sk "https://localhost:${PORT}/api/health" >/dev/null 2>&1; then
      LAN_IP=$(ip -4 addr show scope global 2>/dev/null | grep -oP 'inet \K[\d.]+' | head -1 || true)
      echo "═ DESCARGA-STUDIO ACTIVO ═"
      echo "  local : https://localhost:${PORT}"
      [ -n "${LAN_IP}" ] && echo "  red   : https://${LAN_IP}:${PORT}"
    else
      echo "[start] el servicio no respondió. Ver: ${LOG}" >&2
      exit 1
    fi
    ;;
  stop)
    systemctl --user stop "${UNIT}.service"
    echo "[stop] detenido."
    ;;
  restart)
    systemctl --user restart "${UNIT}.service"
    echo "[restart] reiniciado. Ver logs con ./service.sh logs"
    ;;
  status)
    systemctl --user status "${UNIT}.service" --no-pager
    ;;
  logs)
    tail -f "${LOG}"
    ;;
  *)
    echo "uso: $0 {start|stop|restart|status|logs}" >&2
    exit 1
    ;;
esac