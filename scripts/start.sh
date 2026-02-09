#!/bin/bash

# File Translation System - Startup Script
# This script helps you start the application quickly

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   File Translation System - Startup Script    ║${NC}"
echo -e "${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo -e "${YELLOW}⚠️  .env file not found!${NC}"
    echo -e "${YELLOW}Creating .env from template...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ Created .env file${NC}"
    echo ""
    echo -e "${RED}⚠️  IMPORTANT: You need to add your API keys to .env${NC}"
    echo -e "${YELLOW}Required API keys:${NC}"
    echo "  - ANTHROPIC_API_KEY (get from https://console.anthropic.com/)"
    echo "  - OPENAI_API_KEY (get from https://platform.openai.com/api-keys)"
    echo "  - ELEVENLABS_API_KEY (optional, get from https://elevenlabs.io/)"
    echo ""
    echo -e "${YELLOW}Edit .env file now and add your keys, then run this script again.${NC}"
    exit 1
fi

# Check if API keys are set
source .env

if [ -z "$ANTHROPIC_API_KEY" ] || [ "$ANTHROPIC_API_KEY" == "sk-ant-api03-..." ]; then
    echo -e "${RED}⚠️  ANTHROPIC_API_KEY not set in .env${NC}"
    echo "Get your key from: https://console.anthropic.com/"
    exit 1
fi

if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" == "sk-..." ]; then
    echo -e "${RED}⚠️  OPENAI_API_KEY not set in .env${NC}"
    echo "Get your key from: https://platform.openai.com/api-keys"
    exit 1
fi

echo -e "${GREEN}✓ API keys configured${NC}"
echo ""

# Check if Docker is available
if command -v docker &> /dev/null && command -v docker-compose &> /dev/null; then
    DOCKER_AVAILABLE=true
else
    DOCKER_AVAILABLE=false
fi

# Ask user which mode they want
echo -e "${BLUE}Choose startup mode:${NC}"
echo "  1) Docker (recommended - starts all services automatically)"
echo "  2) Manual (for development - you control each service)"
echo ""
read -p "Enter choice (1 or 2): " choice

case $choice in
    1)
        if [ "$DOCKER_AVAILABLE" = false ]; then
            echo -e "${RED}⚠️  Docker or docker-compose not found!${NC}"
            echo "Install Docker from: https://docs.docker.com/get-docker/"
            exit 1
        fi

        echo ""
        echo -e "${BLUE}Starting services with Docker...${NC}"
        echo ""

        # Check if services are already running
        if docker-compose ps | grep -q "Up"; then
            echo -e "${YELLOW}Services are already running. Restarting...${NC}"
            docker-compose down
        fi

        # Start services
        echo -e "${GREEN}Building and starting services...${NC}"
        docker-compose up --build -d

        echo ""
        echo -e "${GREEN}✓ Services starting up...${NC}"
        echo ""
        echo "Waiting for services to be ready..."
        sleep 10

        # Check service status
        echo ""
        echo -e "${BLUE}Service Status:${NC}"
        docker-compose ps

        echo ""
        echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
        echo -e "${GREEN}✓ Application is starting!${NC}"
        echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
        echo ""
        echo -e "${BLUE}Access your application:${NC}"
        echo "  • Frontend:        http://localhost:3000"
        echo "  • Backend API:     http://localhost:8000"
        echo "  • API Docs:        http://localhost:8000/docs"
        echo "  • Celery Monitor:  http://localhost:5555"
        echo ""
        echo -e "${YELLOW}View logs:${NC}"
        echo "  docker-compose logs -f"
        echo ""
        echo -e "${YELLOW}Stop services:${NC}"
        echo "  docker-compose down"
        echo ""
        ;;

    2)
        echo ""
        echo -e "${BLUE}Manual Development Mode${NC}"
        echo ""
        echo -e "${YELLOW}You'll need to start each service in a separate terminal:${NC}"
        echo ""
        echo -e "${BLUE}Terminal 1 - Redis:${NC}"
        echo "  redis-server"
        echo ""
        echo -e "${BLUE}Terminal 2 - Backend API:${NC}"
        echo "  cd backend"
        echo "  python -m venv venv"
        echo "  source venv/bin/activate"
        echo "  pip install -r requirements.txt"
        echo "  uvicorn app.main:socket_app --host 0.0.0.0 --port 8000 --reload"
        echo ""
        echo -e "${BLUE}Terminal 3 - Celery Worker:${NC}"
        echo "  cd backend"
        echo "  source venv/bin/activate"
        echo "  celery -A app.workers.celery_app worker --loglevel=info"
        echo ""
        echo -e "${BLUE}Terminal 4 - Frontend:${NC}"
        echo "  cd frontend"
        echo "  npm install"
        echo "  npm run dev"
        echo ""
        echo -e "${GREEN}Then access:${NC}"
        echo "  http://localhost:3000"
        echo ""
        ;;

    *)
        echo -e "${RED}Invalid choice. Please run the script again.${NC}"
        exit 1
        ;;
esac

echo -e "${GREEN}Happy translating! 🌍✨${NC}"
