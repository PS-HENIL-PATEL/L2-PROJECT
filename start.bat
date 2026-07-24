@echo off
echo ========================================
echo Starting MCP Nexus Local Environment
echo ========================================
echo.

REM --- Ollama GPU Fix ---
REM Force Ollama to use CPU-only mode to avoid "Unable to init instance" crashes
REM on machines with incompatible integrated GPUs (Intel UHD 620, etc.)
set CUDA_VISIBLE_DEVICES=-1
set OLLAMA_NUM_GPU=0

REM Start Ollama in the background (if installed) for local LLM fallback
echo Checking for Ollama...
where ollama >nul 2>&1
if errorlevel 1 goto no_ollama

echo Starting Ollama (CPU-only mode)...
start "Ollama" /MIN ollama serve
timeout /t 3 /nobreak >nul
goto start_servers

:no_ollama
echo [!] Ollama not found. Local LLM fallback will be unavailable.

:start_servers
echo Starting MCP Backend Servers (Finance, Weather, Database, GitHub, Web Search)...
start "MCP Servers" .\venv\Scripts\python.exe scripts\start_servers.py

REM Give MCP servers time to start before the API server tries to connect
echo Waiting for MCP servers to initialize...
timeout /t 2 /nobreak >nul

echo Starting FastAPI API Server...
.\venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8080 --reload --reload-dir app --reload-dir frontend
