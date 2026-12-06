# Jarvis (voz, tela, navegador, visão)

Esta pasta vai **por cima** do [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) em `C:\jarvis` (o instalador faz isso).

| Arquivo | Função |
|---|---|
| `voz/jarvis_claude.py` | Laço principal: palmas, frase de ativação, escuta, transcrição, comandos locais, Claude Code (ClaudeVivo), voz |
| `voz/jarvis_mcp.py` | Servidor MCP do Jarvis: aprovação Permitir/Negar, navegador (Chrome sempre ligado via CDP; reserva Edge), print, webcam, lembretes |
| `voz/_config.py` | Lê `voz/config.local.env` (empresa, cidade, pastas, frase, sistemas) |
| `voz/_comandos.py` | Comandos locais rápidos (hora, timer, volume, abrir programas e sites, "quem está aí") |
| `voz/_abertura.py` | Saudação pelo horário + briefing (clima, conexões, agenda, o que mudou) |
| `voz/_hud.py` | Envia o estado para a tela; telemetria, escritório, uso do Claude, notícias |
| `voz/_visao.py` | Webcam ao vivo, rostos com uniface (só embeddings), serviço local 127.0.0.1:8767 |
| `voz/_mic.py`, `_musica.py`, `_tts_*.py` | Microfone, vinheta, vozes |
| `voz/hud/index.html`, `hud_server.py` | Tela responsiva (Docker, porta 8765), com o navegador ao vivo |
| `voz/navegador-sempre.ps1` | Chrome sempre ligado do Jarvis (tarefa `JarvisNavegador`, porta 9333 só local) |
| `voz/_voz_id.py` | Reconhece a voz do dono (só impressão numérica, sem áudio) |
| `iniciar-tudo.ps1` | Partida do PC em ordem |
| `jarvis-*.cmd` | Atalhos |
| `requirements-voz.txt` | Bibliotecas por cima do OpenJarvis |

Rodar: `C:\jarvis\jarvis-voz.cmd --sem-musica` (ativo) ou `jarvis-show.cmd` (espera palmas).
