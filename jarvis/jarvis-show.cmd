@echo off
rem Jarvis Imobi: Jarvis em espera. 2 palmas + frase de ativacao (JARVIS_SENHA) = ativa
cd /d C:\jarvis
"C:\jarvis\.venv\Scripts\python.exe" voz\jarvis_claude.py --palmas %*
if errorlevel 1 pause
