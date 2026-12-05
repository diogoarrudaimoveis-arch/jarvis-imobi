@echo off
rem Jarvis Imobi: Jarvis ja ativo (sem palmas), com vinheta, saudacao e comandos
cd /d C:\jarvis
"C:\jarvis\.venv\Scripts\python.exe" voz\jarvis_claude.py %*
if errorlevel 1 pause
