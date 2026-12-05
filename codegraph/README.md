# CodeGraph (memória de código do Claude)

Container com o [CodeGraph](https://www.npmjs.com/package/@colbymchenry/codegraph) 1.6.7. A cada 30 minutos ele copia
**só o código** do projeto (sem `.env`, tokens, credenciais, entregas e documentos) para um volume interno, atualiza o
grafo de símbolos e gera o mapa visual em `mapa/index.html`. O container não tem rede.

```powershell
Copy-Item .env.exemplo .env      # ajuste PROJETO_DIR e JARVIS_VOZ_DIR
docker compose up -d --build     # fica "healthy" ~2 min depois de subir
```

O Claude Code usa o grafo pelo servidor MCP: `docker exec -i codegraph codegraph serve --mcp --path /work --no-watch --no-telemetry` (o Jarvis já liga isso sozinho).
