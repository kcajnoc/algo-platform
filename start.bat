@echo off
echo Starting AlphaTest...
echo.

start "AlphaTest Backend" cmd /k "cd /d %~dp0backend && venv\Scripts\activate && uvicorn main:app --host 0.0.0.0 --port 8000 --reload"

timeout /t 2 /nobreak >nul

start "AlphaTest Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Backend : http://localhost:8000
echo Frontend: http://localhost:5173
echo.
