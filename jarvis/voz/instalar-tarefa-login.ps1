# Jarvis Imobi · tarefa "JarvisShow": em todo login, o Jarvis fica em ESPERA (2 palmas + senha ativam).
# Desfazer: Unregister-ScheduledTask -TaskName JarvisShow -Confirm:$false
$action  = New-ScheduledTaskAction -Execute 'C:\jarvis\.venv\Scripts\python.exe' -Argument 'voz\jarvis_claude.py --palmas' -WorkingDirectory 'C:\jarvis'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$trigger.Delay = 'PT45S'   # dá tempo do Docker Desktop subir
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'JarvisShow' -Action $action -Trigger $trigger -Settings $set -Description 'Jarvis (Jarvis Imobi): espera 2 palmas + senha de voz' -Force | Out-Null
"Tarefa JarvisShow atualizada (todo login de $env:USERNAME, modo espera)."