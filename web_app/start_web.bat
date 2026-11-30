@echo off
cd /d "%~dp0"
set "PY_EXE="
if exist "paths_config.json" (
  for /f "usebackq delims=" %%I in (`powershell -NoProfile -Command "$c = Get-Content 'paths_config.json' -Raw | ConvertFrom-Json; if ($c.comfy_python) { $c.comfy_python }"`) do set "PY_EXE=%%I"
)
if not defined PY_EXE set "PY_EXE=python"
start "" http://127.0.0.1:8788
"%PY_EXE%" -X utf8 "%~dp0server.py"
pause
