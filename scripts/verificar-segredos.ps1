<#
.SYNOPSIS
  Confere os arquivos do repositório antes de publicar: nenhum .env, chave, token, e-mail pessoal ou CPF.
  Termos extras da sua instalação (nome da empresa, cidade, pessoas) podem ficar FORA do repositório, em
  %USERPROFILE%\.jarvis-imobi-termos.txt (um termo por linha); o script também procura por eles.
  Sai com código 1 se achar algo.
#>
param([string]$Pasta = (Split-Path $PSScriptRoot -Parent))

$ErrorActionPreference = 'Stop'
Push-Location $Pasta
try {
    $arquivos = @(git ls-files --cached --others --exclude-standard)
    $achados = @()

    foreach ($a in $arquivos) {
        if ($a -match '(^|/)(\.env(\..+)?|[^/]+\.env|config\.local\.env)$' -and $a -notmatch '\.exemplo$|exemplo\.env$') {
            $achados += "arquivo proibido: $a"
        }
        if ($a -match '(^|/)(perfil-[^/]+|rostos|capturas|locutores|backup-[^/]+)/') { $achados += "pasta de dados pessoais: $a" }
    }

    $padroes = @{
        'chave Anthropic' = 'sk-ant-[A-Za-z0-9_-]{10,}'
        'chave OpenAI'    = 'sk-(proj-)?[A-Za-z0-9]{20,}'
        'token GitHub'    = 'gh[pousr]_[A-Za-z0-9]{20,}'
        'chave AWS'       = 'AKIA[0-9A-Z]{16}'
        'JWT'             = 'eyJhbGciOi[A-Za-z0-9_-]{10,}'
        'chave privada'   = '-----BEGIN [A-Z ]*PRIVATE KEY-----'
        'CPF'             = '\b\d{3}\.\d{3}\.\d{3}-\d{2}\b'
        'e-mail'          = '[A-Za-z0-9._%+-]+@(gmail|hotmail|outlook|yahoo|icloud|live)\.[a-z.]+'
    }
    $termos = @()
    $extra = Join-Path $env:USERPROFILE '.jarvis-imobi-termos.txt'
    if (Test-Path $extra) { $termos = Get-Content $extra -Encoding UTF8 | Where-Object { $_.Trim() -and -not $_.StartsWith('#') } }
    # O endereço público do próprio repositório (github.com/<conta>/<repo>) pode aparecer na documentação;
    # fora desse endereço exato, o nome da conta continua sendo procurado como termo da instalação.
    $proprio = ''
    $origem = git remote get-url origin 2>$null
    if ($origem -match 'github\.com[:/]([^/]+/[^/.]+?)(\.git)?$') { $proprio = 'github.com/' + $Matches[1] }

    foreach ($a in $arquivos) {
        if (-not (Test-Path $a -PathType Leaf)) { continue }
        if ($a -match '\.(png|jpg|jpeg|gif|wav|mp3|ico|woff2?)$') { continue }
        $t = [IO.File]::ReadAllText((Resolve-Path $a))
        foreach ($k in $padroes.Keys) {
            if ($t -match $padroes[$k]) { $achados += "$k em $a" }
        }
        if ($proprio) {
            $t = [regex]::Replace($t, [regex]::Escape($proprio), 'github.com/REPOSITORIO', 'IgnoreCase')
            # badges usam img.shields.io/github/.../<conta>/<repo>
            $t = [regex]::Replace($t, [regex]::Escape($proprio.Substring(11)) + '(?=[/?#)"\s]|$)', 'REPOSITORIO', 'IgnoreCase')
        }
        foreach ($termo in $termos) {
            if ($t.IndexOf($termo.Trim(), [StringComparison]::OrdinalIgnoreCase) -ge 0) { $achados += "termo da instalação em $a" }
        }
    }

    if ($achados) {
        Write-Host 'NÃO PUBLIQUE: encontrei' -ForegroundColor Red
        $achados | Sort-Object -Unique | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
        exit 1
    }
    Write-Host ("OK: {0} arquivos conferidos, nada sensível." -f $arquivos.Count) -ForegroundColor Green
}
finally { Pop-Location }
