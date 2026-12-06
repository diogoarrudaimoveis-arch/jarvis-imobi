# Arquitetura

## Peças

| Peça | Onde roda | Porta | Função |
|---|---|---|---|
| Jarvis (voz) | Windows, `C:\jarvis\.venv` | — | Microfone, palmas, transcrição (faster-whisper local), voz (Windows OneCore/Kokoro/Piper), comandos locais, Claude Code |
| ClaudeVivo | Windows | — | Um processo `claude -p --input-format stream-json` sempre aberto (~3-4 s por resposta, em vez de ~25 s por abertura) |
| Servidor MCP `jarvis` | Windows (filho do Claude Code) | — | Ferramentas: aprovação, navegador (Chrome sempre ligado, via CDP), print da tela, webcam, lembretes |
| Visão | Windows (processo do Jarvis) | 127.0.0.1:8767 | uniface (RetinaFace + ArcFace) e webcam ao vivo; carregado uma vez só |
| jarvis-hud | Docker | 127.0.0.1:8765 | Tela: estado, aprovações, imagens do navegador e da webcam. Só biblioteca padrão do Python |
| habblaud | Docker | 127.0.0.1:4747 | Escritório virtual: cada pasta com sessão do Claude Code vira uma sala, com a equipe (`.claude/agents`, skills) |
| codegraph | Docker, sem rede | — | Copia só código (sem segredos) do projeto, indexa a cada 30 min e gera `mapa/index.html` |

## Fluxo de um pedido por voz

```
2 palmas + frase → vinheta + saudação + briefing
fala → gravação (silêncio de 2 s encerra) → faster-whisper (local) → texto
  ├─ comando local? (hora, timer, abrir site, quem está aí, volume…) → resposta na hora
  └─ senão → ClaudeVivo (stream-json) → ferramentas
        leitura (Read, Grep, Web, conectores só leitura) → roda direto
        efeito (PowerShell, Edit, envio…) → mcp__jarvis__aprovar → cartão Permitir/Negar na tela (ou "sim" falado)
  → resposta curta → voz + legenda na tela
```

## Partida do PC (`jarvis/iniciar-tudo.ps1`)

1. Espera o Docker Desktop (até 5 min)
2. Garante `jarvis-hud`, `habblaud`, `codegraph` e espera ficarem saudáveis (até 5 min)
3. Espera o processador ficar abaixo de 70% (até 2 min)
4. Abre o Jarvis em modo espera. Registro em `C:\jarvis\voz\capturas\partida.log`

## Navegador do Jarvis

Google Chrome real e sempre ligado (`voz\navegador-sempre.ps1`, tarefa `JarvisNavegador`), com janela fora da tela,
sem sinais de automação e perfil persistente em `voz\perfil-chrome` (os logins ficam no PC). Porta de controle 9333
só em 127.0.0.1, aceitando apenas a tela (localhost:8765) como origem. Cada aba tem a própria janela fora da tela,
para que todas continuem desenhando. A tela conecta direto no Chrome e mostra a aba ao vivo (CDP screencast);
clique, rolagem e teclado vão direto para a página (texto inserido de uma vez: acentos chegam na hora).
`＋` abre aba, `×` fecha, e **🔑 Login** traz a janela real para o monitor para o usuário entrar nos sistemas.
Se o Chrome não estiver no ar, o Jarvis usa um Edge próprio (Playwright) como reserva, em `voz\perfil-navegador`. `⧉` abre a aba numa janela separada, para outro monitor (`/?solo=nav&aba=N`).

## Desinstalar

```powershell
Unregister-ScheduledTask -TaskName JarvisShow -Confirm:$false
docker compose -f C:\jarvis\voz\docker-compose.yml down
docker compose -f C:\codegraph\docker-compose.yml down -v
cd C:\habblaud; npm run docker:down
docker image rm jarvis-hud:imobi codegraph:local habblaud:local
Remove-Item -Recurse -Force C:\jarvis, C:\habblaud, C:\codegraph
```

Os modelos de voz ficam em `%USERPROFILE%\.cache\huggingface` e os do uniface em `%USERPROFILE%\.uniface` (apague se quiser).
