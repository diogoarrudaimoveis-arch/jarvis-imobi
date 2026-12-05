@echo off
rem Jarvis Imobi: mostra o volume do microfone para ajustar as palmas
cd /d C:\jarvis
"C:\jarvis\.venv\Scripts\python.exe" voz\jarvis_show.py --calibrar %*
pause
