@echo off
set "ROOT=C:\Users\alpha\taiwan-wargame"

echo Starting Backend (port 8000)...
start "Backend :8000" cmd /k "cd /d %ROOT% && call venv\Scripts\activate.bat && uvicorn backend.main:app --reload --port 8000"

timeout /t 4 /nobreak > nul

echo Starting Frontend (port 5173)...
start "Frontend :5173" cmd /k "cd /d %ROOT%\frontend && npm run dev"

timeout /t 6 /nobreak > nul

echo Opening browser...
start "" http://localhost:5173
start "" http://localhost:8000/docs

echo.
echo Backend  : http://localhost:8000
echo Frontend : http://localhost:5173
echo API Docs : http://localhost:8000/docs
echo.
pause
