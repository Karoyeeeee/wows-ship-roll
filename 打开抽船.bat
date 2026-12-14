@echo off
chcp 65001 >nul
setlocal

set "APP_DIR=%~dp0"
set "PY="
if defined WOWS_ROLL_PYTHON if exist "%WOWS_ROLL_PYTHON%" set "PY=%WOWS_ROLL_PYTHON%"
if not defined PY if exist "%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" set "PY=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
if not defined PY (
  for /f "delims=" %%P in ('where python.exe 2^>nul') do (
    if not defined PY set "PY=%%P"
  )
)

if not exist "%PY%" (
  echo [auto-update] Python runtime not found; opening the tool without checking.
  goto launch
)

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

echo [auto-update] checking database version...
"%PY%" "%APP_DIR%src\auto_update.py" --once --spawn-watcher

:launch
start "" "%APP_DIR%index.html"
endlocal
