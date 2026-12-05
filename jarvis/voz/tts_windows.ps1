# Jarvis Imobi · servidor de voz do Windows para o Jarvis (fica aberto, sem custo de partida).
# Entrada (stdin), uma linha por fala:  <texto em base64 UTF-8><TAB><caminho do .wav>
# Saída (stdout): "ok <caminho>" ou "erro <mensagem>"
# Voz: $env:JARVIS_VOZ_WINDOWS (padrão "Daniel"; também "Maria"). Usa as vozes OneCore (WinRT);
# se falhar, usa a voz SAPI "Microsoft Maria Desktop".
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$voz = if ($env:JARVIS_VOZ_WINDOWS) { $env:JARVIS_VOZ_WINDOWS } else { 'Daniel' }
$rate = if ($env:JARVIS_VOZ_VELOCIDADE) { [double]$env:JARVIS_VOZ_VELOCIDADE } else { 1.05 }

$winrt = $null
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
    $null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
    $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
    function Wait-Op($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $null = $task.Wait(-1); $task.Result }
    $winrt = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
    $v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -like "*$voz*" -and $_.Language -like 'pt*' } | Select-Object -First 1
    if (-not $v) { $v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -like 'pt*' } | Select-Object -First 1 }
    $winrt.Voice = $v
    try { $winrt.Options.SpeakingRate = $rate } catch {}
} catch { $winrt = $null }

$sapi = $null
if (-not $winrt) {
    Add-Type -AssemblyName System.Speech
    $sapi = New-Object System.Speech.Synthesis.SpeechSynthesizer
    try { $sapi.SelectVoice('Microsoft Maria Desktop') } catch {}
}
$nome = if ($winrt) { $winrt.Voice.DisplayName } else { 'Microsoft Maria Desktop (SAPI)' }
[Console]::Out.WriteLine("pronto $nome"); [Console]::Out.Flush()

while ($true) {
    $line = [Console]::In.ReadLine()
    if ($null -eq $line) { break }
    try {
        $b64, $out = $line -split "`t", 2
        $text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
        if ($winrt) {
            $stream = Wait-Op ($winrt.SynthesizeTextToStreamAsync($text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
            $size = [uint32]$stream.Size
            $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
            $null = Wait-Op ($reader.LoadAsync($size)) ([uint32])
            $bytes = New-Object byte[] $size
            $reader.ReadBytes($bytes)
            [IO.File]::WriteAllBytes($out, $bytes)
            $reader.Dispose(); $stream.Dispose()
        } else {
            $sapi.SetOutputToWaveFile($out); $sapi.Speak($text); $sapi.SetOutputToNull()
        }
        [Console]::Out.WriteLine("ok $out")
    } catch {
        [Console]::Out.WriteLine("erro $($_.Exception.Message -replace '\s+',' ')")
    }
    [Console]::Out.Flush()
}
