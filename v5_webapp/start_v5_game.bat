@echo off
chcp 65001 >nul
echo Starting Greystone Manor V5 (Real MR-Mem Local Server)...
where py >nul 2>nul
if %errorlevel%==0 (
  py -3.12 -c "import sys" >nul 2>nul
  if %errorlevel%==0 (
    start "" http://127.0.0.1:8765
    py -3.12 "%~dp0server.py" --host 127.0.0.1 --port 8765
    goto :done
  )
  start "" http://127.0.0.1:8765
  py -3 "%~dp0server.py" --host 127.0.0.1 --port 8765
  goto :done
)
start "" http://127.0.0.1:8765
python "%~dp0server.py" --host 127.0.0.1 --port 8765
:done
pause
