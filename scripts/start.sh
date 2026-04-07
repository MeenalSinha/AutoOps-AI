#!/usr/bin/env bash
# AutoOps AI - Docker Compose Quick Start
set -euo pipefail

BOLD='\033[1m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BOLD}=============================="
echo -e " AutoOps AI — Production Start"
echo -e "==============================${NC}"

# Must be run from repo root
cd "$(dirname "$0")/.."

# Check .env
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}No .env found. Creating from .env.example...${NC}"
    cp .env.example .env
    echo -e "${RED}ACTION REQUIRED: Set ANTHROPIC_API_KEY in .env then re-run.${NC}"
    echo ""
    echo "  nano .env"
    echo ""
    exit 1
fi

# Validate API key is set
ANTHROPIC_KEY=$(grep -E "^ANTHROPIC_API_KEY=" .env | cut -d= -f2 | tr -d '"' | tr -d "'")
if [ -z "$ANTHROPIC_KEY" ] || [ "$ANTHROPIC_KEY" = "your_anthropic_api_key_here" ]; then
    echo -e "${RED}ERROR: ANTHROPIC_API_KEY is not set in .env${NC}"
    echo "  Get your key from: https://console.anthropic.com"
    echo "  Then set it:  nano .env"
    exit 1
fi

# Check Docker
if ! command -v docker &>/dev/null; then
    echo -e "${RED}ERROR: Docker is not installed.${NC}"
    echo "  Install: https://docs.docker.com/get-docker/"
    exit 1
fi

if ! docker compose version &>/dev/null 2>&1 && ! docker-compose version &>/dev/null 2>&1; then
    echo -e "${RED}ERROR: Docker Compose is not available.${NC}"
    exit 1
fi

# Determine compose command
COMPOSE="docker compose"
command -v docker compose &>/dev/null 2>&1 || COMPOSE="docker-compose"

echo -e "${GREEN}Configuration OK. Building and starting...${NC}"
echo ""

$COMPOSE down --remove-orphans 2>/dev/null || true
$COMPOSE up --build -d

echo ""
echo -e "${BOLD}=============================="
echo -e "${GREEN} AutoOps AI is starting up!${NC}"
echo -e "${BOLD}=============================="
echo ""
echo -e "  Frontend:   ${GREEN}http://localhost:${FRONTEND_PORT:-3000}${NC}"
echo -e "  Backend:    ${GREEN}http://localhost:${BACKEND_PORT:-8000}${NC}"
echo -e "  API Docs:   ${GREEN}http://localhost:${BACKEND_PORT:-8000}/docs${NC}"
echo -e "  Health:     ${GREEN}http://localhost:${BACKEND_PORT:-8000}/health${NC}"
echo ""
echo "Waiting for backend to be healthy..."
sleep 5

# Poll health endpoint
MAX_WAIT=60
WAITED=0
while [ $WAITED -lt $MAX_WAIT ]; do
    if curl -sf "http://localhost:${BACKEND_PORT:-8000}/health" > /dev/null 2>&1; then
        echo -e "${GREEN}Backend is healthy!${NC}"
        break
    fi
    sleep 3
    WAITED=$((WAITED + 3))
done

if [ $WAITED -ge $MAX_WAIT ]; then
    echo -e "${YELLOW}Backend health check timed out. Check logs:${NC}"
    echo "  $COMPOSE logs backend"
fi

echo ""
echo "Streaming logs (Ctrl+C to detach — services keep running)..."
$COMPOSE logs -f
