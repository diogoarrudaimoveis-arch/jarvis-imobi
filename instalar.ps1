<#
.SYNOPSIS
  Jarvis Imobi · instala a infraestrutura completa de uma vez (Windows 10/11).

.DESCRIPTION
  1. Programas base pelo winget (só os que faltam): Git, Python 3.13, uv, Node.js LTS, Docker Desktop, Google Chrome
  2. Claude Code (npm) · o login da assinatura é você quem faz depois (claude auth login)
  3. Jarvis: OpenJarvis (commit fixo) + a voz/tela/visão deste repositório em $PastaJarvis
  3b. Navegador do Jarvis: Chrome "sempre ligado" (tarefa JarvisNavegador → navegador-sempre.ps1), perfil
      próprio em $PastaJarvis\voz\perfil-chrome (fora do git), porta de controle 9333 só em 127.0.0.1
  4. Tela do Jarvis (HUD) no Docker · http://localhost:8765 (responsiva; navegador ao vivo)
  5. Habblaud (escritório virtual) no Docker · http://localhost:4747
  6. CodeGraph (memória de código do Claude) no Docker, sem rede
  7. Partida automática no login do Windows (tarefa JarvisShow → iniciar-tudo.ps1)
  8. Conferência final: espera os containers ficarem saudáveis (reinicia uma vez o que não subir) e testa
     a tela e o navegador

  Nada aqui pede ou grava senha/chave. Logins (Claude Code, GitHub, sistemas no navegador do Jarvis) são feitos
  por você, na tela de cada serviço.

.EXAMPLE
  .\instalar.ps1 -Verificar                       # só confere o PC e mostra o plano (não instala nada)
  .\instalar.ps1 -PastaProjeto 'C:\imobi'          # instala tudo
  .\instalar.ps1 -PastaProjeto 'C:\imobi' -SemHabblaud -SemCodeGraph
#>
[CmdletBinding()]
param(
    [string]$PastaProjeto = 'C:\imobi',          # pasta onde o Claude Code trabalha (o "escritório")
    [string]$PastaJarvis = 'C:\jarvis',
    [string]$PastaHabblaud = 'C:\habblaud',
    [string]$PastaCodeGraph = 'C:\codegraph',
    [switch]$Verificar,
    [switch]$SemProgramas,
    [switch]$SemHabblaud,
    [switch]$SemCodeGraph,
    [switch]$SemTarefa,
    [switch]$SemNavegador,
    [switch]$Conferir                                # só roda a conferência final (containers, tela, navegador)
)

$ErrorActionPreference = 'Stop'
$Repo = $PSScriptRoot
$Versoes = @{
    OpenJarvisRepo = 'https://github.com/open-jarvis/OpenJarvis.git'
    OpenJarvisCommit = '22dd2dbf'
    HabblaudRepo = 'https://github.com/marmottajr/habblaud.git'
    HabblaudCommit = '70a4216'      # v1.0.6 + habblaud/habblaud-imobi.patch
}

function Write-Passo($n, $txt) { Write-Host "`n[$n] $txt" -ForegroundColor Cyan }
function Write-Ok($txt) { Write-Host "    ok  $txt" -ForegroundColor Green }
function Write-Aviso($txt) { Write-Host "    !!  $txt" -ForegroundColor Yellow }
function Test-Comando($nome) { [bool](Get-Command $nome -ErrorAction SilentlyContinue) }
function Update-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Invoke-Etapa([scriptblock]$bloco, [string]$descricao) {
    if ($Verificar) { Write-Host "    ->  $descricao" -ForegroundColor DarkGray; return }
    & $bloco
}
function Find-Chrome {
    @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
      "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
      "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
function Test-Url($url) {
    try { (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 4).StatusCode -eq 200 } catch { $false }
}
function Get-SaudeContainer($nome) {
    docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $nome 2>$null
}
function Invoke-Conferencia {
    # containers: espera até 6 min (o codegraph só fica "healthy" alguns minutos depois de subir);
    # o que estiver parado ou "unhealthy" no meio do caminho é reiniciado uma vez.
    $lista = @('jarvis-hud')
    if (-not $SemHabblaud) { $lista += 'habblaud' }
    if (-not $SemCodeGraph) { $lista += 'codegraph' }
    $reiniciados = @{}
    $relogio = [Diagnostics.Stopwatch]::StartNew()
    do {
        $faltam = @()
        foreach ($c in $lista) {
            $s = Get-SaudeContainer $c
            if ($s -in 'healthy', 'running') { continue }
            $faltam += "$c=$(if ($s) { $s } else { 'não existe' })"
            if ($s -in 'exited', 'unhealthy', 'created' -and -not $reiniciados[$c]) {
                docker restart $c 2>$null | Out-Null; $reiniciados[$c] = $true; Write-Aviso "$c estava ${s}: reiniciei"
            }
        }
        if (-not $faltam) { break }
        Start-Sleep 10
    } while ($relogio.Elapsed.TotalMinutes -lt 6)
    foreach ($c in $lista) {
        $s = Get-SaudeContainer $c
        if ($s -in 'healthy', 'running') { Write-Ok "$c $s" } else { Write-Aviso "$c $s · veja: docker logs $c --tail 50" }
    }
    if (Test-Url 'http://127.0.0.1:8765/health') { Write-Ok 'tela do Jarvis respondendo em http://localhost:8765' }
    else { Write-Aviso 'a tela (http://localhost:8765) não respondeu' }
    if (-not $SemNavegador) {
        if (Test-Url 'http://127.0.0.1:9333/json/version') { Write-Ok 'navegador do Jarvis (Chrome) no ar, porta 9333' }
        else { Write-Aviso 'navegador do Jarvis não respondeu: Start-ScheduledTask JarvisNavegador (log em voz\capturas\navegador-sempre.log)' }
    }
}

if ($Conferir) {
    Write-Host '=== Jarvis Imobi · conferência ===' -ForegroundColor Cyan
    Invoke-Conferencia
    return
}

Write-Host '=== Jarvis Imobi · instalação completa ===' -ForegroundColor Cyan
if ($Verificar) { Write-Aviso 'Modo -Verificar: nada será instalado nem alterado.' }

# ------------------------------------------------------------------ 0. conferências
Write-Passo 0 'Conferindo o computador'
if ($PSVersionTable.PSVersion.Major -lt 5) { throw 'Precisa do PowerShell 5.1 ou mais novo.' }
$livreGB = [math]::Round((Get-PSDrive C).Free / 1GB, 1)
if ($livreGB -lt 15) { Write-Aviso "Disco C: com $livreGB GB livres; recomendado 15 GB (Docker + modelos de voz)." } else { Write-Ok "Disco C: $livreGB GB livres" }
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
Write-Ok "Memória: $ramGB GB (mínimo prático: 8 GB)"
if (-not (Test-Comando winget)) { throw 'winget não encontrado. Instale o "Instalador de Aplicativo" pela Microsoft Store.' }

# ------------------------------------------------------------------ 1. programas base
Write-Passo 1 'Programas base (winget, só os que faltam)'
$programas = @(
    @{ Cmd = 'git'; Id = 'Git.Git' },
    @{ Cmd = 'py'; Id = 'Python.Python.3.13' },
    @{ Cmd = 'uv'; Id = 'astral-sh.uv' },
    @{ Cmd = 'node'; Id = 'OpenJS.NodeJS.LTS' },
    @{ Cmd = 'docker'; Id = 'Docker.DockerDesktop' }
)
foreach ($p in $programas) {
    if (Test-Comando $p.Cmd) { Write-Ok "$($p.Id) já instalado"; continue }
    if ($SemProgramas) { Write-Aviso "$($p.Id) falta (pulado por -SemProgramas)"; continue }
    Invoke-Etapa { winget install --id $p.Id -e --source winget --accept-package-agreements --accept-source-agreements --silent; Update-Path } "winget install $($p.Id)"
}
# Google Chrome: o navegador do Jarvis (não é comando no PATH, então conferimos o executável)
if (-not $SemNavegador) {
    if (Find-Chrome) { Write-Ok 'Google.Chrome já instalado' }
    elseif ($SemProgramas) { Write-Aviso 'Google.Chrome falta (pulado por -SemProgramas)' }
    else { Invoke-Etapa { winget install --id Google.Chrome -e --source winget --accept-package-agreements --accept-source-agreements --silent } 'winget install Google.Chrome' }
}

# ------------------------------------------------------------------ 2. Claude Code
Write-Passo 2 'Claude Code'
if (Test-Comando claude) { Write-Ok 'Claude Code já instalado' }
else { Invoke-Etapa { npm install -g @anthropic-ai/claude-code; Update-Path } 'npm install -g @anthropic-ai/claude-code' }
Write-Aviso 'Login da assinatura: rode "claude auth login" e entre na sua conta (o instalador não faz login por você).'

# ------------------------------------------------------------------ 3. Jarvis
Write-Passo 3 "Jarvis em $PastaJarvis"
Invoke-Etapa {
    if (-not (Test-Path "$PastaJarvis\.git")) {
        git clone $Versoes.OpenJarvisRepo $PastaJarvis
    }
    git -C $PastaJarvis checkout -q $Versoes.OpenJarvisCommit
    # a parte do Jarvis Imobi (voz, tela, visão, partida) vai por cima do OpenJarvis
    Copy-Item -Recurse -Force "$Repo\jarvis\*" $PastaJarvis
    # o git do OpenJarvis ignora os arquivos do Jarvis Imobi
    $exc = "$PastaJarvis\.git\info\exclude"
    if (-not (Test-Path $exc)) { New-Item -ItemType File -Force $exc | Out-Null }
    foreach ($l in '/voz/', '/iniciar-tudo.ps1', '/jarvis-*.cmd', '/requirements-voz.txt') {
        if (-not (Select-String -Path $exc -SimpleMatch $l -Quiet)) { Add-Content $exc $l }
    }
    Push-Location $PastaJarvis
    uv sync --extra speech --extra voice
    uv pip install -r requirements-voz.txt
    Pop-Location
    if (-not (Test-Path "$PastaJarvis\voz\config.local.env")) {
        $cfg = Get-Content "$PastaJarvis\voz\config.exemplo.env" -Raw -Encoding UTF8
        $cfg = $cfg -replace '(?m)^JARVIS_CLAUDE_DIR=.*$', "JARVIS_CLAUDE_DIR=$PastaProjeto"
        $cfg = $cfg -replace '(?m)^JARVIS_ESCRITORIO=.*$', "JARVIS_ESCRITORIO=$PastaProjeto\escritorio"
        [IO.File]::WriteAllText("$PastaJarvis\voz\config.local.env", $cfg, (New-Object Text.UTF8Encoding($false)))
        Write-Aviso "Ajuste $PastaJarvis\voz\config.local.env (empresa, cidade, frase de ativação, sistemas)."
    }
    & "$PastaJarvis\.venv\Scripts\python.exe" "$PastaJarvis\voz\gerar_vinheta.py"
    New-Item -ItemType Directory -Force $PastaProjeto, "$PastaProjeto\escritorio" | Out-Null
} "clonar OpenJarvis @$($Versoes.OpenJarvisCommit), copiar jarvis\, uv sync, requirements-voz.txt, config.local.env"

# ------------------------------------------------------------------ 3b. navegador do Jarvis
if (-not $SemNavegador) {
    Write-Passo '3b' 'Navegador do Jarvis (Chrome sempre ligado · tarefa JarvisNavegador)'
    Invoke-Etapa {
        if (-not (Find-Chrome)) { throw 'Google Chrome não encontrado. Rode de novo sem -SemProgramas ou instale: winget install Google.Chrome' }
        New-Item -ItemType Directory -Force "$PastaJarvis\voz\capturas" | Out-Null
        $acao = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory "$PastaJarvis\voz" `
            -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PastaJarvis\voz\navegador-sempre.ps1`""
        $gat = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
        $cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) `
            -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask -TaskName 'JarvisNavegador' -Action $acao -Trigger $gat -Settings $cfg `
            -Description 'Jarvis Imobi: Chrome sempre ligado (logins persistentes, porta 9333 só local)' -Force | Out-Null
        Start-ScheduledTask -TaskName 'JarvisNavegador'
        $ok = $false
        for ($i = 0; $i -lt 12; $i++) { Start-Sleep 5; if (Test-Url 'http://127.0.0.1:9333/json/version') { $ok = $true; break } }
        if ($ok) { Write-Ok 'Chrome do Jarvis no ar (porta 9333, só neste PC)' }
        else { Write-Aviso 'o Chrome do Jarvis ainda não respondeu; veja voz\capturas\navegador-sempre.log' }
        Write-Aviso 'Logins (CRM, portais, redes): na tela do Jarvis, painel Navegador, botão 🔑 Login. Você digita a senha.'
    } 'registrar a tarefa JarvisNavegador → voz\navegador-sempre.ps1 e abrir o Chrome do Jarvis'
}

# ------------------------------------------------------------------ 4. Docker
Write-Passo 4 'Docker Desktop'
Invoke-Etapa {
    $exe = 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
    if (-not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue) -and (Test-Path $exe)) { Start-Process $exe }
    $ok = $false
    for ($i = 0; $i -lt 60; $i++) { docker info --format '{{.ServerVersion}}' 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $ok = $true; break }; Start-Sleep 5 }
    if (-not $ok) { throw 'O Docker Desktop não respondeu em 5 minutos. Abra-o, aceite os termos e rode o instalador de novo.' }
    Write-Ok 'Docker pronto'
} 'abrir o Docker Desktop e esperar ficar pronto'

Write-Passo 5 'Tela do Jarvis (HUD) · http://localhost:8765'
Invoke-Etapa {
    docker compose -f "$PastaJarvis\voz\docker-compose.yml" up -d --build
    if ($LASTEXITCODE -ne 0) { throw 'docker compose da tela do Jarvis falhou (veja a mensagem acima).' }
} 'docker compose up --build (jarvis-hud, tela responsiva + navegador ao vivo)'

# ------------------------------------------------------------------ 6. Habblaud
if (-not $SemHabblaud) {
    Write-Passo 6 "Habblaud em $PastaHabblaud · http://localhost:4747"
    Invoke-Etapa {
        if (-not (Test-Path "$PastaHabblaud\.git")) {
            git clone $Versoes.HabblaudRepo $PastaHabblaud
            git -C $PastaHabblaud checkout -q -B imobi $Versoes.HabblaudCommit
            git -C $PastaHabblaud apply --whitespace=nowarn "$Repo\habblaud\habblaud-imobi.patch"
        } else {
            # Atualização: se a cópia instalada é de uma versão anterior, guarda as mudanças locais num arquivo,
            # vai para a versão nova e reaplica o patch do Jarvis Imobi. O .env e os dados do container ficam.
            git -C $PastaHabblaud fetch -q --tags origin
            git -C $PastaHabblaud merge-base --is-ancestor $Versoes.HabblaudCommit HEAD 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Ok "$PastaHabblaud já está na versão do instalador (ou mais nova): mantive como está."
            } else {
                $bkp = "$PastaHabblaud-backup-$(Get-Date -Format yyyyMMdd-HHmm).patch"
                git -C $PastaHabblaud diff HEAD --output="$bkp"
                git -C $PastaHabblaud checkout -q -f -B imobi $Versoes.HabblaudCommit
                git -C $PastaHabblaud apply --whitespace=nowarn "$Repo\habblaud\habblaud-imobi.patch"
                if ($LASTEXITCODE -ne 0) { throw "O patch do Habblaud não aplicou. Suas mudanças antigas estão em $bkp." }
                Write-Ok "Habblaud atualizado para $($Versoes.HabblaudCommit) (mudanças antigas guardadas em $bkp)"
            }
        }
        New-Item -ItemType Directory -Force "$PastaHabblaud\scripts\vazio" | Out-Null
        if (-not (Test-Path "$PastaHabblaud\.env")) {
            $host_ = $PastaProjeto -replace '\\', '/'
            $env_ = (Get-Content "$Repo\habblaud\.env.exemplo" -Raw -Encoding UTF8) -replace '__PASTA_PROJETO__', $host_
            [IO.File]::WriteAllText("$PastaHabblaud\.env", $env_, (New-Object Text.UTF8Encoding($false)))
        }
        Push-Location $PastaHabblaud; npm ci; npm run docker:up; Pop-Location
    } "clonar (ou atualizar) Habblaud @$($Versoes.HabblaudCommit) = v1.0.6, aplicar patch, .env, npm ci, npm run docker:up"
}

# ------------------------------------------------------------------ 7. CodeGraph
if (-not $SemCodeGraph) {
    Write-Passo 7 "CodeGraph em $PastaCodeGraph (sem rede)"
    Invoke-Etapa {
        New-Item -ItemType Directory -Force $PastaCodeGraph, "$PastaCodeGraph\mapa" | Out-Null
        if (Test-Path "$PastaCodeGraph\docker-compose.yml") {
            Write-Aviso "$PastaCodeGraph já tem um CodeGraph configurado: mantive os arquivos dele."
        } else {
            Copy-Item -Force "$Repo\codegraph\Dockerfile", "$Repo\codegraph\docker-compose.yml", "$Repo\codegraph\entrypoint.sh",
                "$Repo\codegraph\sincronizar.sh", "$Repo\codegraph\gerar-mapa.js", "$Repo\codegraph\vazio" $PastaCodeGraph
        }
        if (-not (Test-Path "$PastaCodeGraph\.env")) {
            $e = (Get-Content "$Repo\codegraph\.env.exemplo" -Raw -Encoding UTF8) -replace '__PASTA_PROJETO__', ($PastaProjeto -replace '\\', '/') -replace '__PASTA_JARVIS__', ($PastaJarvis -replace '\\', '/')
            [IO.File]::WriteAllText("$PastaCodeGraph\.env", $e, (New-Object Text.UTF8Encoding($false)))
        }
        docker compose -f "$PastaCodeGraph\docker-compose.yml" up -d --build
    } 'copiar codegraph\, criar .env, docker compose up (codegraph)'
}

# ------------------------------------------------------------------ 8. partida automática
if (-not $SemTarefa) {
    Write-Passo 8 'Partida automática no login (tarefa JarvisShow)'
    Invoke-Etapa {
        $acao = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PastaJarvis\iniciar-tudo.ps1`""
        $gat = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME; $gat.Delay = 'PT45S'
        $cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
        Register-ScheduledTask -TaskName 'JarvisShow' -Action $acao -Trigger $gat -Settings $cfg -Description 'Jarvis Imobi: Docker, containers e Jarvis em ordem' -Force | Out-Null
    } 'registrar a tarefa JarvisShow → iniciar-tudo.ps1'
}

# ------------------------------------------------------------------ 9. conferência final
Write-Passo 9 'Conferência final (containers saudáveis, tela e navegador)'
Invoke-Etapa { Invoke-Conferencia } 'esperar jarvis-hud, habblaud e codegraph saudáveis; testar :8765 e :9333'

Write-Host "`n=== Pronto ===" -ForegroundColor Green
Write-Host @"
Próximos passos (só você pode fazer):
  1. claude auth login                      (login da assinatura do Claude Code)
  2. Edite $PastaJarvis\voz\config.local.env (empresa, cidade, frase de ativação, sistemas)
  3. $PastaJarvis\jarvis-voz.cmd             (abre o Jarvis já ativo)  ·  tela: http://localhost:8765
  4. Na tela, painel Navegador → 🔑 Login: a janela real do Chrome aparece para você entrar nos sistemas
Habblaud: http://localhost:4747   ·   Mapa do código: $PastaCodeGraph\mapa\index.html
Conferir de novo depois: .\instalar.ps1 -Conferir
"@
