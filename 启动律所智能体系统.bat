@echo off
echo Starting Ollama (if not running)...
start "" /B ollama serve >nul 2>&1
timeout /t 2 /nobreak >nul

echo Starting FastAPI Backend (port 8010)...
start "LawFirm-Backend" cmd /k "cd /d %~dp0backend && C:\ProgramData\anaconda3\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload"

echo Starting Vue 3 Frontend (port 5173)...
start "LawFirm-Frontend" cmd /k "cd /d %~dp0frontend && "C:\Program Files\nodejs\npm.cmd" run dev"

echo.
echo System started! Opening http://localhost:5173 ...
timeout /t 3 /nobreak >nul
start http://localhost:5173
echo Demo accounts: client_demo/client123  L001/lawyer123  admin/admin123
pause
