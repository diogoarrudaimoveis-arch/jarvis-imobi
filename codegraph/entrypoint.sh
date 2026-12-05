#!/bin/sh
# Indexa na subida e depois a cada CODEGRAPH_INTERVALO segundos (padrao 1800 = 30 min), com prioridade baixa.
INTERVALO="${CODEGRAPH_INTERVALO:-1800}"
while true; do
  nice -n 15 /usr/local/bin/sincronizar.sh || echo "[codegraph] falha na sincronizacao $(date -Iseconds)"
  sleep "$INTERVALO"
done
