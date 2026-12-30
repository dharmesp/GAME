@echo off
cd /d "%~dp0"
title Dhabadhabi - keep this window open while you play
if not exist ".venv\Scripts\python.exe" call "%~dp0setup.bat" /q
if not exist ".venv\Scripts\python.exe" goto end
set "MPORT=8000"
if defined PORT set "MPORT=%PORT%"

rem If something is already using the port (usually an older Dhabadhabi window), close it first.
rem Rooms are saved every 2 seconds, so nothing is lost.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=%MPORT%; $busy={ Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue }; foreach($i in @(& $busy | Select-Object -ExpandProperty OwningProcess -Unique | Where-Object { $_ -gt 0 })){ $pr=Get-Process -Id $i -ErrorAction SilentlyContinue; if($pr){ Write-Host ('  Port '+$p+' is in use by '+$pr.ProcessName+' (PID '+$i+'). Closing it...'); Stop-Process -Id $i -Force -ErrorAction SilentlyContinue } }; for($n=0; (& $busy) -and $n -lt 40; $n++){ Start-Sleep -Milliseconds 250 }; if(& $busy){ Write-Host ('  Port '+$p+' is still busy. Close the program using it and try again.'); exit 1 }"
if errorlevel 1 goto end

".venv\Scripts\python.exe" server.py
:end
pause
