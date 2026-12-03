#!/usr/bin/env bash
# ==============================================================================
# MacroCompass (Edición Growth & Tech) — Arranque rápido en 1 clic (macOS/Linux)
# ==============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

echo "============================================================"
echo "  MacroCompass (Edición Growth & Tech) · Arranque Local"
echo "============================================================"

# 1. Comprobar requisitos básicos
if ! command -v python3 >/dev/null 2>&1; then
  echo "❌ No se encontró python3. Instálalo (Python 3.11+) y vuelve a ejecutar."
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "❌ No se encontró npm/Node.js. Instala Node.js 20+ y vuelve a ejecutar."
  exit 1
fi

# 2. Aviso sobre .env
if [ ! -f "$ROOT_DIR/.env" ]; then
  echo "ℹ️  No existe .env en la raíz: arrancando en modo FRED CSV público."
  echo "   (Opcional: ejecuta 'cp .env.example .env' y añade tu FRED_API_KEY para 10+ años en crédito)."
fi

# 3. Preparar virtualenv y dependencias de backend si faltan
if [ ! -x "$BACKEND_DIR/.venv/bin/uvicorn" ]; then
  echo "📦 Preparando entorno Python en backend/.venv (solo la primera vez)..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$BACKEND_DIR/.venv/bin/pip" install --upgrade pip -q
  "$BACKEND_DIR/.venv/bin/pip" install -r "$BACKEND_DIR/requirements.txt"
fi

# 4. Instalar dependencias de frontend si faltan
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "📦 Instalando dependencias del frontend (solo la primera vez)..."
  (cd "$FRONTEND_DIR" && npm install)
fi

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  echo "🛑 Deteniendo MacroCompass..."
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null || true
  [ -n "$BACKEND_PID" ] && kill "$BACKEND_PID" 2>/dev/null || true
  wait 2>/dev/null || true
  echo "✅ Servicios detenidos."
}
trap cleanup INT TERM EXIT

# 5. Arrancar Backend FastAPI
echo "🚀 Arrancando Backend FastAPI en puerto $BACKEND_PORT..."
(
  cd "$BACKEND_DIR"
  exec "$BACKEND_DIR/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port "$BACKEND_PORT"
) &
BACKEND_PID=$!

# 6. Arrancar Frontend Next.js
echo "🚀 Arrancando Frontend Next.js en puerto $FRONTEND_PORT..."
(
  cd "$FRONTEND_DIR"
  export NEXT_PUBLIC_API_URL="http://localhost:${BACKEND_PORT}"
  exec npm run dev -- --port "$FRONTEND_PORT"
) &
FRONTEND_PID=$!

# 7. Esperar a que el frontend responda y abrir navegador automáticamente
APP_URL="http://localhost:${FRONTEND_PORT}"
echo "⏳ Esperando a que el dashboard esté listo en $APP_URL ..."
for _ in $(seq 1 45); do
  if curl -s -o /dev/null "$APP_URL" 2>/dev/null; then
    break
  fi
  sleep 1
done

echo "✅ MacroCompass listo en: $APP_URL"
echo "   (Pulsa Ctrl+C en esta ventana para detener ambos servicios)"

if command -v open >/dev/null 2>&1; then
  open "$APP_URL" >/dev/null 2>&1 || true
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$APP_URL" >/dev/null 2>&1 || true
fi

wait
