@echo off
setlocal
cd /d "%~dp0"
title Dhabadhabi setup
echo.
echo   Setting up Dhabadhabi...
echo.
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=python"
if not defined PY goto nopython

if exist ".venv\Scripts\python.exe" ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul && goto ready
echo   Creating the virtual environment in .venv
%PY% -m venv --clear .venv
if errorlevel 1 goto failed

:ready
".venv\Scripts\python.exe" -c "import server; print('  Ready:', len(server.GAMES), 'games and', len(server.load_avatars()), 'stars found.')"
if errorlevel 1 goto failed
echo.
echo   Setup is done. Double-click start.bat to play.
echo   If Windows asks about the firewall, allow Private networks so phones can join.
echo.
if /i not "%~1"=="/q" pause
exit /b 0

:nopython
echo   Python 3.9 or newer was not found.
echo   Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
echo   Then run setup.bat again.
if /i not "%~1"=="/q" pause
exit /b 1

:failed
echo.
echo   Setup did not finish. The message above says why.
if /i not "%~1"=="/q" pause
exit /b 1
