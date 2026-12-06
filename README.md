# Jarvis Imobi

[![Versão](https://img.shields.io/github/v/release/diogoarrudaimoveis-arch/jarvis-imobi?label=vers%C3%A3o&color=0a7)](https://github.com/diogoarrudaimoveis-arch/jarvis-imobi/releases/latest)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
[![Plataforma](https://img.shields.io/badge/plataforma-Windows%2010%2F11%20%2B%20Docker-0078D6?logo=windows)](#requisitos)

Assistente de voz em português para imobiliárias, ligado ao **Claude Code** pela assinatura (sem chave de API),
com tela de comando no navegador, escritório virtual de agentes (**Habblaud**) e memória de código (**CodeGraph**).
Tudo roda no próprio PC Windows; os serviços de apoio ficam em Docker.

## O que o Jarvis faz na imobiliária

- **Opera CRM e portais pelo navegador, ao vivo**: abre, lê e navega nos sistemas da imobiliária num Chrome real que
  você acompanha na tela (e pode assumir a qualquer momento). Os logins ficam guardados no PC; quem digita a senha é você.
- **Responde por voz ou por texto**: "Jarvis, quais contratos vencem este mês?", pela fala (palmas + frase de ativação)
  ou pela barra de comandos da tela, inclusive de longe (celular ou tablet na mesma rede, por acesso remoto).
- **Organiza a equipe de agentes virtuais** no Habblaud: cada setor (atendimento, captação, locação, marketing,
  jurídico…) é uma sala com seus agentes do Claude Code, e a tela mostra quem está trabalhando em quê.
- **Pede permissão antes de qualquer ação sensível**: enviar mensagem, publicar, alterar cadastro ou apagar algo
  aparece como cartão **Permitir / Negar** na tela; nada sai sem o seu "sim".
- **Dá o briefing do dia**: saudação pelo horário, clima da cidade, notícias do mercado, agenda e o que mudou desde ontem.
- **Fica no seu PC**: sem chave de API e sem servidor na nuvem; dados de clientes continuam nos sistemas onde já estão.

```
┌──────────────────────── Windows ────────────────────────┐        ┌──────────── Docker Desktop ────────────┐
│  Jarvis (Python, C:\jarvis)                              │  HTTP  │  jarvis-hud   tela  127.0.0.1:8765      │
│   voz: microfone → faster-whisper → Claude Code → voz    │ ─────► │  habblaud     escritório 127.0.0.1:4747 │
│   navegador: Chrome sempre ligado, ao vivo (CDP :9333)   │        │  codegraph    grafo do código (sem rede)│
│   visão: webcam + uniface (rostos) · telemetria          │        └────────────────────────────────────────┘
│   servidor MCP próprio + aprovação Permitir/Negar        │
└──────────────────────────────────────────────────────────┘
```

| Pasta | O que é |
|---|---|
| [`jarvis/`](jarvis) | Voz, tela (HUD), navegador, visão, comandos locais, partida do PC. Vai por cima do [OpenJarvis](https://github.com/open-jarvis/OpenJarvis). |
| [`habblaud/`](habblaud) | Patch do escritório virtual [Habblaud](https://github.com/marmottajr/habblaud) (salas com a equipe de cada pasta, salas fixas, healthcheck). |
| [`codegraph/`](codegraph) | Container do [CodeGraph](https://www.npmjs.com/package/@colbymchenry/codegraph): indexa o código a cada 30 min e gera o mapa visual. |
| [`docs/`](docs) | Arquitetura, configuração e segurança. |
| [`instalar.ps1`](instalar.ps1) | Instala tudo de uma vez. |
| [`INSTALAR-COM-CLAUDE.md`](INSTALAR-COM-CLAUDE.md) | Prompt para o Claude Code instalar e conferir tudo por você. |

## Requisitos

- Windows 10/11, 8 GB de RAM (16 GB recomendado), 15 GB livres no disco C:
- Assinatura do Claude (Pro ou Max) para o Claude Code
- Microfone e alto-falante; webcam opcional
- Internet na instalação (winget, GitHub, PyPI, npm, Docker Hub)

## Instalação (tudo de uma vez)

Abra o **PowerShell** e rode:

```powershell
git clone https://github.com/diogoarrudaimoveis-arch/jarvis-imobi.git C:\jarvis-imobi
cd C:\jarvis-imobi
Set-ExecutionPolicy -Scope Process Bypass
.\instalar.ps1 -Verificar                      # confere o PC e mostra o plano, sem instalar nada
.\instalar.ps1 -PastaProjeto 'C:\imobi'         # instala tudo
```

O instalador faz, em ordem (pula o que já existe):

1. **Programas base** pelo winget: Git, Python 3.13, uv, Node.js LTS, Docker Desktop, Google Chrome
2. **Claude Code** (`npm i -g @anthropic-ai/claude-code`)
3. **Jarvis** em `C:\jarvis`: OpenJarvis no commit fixo + a pasta `jarvis/` deste repositório, ambiente Python com `uv`, `voz\config.local.env` criado a partir do modelo, vinheta original gerada
4. **Navegador do Jarvis**: tarefa `JarvisNavegador` no login → `voz\navegador-sempre.ps1` (Chrome sempre ligado, ver abaixo)
5. **Docker Desktop** ligado e pronto
6. **Tela do Jarvis** (`jarvis-hud`) em http://localhost:8765
7. **Habblaud** em `C:\habblaud`: clone do original na v1.0.6 + `habblaud/habblaud-imobi.patch`, `npm run docker:up`
8. **CodeGraph** em `C:\codegraph`: container sem rede, mapa em `C:\codegraph\mapa\index.html`
9. **Partida automática**: tarefa `JarvisShow` no login → `iniciar-tudo.ps1` (Docker → containers saudáveis → CPU calma → Jarvis)
10. **Conferência final**: espera `jarvis-hud`, `habblaud` e `codegraph` ficarem saudáveis (reinicia uma vez o que travar) e testa a tela (:8765) e o navegador (:9333)

Opções: `-SemProgramas`, `-SemNavegador`, `-SemHabblaud`, `-SemCodeGraph`, `-SemTarefa`, `-PastaJarvis`, `-PastaHabblaud`, `-PastaCodeGraph`.
Para só conferir depois: `.\instalar.ps1 -Conferir`.

### Depois de instalar (só você pode fazer)

```powershell
claude auth login                              # login da assinatura (abre o navegador)
notepad C:\jarvis\voz\config.local.env          # empresa, cidade, frase de ativação, sistemas
C:\jarvis\jarvis-voz.cmd                        # abre o Jarvis já ativo
```

## Como atualizar para novas versões

Cada versão nova sai na aba [Releases](https://github.com/diogoarrudaimoveis-arch/jarvis-imobi/releases), com as
novidades descritas no [CHANGELOG.md](CHANGELOG.md). Para receber os avisos, clique em **Watch → Custom → Releases**
no topo do repositório.

Para atualizar um Jarvis já instalado:

1. Feche o Jarvis (janela do `jarvis-voz.cmd` / `jarvis-show.cmd`).
2. No **PowerShell**:

   ```powershell
   cd C:\jarvis-imobi
   git pull                                       # baixa a versão nova (branch main)
   Set-ExecutionPolicy -Scope Process Bypass
   .\instalar.ps1 -PastaProjeto 'C:\imobi'         # a mesma pasta de projeto da instalação
   ```

3. Abra o Jarvis de novo (ou reinicie o PC).

O instalador pula o que já existe e só atualiza o que mudou: o código do Jarvis, a tela (reconstruída no Docker),
as tarefas de partida e a conferência final. **Ficam como estão**: o seu `voz\config.local.env`, os logins do
navegador (`voz\perfil-chrome`), rostos e voz cadastrados, o `.env` e os dados do Habblaud, e a pasta do CodeGraph. Quando a versão nova traz
um Habblaud mais novo, o instalador atualiza a cópia em `C:\habblaud` e reaplica o patch (as mudanças locais antigas
ficam guardadas num arquivo `habblaud-backup-*.patch` ao lado).
Se uma versão pedir algo a mais (uma variável nova no `config.local.env`, por exemplo), isso vem escrito nas notas
da Release.

Quer ficar numa versão específica? `git checkout v1.1.0` antes de rodar o instalador (volte com `git checkout main`).

## Configuração

Tudo o que muda de uma instalação para outra fica em **`C:\jarvis\voz\config.local.env`**, que nunca vai para o git.
Modelo comentado: [`jarvis/voz/config.exemplo.env`](jarvis/voz/config.exemplo.env).

| Variável | Para quê | Exemplo |
|---|---|---|
| `JARVIS_EMPRESA` | Nome que o Jarvis usa para a empresa | `Imobi` |
| `JARVIS_DONO` | Como o Jarvis chama o usuário | `chefe` |
| `JARVIS_CIDADE`, `JARVIS_LAT`, `JARVIS_LON` | Clima e notícias da região | `São Paulo`, `-23.55`, `-46.63` |
| `JARVIS_CLAUDE_DIR` | Pasta onde o Claude Code trabalha | `C:\imobi` |
| `JARVIS_ESCRITORIO` | Pasta das salas (cada sala = pasta com `CLAUDE.md` e `.claude/agents`) | `C:\imobi\escritorio` |
| `JARVIS_SENHA` | Frase de ativação depois das 2 palmas | `jarvis bora trabalhar` |
| `JARVIS_SISTEMAS` | Sistemas da peça "Sistemas" da tela (JSON) | `[["CRM","https://..."]]` |
| `JARVIS_NOTICIAS` | Categorias do radar de notícias | `Mercado=mercado imobiliário;...` |

Outras: `JARVIS_TTS` (windows, kokoro, piper), `JARVIS_WHISPER` (base, small), `JARVIS_CAMERA`, `JARVIS_ROSTO_LIMIAR`,
`JARVIS_ECO_SEG`, `JARVIS_CLAUDE_MODEL`, `JARVIS_CLAUDE_MODO` (aprovacao, leitura, edicao). Detalhes em [`docs/CONFIGURACAO.md`](docs/CONFIGURACAO.md).

## Uso

| Atalho | Faz |
|---|---|
| `jarvis-show.cmd` | Modo espera: 2 palmas + frase de ativação → vinheta, saudação pelo horário e briefing (clima, conexões, o que mudou) |
| `jarvis-voz.cmd` | Abre já ativo (`--sem-musica` para não tocar a vinheta) |
| `jarvis-calibrar.cmd` | Mostra o volume do microfone para ajustar as palmas |
| http://localhost:8765 | Tela: Centro de Comando, Núcleo, Escritório, Navegador, Visão, Notícias. `＋` abre outra tela para outro monitor |

A tela é **responsiva**: no PC as peças ficam lado a lado e arrastáveis; no tablet e no celular viram uma coluna
com toque, e o painel do navegador se ajusta ao tamanho da peça (sem faixa preta).

### Navegador do Jarvis (Chrome ao vivo)

O Jarvis, o Claude Code e os agentes usam o mesmo **Google Chrome sempre ligado** (`voz\navegador-sempre.ps1`):

- **Janela real, fora da tela**: não é headless nem "navegador de robô" (`navigator.webdriver` falso), então portais,
  bancos e Google aceitam o login normalmente.
- **Logins persistentes**: perfil próprio em `C:\jarvis\voz\perfil-chrome` (fora do git); as abas e sessões voltam
  quando o PC reinicia.
- **Ao vivo na tela**: o painel Navegador mostra a página em tempo real (protocolo CDP) e você clica, rola e digita
  direto nela, com acentos e na hora.
- **Abas**: `＋` abre uma aba, `×` fecha (a vizinha assume).
- **🔑 Login**: traz a janela de verdade do Chrome para o monitor, para você digitar senha, código ou 2FA; clique
  de novo para escondê-la. O Jarvis nunca digita senhas.
- **Segurança**: a porta de controle 9333 escuta só em `127.0.0.1` e só aceita a própria tela (localhost:8765) como origem.

Se o Chrome do Jarvis não estiver no ar, o Jarvis abre um Edge próprio como reserva.

Sem microfone (acesso remoto), use a barra de comandos da tela. Toda ação com efeito (comando, arquivo, envio) aparece
como cartão **Permitir / Negar** na tela, e também aceita "sim" ou "não" falado.

## Desenvolvimento

```powershell
cd C:\jarvis
.\.venv\Scripts\python.exe voz\jarvis_claude.py --sem-musica   # roda no terminal, com log
docker compose -f voz\docker-compose.yml up -d --build          # reconstrói a tela (o HTML é montado só leitura: F5 basta)
```

- Código da voz: `jarvis/voz/jarvis_claude.py` (laço principal, ClaudeVivo = processo `claude -p` stream-json sempre aberto)
- Ferramentas do Claude: `jarvis/voz/jarvis_mcp.py` (servidor MCP stdio: aprovação, navegador, print, webcam, lembretes)
- Tela: `jarvis/voz/hud/index.html` (peças arrastáveis, telas salvas no navegador) + `hud_server.py` (Docker, só biblioteca padrão)
- Configuração: `jarvis/voz/_config.py`

### Branches e versões

| Branch | Uso |
|---|---|
| `main` | Versão estável, a que o instalador usa |
| `develop` | Integração do que está sendo feito |
| `feature/<nome>` | Uma mudança por branch, com pull request para `develop` |

Versões seguem [SemVer](https://semver.org/lang/pt-BR/) com tags `vX.Y.Z` e notas em [CHANGELOG.md](CHANGELOG.md).
Antes de cada commit: `.\scripts\verificar-segredos.ps1` (falha se achar `.env`, chave, token, e-mail ou CPF).

## Segurança

Resumo (completo em [`docs/SEGURANCA.md`](docs/SEGURANCA.md)):

- Sem chave de API: o Claude Code usa o login da assinatura.
- O Claude por voz nunca roda em "aceitar tudo": ações com efeito esperam o clique em Permitir.
- Logins do navegador do Jarvis (perfil do Chrome), rostos cadastrados (só a "assinatura" numérica), fotos e prints ficam só no PC e fora do git.
- Containers com portas só em 127.0.0.1, `no-new-privileges`, pastas do usuário montadas somente leitura; CodeGraph sem rede.

## Créditos

[OpenJarvis](https://github.com/open-jarvis/OpenJarvis) · [Habblaud](https://github.com/marmottajr/habblaud) (MIT) ·
[CodeGraph](https://www.npmjs.com/package/@colbymchenry/codegraph) · [uniface](https://github.com/yakhyo/uniface) ·
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [Open-Meteo](https://open-meteo.com) (clima, sem chave).

## Licença

[MIT](LICENSE) · Jarvis Imobi Contributors. Os projetos de terceiros (OpenJarvis, Habblaud, CodeGraph e demais)
são baixados das fontes oficiais na instalação e seguem as licenças deles.
