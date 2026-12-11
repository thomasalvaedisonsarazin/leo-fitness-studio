@echo off
rem Leo Fitness Studio check-in: starts the app and opens the entrance screen full-screen.
rem Staff: press Alt+F4 to close the full-screen browser.
cd /d "%~dp0"

rem Already running? Just open the screen.
powershell -NoProfile -Command "try { Invoke-WebRequest http://127.0.0.1:8000/health -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if %errorlevel%==0 goto open

start "Leo Check-in (keep this open)" /min ".venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

rem Wait up to 60 seconds for the app to be ready.
powershell -NoProfile -Command "for ($i = 0; $i -lt 60; $i++) { try { Invoke-WebRequest http://127.0.0.1:8000/health -UseBasicParsing -TimeoutSec 1 | Out-Null; exit 0 } catch { Start-Sleep 1 } }; exit 1"
if not %errorlevel%==0 (
  echo The Leo app did not start. Please call support.
  pause
  exit /b 1
)

:open
start "" msedge --kiosk "http://127.0.0.1:8000/kiosk" --edge-kiosk-type=fullscreen --no-first-run
