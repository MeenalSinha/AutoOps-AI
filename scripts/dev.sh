#!/usr/bin/env bash
# AutoOps AI - Local Development (without Docker)
# Requires: Python 3.11+, Node.js 18+
set -euo pipefail

cd "$(dirname "$0")/.."

echo "=============================="
echo " AutoOps AI — Local Dev Mode"
echo "=============================="
echo ""

# Backend setup
echo "[1/4] Setting up Python virtual environment..."
cd backend

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  Created venv"
fi

source venv/bin/activate

pip install -q --upgrade pip
pip install -q -r requirements.txt

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo ""
    echo "  Created backend/.env"
    echo "  ACTION REQUIRED: Set ANTHROPIC_API_KEY in backend/.env"
    echo ""
fi

# Warn if key not set
KEY=$(grep -E "^ANTHROPIC_API_KEY=" .env 2>/dev/null | cut -d= -f2 | tr -d '"' | tr -d "'" || echo "")
if [ -z "$KEY" ] || [ "$KEY" = "your_anthropic_api_key_here" ]; then
    echo "  WARNING: ANTHROPIC_API_KEY not set — LLM calls will fail"
    echo "  Set it in backend/.env and restart"
    echo ""
fi

echo "[2/4] Starting backend on http://localhost:8000 ..."
uvicorn main:app --reload --host 127.0.0.1 --port 8000 --log-level info &
BACKEND_PID=$!

cd ..

# Frontend setup
echo "[3/4] Installing frontend dependencies..."
cd frontend
npm install --silent

echo "[4/4] Starting frontend on http://localhost:3000 ..."
VITE_API_URL=http://localhost:8000 npm run dev &
FRONTEND_PID=$!

cd ..

echo ""
echo "=============================="
echo " AutoOps AI running!"
echo "=============================="
echo ""
echo "  Frontend:  http://localhost:3000"
echo "  Backend:   http://localhost:8000"
echo "  API Docs:  http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services."
echo ""

cleanup() {
    echo ""
    echo "Stopping services..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
    deactivate 2>/dev/null || true
    exit 0
}

trap cleanup SIGINT SIGTERM
wait
