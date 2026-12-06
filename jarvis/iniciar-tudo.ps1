# Jarvis Imobi · partida do computador em ordem (tarefa agendada "JarvisShow", no login do usuario)
#   1) espera o Docker Desktop ligar
#   2) garante os containers (tela do Jarvis, Habblaud, CodeGraph) e espera ficarem saudáveis
#   3) espera o PC sossegar (processador abaixo de 70%) para não travar
#   4) só então abre o Jarvis (modo espera: 2 palmas + senha, ou o botão Ativar na tela)
# Registro de cada etapa: C:\jarvis\voz\capturas\partida.log

$ErrorActionPreference = 'Continue'
$log = 'C:\jarvis\voz\capturas\partida.log'
function Write-Etapa($msg) { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format 'dd/MM HH:mm:ss'), $msg) -Encoding utf8 }

Write-Etapa '--- partida do computador ---'

# 1) Docker Desktop (abre sozinho pelo "Executar ao iniciar"; se não, abrimos)
#    Se os containers rodarem em outro PC (docker context remoto, via SSH), o Docker Desktop daqui
#    não é aberto: só abrimos quando o contexto atual for o local.
$docker = 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
$contexto = docker context show 2>$null
Write-Etapa "contexto do Docker: $contexto"
if ($contexto -in @('default', 'desktop-linux') -and -not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue) -and (Test-Path $docker)) {
    Start-Process $docker
    Write-Etapa 'Docker Desktop aberto'
}
$ok = $false
$relogio = [Diagnostics.Stopwatch]::StartNew()
while ($relogio.Elapsed.TotalMinutes -lt 5) {   # até 5 min de relógio (no Docker remoto cada tentativa pode levar ~30 s)
    docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep 5
}
Write-Etapa ("Docker pronto: {0}" -f $ok)

# 2) containers (todos com restart unless-stopped; aqui só garantimos e esperamos a saúde)
$containers = @('jarvis-hud', 'habblaud', 'codegraph')
if ($ok) {
    foreach ($c in $containers) {
        $estado = docker inspect -f '{{.State.Status}}' $c 2>$null
        if ($estado -and $estado -ne 'running') { docker start $c 2>$null | Out-Null; Write-Etapa "container $c iniciado" }
    }
    for ($i = 0; $i -lt 60; $i++) {      # até 5 min (o codegraph só fica "healthy" ~2 min depois de subir)
        $faltam = @()
        foreach ($c in $containers) {
            $s = docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $c 2>$null
            if ($s -and $s -ne 'healthy' -and $s -ne 'running') { $faltam += "$c=$s" }
        }
        if ($faltam.Count -eq 0) { break }
        Start-Sleep 5
    }
    Write-Etapa ("containers: " + (($containers | % { "$_=" + (docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $_ 2>$null) }) -join ', '))
}

# 3) espera o PC sossegar (OneDrive, Google Drive, Edge e Discord também abrem no login)
for ($i = 0; $i -lt 24; $i++) {          # até 2 min
    $cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
    if ($cpu -lt 70) { break }
    Start-Sleep 5
}
Write-Etapa ("processador em {0}% — abrindo o Jarvis" -f $cpu)

# 4) Jarvis (só uma cópia: o próprio Jarvis recusa abrir duas vezes)
Start-Process -FilePath 'C:\jarvis\.venv\Scripts\python.exe' -ArgumentList 'voz\jarvis_claude.py', '--palmas' `
    -WorkingDirectory 'C:\jarvis' -WindowStyle Minimized
Write-Etapa 'Jarvis aberto (modo espera: 2 palmas + senha, ou Ativar na tela)'
