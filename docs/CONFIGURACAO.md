# Configuração

Arquivo: `C:\jarvis\voz\config.local.env` (modelo em `jarvis/voz/config.exemplo.env`). Variáveis de ambiente do
Windows têm prioridade sobre o arquivo. Depois de mudar, reabra o Jarvis.

## Instalação

| Variável | Padrão | Descrição |
|---|---|---|
| `JARVIS_EMPRESA` | `Imobi` | Nome da empresa nas falas, na tela e nas ideias de conteúdo |
| `JARVIS_DONO` | `chefe` | Como o Jarvis chama o usuário |
| `JARVIS_CIDADE` / `JARVIS_LAT` / `JARVIS_LON` | São Paulo | Clima (Open-Meteo) e notícias da região |
| `JARVIS_CLAUDE_DIR` | `%USERPROFILE%\imobi` | Pasta onde o Claude Code trabalha |
| `JARVIS_ESCRITORIO` | `<CLAUDE_DIR>\escritorio` | Salas: cada subpasta com `CLAUDE.md`, `.claude/agents`, `entregas/`, `caixa-de-entrada/` |
| `JARVIS_SENHA` | `jarvis bora trabalhar` | Frase de ativação (sem acento e sem pontuação) |
| `JARVIS_SISTEMAS` | Agenda, Gmail, Meta Ads, Supabase | JSON `[["Nome","https://..."]]` para a peça Sistemas |
| `JARVIS_NOTICIAS` | mercado, região, juros, IA | `Título=busca;Título=busca` (Google Notícias, RSS público) |
| `JARVIS_VOCABULARIO` | nomes da instalação | Palavras que ajudam a transcrição a acertar nomes |

## Voz e áudio

| Variável | Padrão | Descrição |
|---|---|---|
| `JARVIS_TTS` | `windows` | `windows` (OneCore, instantânea), `kokoro`, `piper` |
| `JARVIS_VOZ_WINDOWS` | `Daniel` | Voz OneCore (`Daniel`, `Maria`) |
| `JARVIS_WHISPER` | `base` | Modelo de transcrição (`base` é ~2,5× mais rápido que `small` em CPU) |
| `JARVIS_MIC_SILENCIO` | `2.0` | Segundos de silêncio que encerram a fala |
| `JARVIS_ECO_SEG` | `0.4` | Pausa depois da própria fala (anti-eco) |

## Claude

| Variável | Padrão | Descrição |
|---|---|---|
| `JARVIS_CLAUDE_MODEL` | `sonnet` | `sonnet`, `opus`, `haiku` |
| `JARVIS_CLAUDE_MODO` | `aprovacao` | `aprovacao` (tudo com Permitir/Negar), `leitura`, `edicao` |

## Visão

| Variável | Padrão | Descrição |
|---|---|---|
| `JARVIS_CAMERA` | `0` | Índice da webcam |
| `JARVIS_ROSTO_LIMIAR` | `0.45` | Semelhança mínima para reconhecer alguém |
| `JARVIS_VISAO_PORTA` | `8767` | Serviço local de visão (127.0.0.1) |
