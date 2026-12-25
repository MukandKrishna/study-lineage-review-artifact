@echo off
setlocal
cd /d "%~dp0"
set PYTHONUNBUFFERED=1
if not defined OPENAI_API_KEY (
  echo OPENAI_API_KEY is not set. Use your existing secure environment before launching.
  goto finish
)
python -m unittest -q test_api_offline
if errorlevel 1 goto finish
python -u run_api.py run --effort both --stage all --approve
if errorlevel 1 echo Run stopped with an error. Inspect the terminal and results before resuming.
:finish
echo.
echo Terminal stays open. Press a key only when you want to close this launcher.
pause
