<#
.SYNOPSIS
  Jarvis Imobi · instala a infraestrutura completa de uma vez (Windows 10/11).

.DESCRIPTION
  1. Programas base pelo winget (só os que faltam): Git, Python 3.13, uv, Node.js LTS, Docker Desktop
  2. Claude Code (npm) · o login da assinatura é você quem faz depois (claude auth login)
  3. Jarvis: OpenJarvis (commit fixo) + a voz/tela/visão deste repositório em $PastaJarvis
  4. Tela do Jarvis (HUD) no Docker · http://localhost:8765
  5. Habblaud (escritório virtual) no Docker · http://localhost:4747
  6. CodeGraph (memória de código do Claude) no Docker, sem rede
  7. Partida automática no login do Windows (tarefa JarvisShow → iniciar-tudo.ps1)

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
    [switch]$SemTarefa
)

$ErrorActionPreference = 'Stop'
$Repo = $PSScriptRoot
$Versoes = @{
    OpenJarvisRepo = 'https://github.com/open-jarvis/OpenJarvis.git'
    OpenJarvisCommit = '22dd2dbf'
    HabblaudRepo = 'https://github.com/marmottajr/habblaud.git'
    HabblaudCommit = 'faa1a01'      # v1.0.3 + habblaud/habblaud-imobi.patch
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
Invoke-Etapa { docker compose -f "$PastaJarvis\voz\docker-compose.yml" up -d --build } 'docker compose up (jarvis-hud)'

# ------------------------------------------------------------------ 6. Habblaud
if (-not $SemHabblaud) {
    Write-Passo 6 "Habblaud em $PastaHabblaud · http://localhost:4747"
    Invoke-Etapa {
        if (-not (Test-Path "$PastaHabblaud\.git")) {
            git clone $Versoes.HabblaudRepo $PastaHabblaud
            git -C $PastaHabblaud checkout -q -B imobi $Versoes.HabblaudCommit
            git -C $PastaHabblaud apply --whitespace=nowarn "$Repo\habblaud\habblaud-imobi.patch"
        } else {
            Write-Aviso "$PastaHabblaud já existe: mantive como está (o patch não foi reaplicado)."
        }
        New-Item -ItemType Directory -Force "$PastaHabblaud\scripts\vazio" | Out-Null
        if (-not (Test-Path "$PastaHabblaud\.env")) {
            $host_ = $PastaProjeto -replace '\\', '/'
            $env_ = (Get-Content "$Repo\habblaud\.env.exemplo" -Raw -Encoding UTF8) -replace '__PASTA_PROJETO__', $host_
            [IO.File]::WriteAllText("$PastaHabblaud\.env", $env_, (New-Object Text.UTF8Encoding($false)))
        }
        Push-Location $PastaHabblaud; npm ci; npm run docker:up; Pop-Location
    } "clonar Habblaud @$($Versoes.HabblaudCommit), aplicar patch, .env, npm ci, npm run docker:up"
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

Write-Host "`n=== Pronto ===" -ForegroundColor Green
Write-Host @"
Próximos passos (só você pode fazer):
  1. claude auth login                      (login da assinatura do Claude Code)
  2. Edite $PastaJarvis\voz\config.local.env (empresa, cidade, frase de ativação, sistemas)
  3. $PastaJarvis\jarvis-voz.cmd             (abre o Jarvis já ativo)  ·  tela: http://localhost:8765
Habblaud: http://localhost:4747   ·   Mapa do código: $PastaCodeGraph\mapa\index.html
"@
