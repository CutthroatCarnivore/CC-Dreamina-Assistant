@echo off
rem Windows: double-click me
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (where python >nul 2>nul && set PY=python)
if not defined PY (
  echo Python is missing. Get it at https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul || (
  echo FFmpeg is missing. Installing it with winget.
  winget install --id Gyan.FFmpeg -e
  echo Close this window and double-click Start.bat again.
  pause
  exit /b 1
)
%PY% -m ccda start
pause
