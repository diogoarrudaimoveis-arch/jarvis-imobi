FROM node:22-bookworm-slim
ENV CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_DAEMON=1 NODE_NO_WARNINGS=1
RUN apt-get update && apt-get install -y --no-install-recommends rsync ca-certificates && rm -rf /var/lib/apt/lists/* \
 && npm i -g @colbymchenry/codegraph@1.6.7 \
 && mkdir -p /opt/mapa && cd /opt/mapa && npm i --no-save vis-network@9.1.9 \
 && npm cache clean --force \
 && mkdir -p /work /mapa && chown node:node /work /mapa
COPY --chmod=755 sincronizar.sh entrypoint.sh /usr/local/bin/
COPY gerar-mapa.js /opt/mapa/gerar-mapa.js
USER node
WORKDIR /work
HEALTHCHECK --interval=120s --timeout=60s --start-period=900s --retries=3 \
  CMD test -f /tmp/ultima-sincronizacao && codegraph status /work --json > /dev/null || exit 1
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
