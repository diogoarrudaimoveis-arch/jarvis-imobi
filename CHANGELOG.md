# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · versões [SemVer](https://semver.org/lang/pt-BR/).

## [1.1.2] - 2026-12-07

### Mudado
- Habblaud atualizado da v1.0.6 para a **v1.0.7** (commit `17d4cf1`): o Codex passa a mostrar o papel certo dos
  subagentes. O `habblaud/habblaud-imobi.patch` foi refeito sobre ela, sem mudança nas customizações (equipe das salas,
  salas fixas e healthcheck tolerante).
- Quem já tem o Habblaud instalado recebe a atualização rodando o `instalar.ps1` de novo.

## [1.1.1] - 2026-12-06

### Mudado
- Habblaud atualizado da v1.0.3 para a **v1.0.6** (commit `70a4216`), com o `habblaud/habblaud-imobi.patch` refeito
  sobre ela: equipe cadastrada nas salas, salas fixas e healthcheck tolerante continuam iguais.
  As salas fixas também passam a valer na limpeza de salas vazias nova da 1.0.6.
- `instalar.ps1`: quem já tem o Habblaud instalado numa versão anterior recebe a atualização ao rodar o instalador de
  novo (as mudanças locais antigas ficam guardadas em `habblaud-backup-*.patch`).

### Adicionado
- Arquivo `LICENSE` (MIT) dentro do pacote da versão.

### Segurança
- Patch do Habblaud sem dados de uma instalação (exemplos de pastas e comentários genéricos).

## [1.1.0] - 2026-12-06

### Adicionado
- Navegador do Jarvis no **Google Chrome real, sempre ligado** (`voz/navegador-sempre.ps1`, tarefa `JarvisNavegador`):
  janela fora da tela, sem sinais de automação, perfil persistente fora do git, "continuar de onde parou",
  porta de controle 9333 só em 127.0.0.1 e só para a tela do Jarvis.
- Tela: navegador **ao vivo** (CDP screencast) com clique, rolagem e digitação instantânea direto na página.
- Tela: `×` para fechar abas e botão **🔑 Login**, que mostra a janela real do Chrome para o usuário entrar nos sistemas.
- Ajustes do próprio Jarvis por voz (`jarvis_config_ler`/`jarvis_config_mudar`/`jarvis_reiniciar`) e cadastro da voz do dono
  (`_voz_id.py`, só impressão numérica, sem áudio; `JARVIS_SO_MINHA_VOZ`).
- Transcrição com "segunda opinião" (`JARVIS_WHISPER_REFORCO`) quando o modelo rápido fica em dúvida.
- Instalador: Google Chrome pelo winget, tarefa `JarvisNavegador`, conferência final dos containers
  (`jarvis-hud`, `habblaud`, `codegraph`) com reinício automático do que travar, e `.\instalar.ps1 -Conferir`.

### Mudado
- Tela do Jarvis **responsiva** (PC, tablet e celular); o painel do navegador acompanha o tamanho da peça (sem faixa preta).
- Música não atrapalha mais a escuta (`JARVIS_MUSICA_FATOR`); "mudo" solta o microfone de verdade.
- Telemetria e envio do estado da tela mais leves (`JARVIS_TELE_SEG`, `JARVIS_ENVIO_SEG`).
- `iniciar-tudo.ps1` funciona também com Docker remoto (docker context via SSH).
- `docker-compose.yml` da tela com healthcheck explícito.
- Pastas de reserva configuráveis: `JARVIS_CLAUDE_DIR_RESERVA` e `JARVIS_ESCRITORIO_RESERVA`.

### Segurança
- `.gitignore` e `scripts/verificar-segredos.ps1` cobrem qualquer perfil de navegador (`perfil-*/`), cookies, backups e logs.

## [1.0.0] - 2026-12-05

### Adicionado
- Instalador único `instalar.ps1` (programas base, Claude Code, Jarvis, tela, Habblaud, CodeGraph, partida do PC) com `-Verificar`.
- Prompt `INSTALAR-COM-CLAUDE.md` para o Claude Code instalar e testar tudo.
- Jarvis: voz pt-BR ligada ao Claude Code pela assinatura, ClaudeVivo, aprovação Permitir/Negar (tela e voz),
  comandos locais, saudação pelo horário e briefing (clima, conexões, o que mudou), ideias de conteúdo diárias.
- Tela: Centro de Comando, Núcleo (telemetria, uso do Claude), Escritório, Navegador com várias abas e janelas soltas,
  Visão com webcam ao vivo, Radar de notícias; várias telas para vários monitores.
- Navegador do Jarvis: clique e digitação direto na página (acento e acesso remoto), links de nova aba na mesma aba.
- Visão: uniface (rostos) e reconhecimento de produtos pelo Claude, tudo local.
- Configuração por instalação em `voz/config.local.env` (empresa, cidade, pastas, frase, sistemas).
- Habblaud: salas mostram a equipe da pasta, salas fixas, mapa de pastas host → container, healthcheck tolerante.
- CodeGraph: container sem rede, exclusões de segredos, mapa visual.
