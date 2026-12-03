@echo off
setlocal EnableExtensions
title MacroCompass (Edicion Growth & Tech)

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"
set "BACKEND_PORT=8000"
set "FRONTEND_PORT=3000"

echo ============================================================
echo   MacroCompass (Edicion Growth ^& Tech) - Arranque Local
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] No se encontro Python. Instala Python 3.11+ y marca "Add Python to PATH".
  pause
  exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
  echo [ERROR] No se encontro Node.js/npm. Instala Node.js 20+ desde https://nodejs.org
  pause
  exit /b 1
)

if not exist "%ROOT_DIR%.env" (
  echo [INFO] No existe .env en la raiz: arrancando en modo FRED CSV publico.
  echo        Opcional: copia .env.example a .env y anade tu FRED_API_KEY para 10+ anos en credito.
  echo.
)

if not exist "%BACKEND_DIR%\.venv\Scripts\uvicorn.exe" (
  echo [SETUP] Creando entorno Python en backend\.venv ^(solo la primera vez^)...
  python -m venv "%BACKEND_DIR%\.venv"
  "%BACKEND_DIR%\.venv\Scripts\python.exe" -m pip install --upgrade pip
  "%BACKEND_DIR%\.venv\Scripts\pip.exe" install -r "%BACKEND_DIR%\requirements.txt"
)

if not exist "%FRONTEND_DIR%\node_modules" (
  echo [SETUP] Instalando dependencias del frontend ^(solo la primera vez^)...
  pushd "%FRONTEND_DIR%"
  call npm install
  popd
)

echo [1/2] Arrancando Backend FastAPI en puerto %BACKEND_PORT%...
start "MacroCompass Backend (:%BACKEND_PORT%)" cmd /k "cd /d "%BACKEND_DIR%" && .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port %BACKEND_PORT%"

echo [2/2] Arrancando Frontend Next.js en puerto %FRONTEND_PORT%...
start "MacroCompass Frontend (:%FRONTEND_PORT%)" cmd /k "cd /d "%FRONTEND_DIR%" && set NEXT_PUBLIC_API_URL=http://localhost:%BACKEND_PORT% && npm run dev -- --port %FRONTEND_PORT%"

echo.
echo Esperando 6 segundos para abrir el navegador automaticamente...
timeout /t 6 /nobreak >nul
start "" "http://localhost:%FRONTEND_PORT%"

echo.
echo MacroCompass iniciado en http://localhost:%FRONTEND_PORT%
echo Para detenerlo, cierra las ventanas de Backend y Frontend.
pause
