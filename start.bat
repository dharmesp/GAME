@echo off
cd /d "%~dp0"
title Mehfil - keep this window open while you play
if not exist ".venv\Scripts\python.exe" call "%~dp0setup.bat" /q
if not exist ".venv\Scripts\python.exe" goto end
".venv\Scripts\python.exe" server.py
:end
pause
