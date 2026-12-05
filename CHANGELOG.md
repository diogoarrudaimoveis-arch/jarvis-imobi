# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · versões [SemVer](https://semver.org/lang/pt-BR/).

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
