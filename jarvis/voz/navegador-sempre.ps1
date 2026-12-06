# Navegador do Jarvis "sempre ligado" (Google Chrome)
# Mantém um Chrome aberto o tempo todo, com perfil próprio em voz\perfil-chrome (onde ficam os logins).
# - Janela REAL (não é headless), posicionada fora da tela: portais, bancos e Google não veem "robô".
#   O botão "janela real" na tela do Jarvis traz a janela para o monitor, para fazer login à mão.
# - Sem sinais de automação (--disable-blink-features=AutomationControlled) e com o User-Agent normal do Chrome.
# - "Continuar de onde parou": guarda os cookies de sessão e reabre as abas.
# - Porta de controle 9333 só em 127.0.0.1, e só aceita a tela do Jarvis (localhost:8765) como origem web.
#   O Jarvis (jarvis_mcp.py), o Claude Code e os agentes se conectam por ela.
# Roda pela tarefa agendada "JarvisNavegador" (ao entrar no Windows). Se o Chrome cair, abre de novo em até 15 s.
$ErrorActionPreference = 'Continue'
$aqui   = Split-Path -Parent $MyInvocation.MyCommand.Path
$perfil = Join-Path $aqui 'perfil-chrome'
$log    = Join-Path $aqui 'capturas\navegador-sempre.log'
$py     = Join-Path (Split-Path -Parent $aqui) '.venv\Scripts\python.exe'
$porta  = 9333
$chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
            "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
            "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1

function Escrever($t) { "$(Get-Date -Format 'dd/MM HH:mm:ss') $t" | Add-Content -LiteralPath $log -Encoding utf8 }

# "Continuar de onde parou" + saída limpa (sem o aviso "restaurar páginas?"). Só com o Chrome fechado.
$ajusta = @'
import json, sys, pathlib
p = pathlib.Path(sys.argv[1]) / "Default" / "Preferences"
if p.exists():
    d = json.loads(p.read_text(encoding="utf-8"))
    d.setdefault("session", {})["restore_on_startup"] = 1
    d.setdefault("profile", {})["exit_type"] = "Normal"
    d["profile"]["exited_cleanly"] = True
    p.write_text(json.dumps(d), encoding="utf-8")
'@

function NoAr {
    try { Invoke-WebRequest "http://127.0.0.1:$porta/json/version" -UseBasicParsing -TimeoutSec 3 | Out-Null; $true } catch { $false }
}

if (-not $chrome) { Escrever 'Chrome não encontrado'; exit 1 }
Escrever "vigia iniciado (Chrome: $chrome)"
while ($true) {
    if (-not (NoAr)) {
        if (Test-Path $py) { $ajusta | & $py - $perfil 2>$null }
        Escrever 'abrindo o Chrome sempre ligado'
        Start-Process -FilePath $chrome -ArgumentList @(
            "--remote-debugging-port=$porta", '--remote-debugging-address=127.0.0.1',
            '--remote-allow-origins=http://localhost:8765,http://127.0.0.1:8765',
            "--user-data-dir=$perfil", '--disable-blink-features=AutomationControlled',
            '--window-position=-32000,-32000', '--window-size=1300,900', '--lang=pt-BR',
            '--no-first-run', '--no-default-browser-check', '--restore-last-session',
            # janela fora da tela continua desenhando (senão a imagem ao vivo congela)
            '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
            '--disable-background-timer-throttling', '--disable-features=CalculateNativeWinOcclusion')
        Start-Sleep 8
        if (NoAr) { Escrever 'Chrome no ar' } else { Escrever 'Chrome não respondeu (perfil em uso?)' }
    }
    Start-Sleep 15
}
