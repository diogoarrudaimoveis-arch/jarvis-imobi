#!/bin/sh
# Copia SO codigo de /projeto (somente leitura) para /work e atualiza o indice.
# Segredos e pastas com dados de cliente ficam de fora (e tambem mascarados no compose).
set -e
# CODEGRAPH_EXCLUIR: padrões extras separados por espaço (ex.: "config_local.py dados-clientes/")
EXTRA=""
for padrao in ${CODEGRAPH_EXCLUIR:-}; do EXTRA="$EXTRA --exclude=$padrao"; done
rsync -a --delete --prune-empty-dirs \
  --filter='P .codegraph/' \
  --exclude='.env' --exclude='.env.*' --exclude='*.env' \
  --exclude='*token*' --exclude='*credencia*' --exclude='*secret*' --exclude='*senha*' \
  --exclude='__pycache__/' $EXTRA \
  --exclude='node_modules/' --exclude='venv/' --exclude='.venv/' --exclude='site-packages/' \
  --exclude='entregas/' --exclude='caixa-de-entrada/' --exclude='juridico-e-documentacao/' \
  --exclude='.git/' --exclude='.claude/' --exclude='.codegraph/' \
  --include='*/' \
  --include='*.py' --include='*.ts' --include='*.tsx' --include='*.js' --include='*.jsx' \
  --include='*.mjs' --include='*.cjs' \
  --exclude='*' \
  /projeto/ /work/
# Segundo projeto: codigo de voz do Jarvis (C:/jarvis/voz, somente leitura) -> /work/jarvis/voz
if [ -d /projeto-jarvis-voz ]; then
  mkdir -p /work/jarvis/voz
  rsync -a --delete --prune-empty-dirs     --exclude='vozes/' --exclude='assets/' --exclude='__pycache__/' --exclude='.env' --exclude='.env.*'     --include='*/' --include='*.py' --include='*.ts' --include='*.js' --exclude='*'     /projeto-jarvis-voz/ /work/jarvis/voz/
fi
if [ -d /work/.codegraph ]; then
  codegraph sync /work
else
  codegraph init -y --local-only /work
fi
node /opt/mapa/gerar-mapa.js || echo "[mapa] falhou"
date -Iseconds > /tmp/ultima-sincronizacao
