#!/bin/bash

# File Translation System - Service Startup Script
# This script helps start all required services for the translation system

set -e

echo "======================================"
echo "File Translation System - Starting Services"
echo "======================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Redis is running
echo "Checking Redis..."
if redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Redis is running${NC}"
else
    echo -e "${RED}✗ Redis is not running${NC}"
    echo "Please start Redis first:"
    echo "  macOS: brew services start redis"
    echo "  Linux: sudo systemctl start redis"
    exit 1
fi

# Check if .env file exists
if [ ! -f .env ]; then
    echo -e "${YELLOW}⚠ .env file not found${NC}"
    echo "Copying .env.example to .env..."
    cp .env.example .env
    echo -e "${YELLOW}Please edit .env file with your API keys before continuing${NC}"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}⚠ Virtual environment not found${NC}"
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "Activating virtual environment..."
    source venv/bin/activate
    echo "Installing dependencies..."
    pip install -r requirements.txt
else
    echo "Activating virtual environment..."
    source venv/bin/activate
fi

# Create directories
echo "Ensuring storage directories exist..."
mkdir -p user-generated-data/uploads
mkdir -p user-generated-data/processed
mkdir -p user-generated-data/temp
echo -e "${GREEN}✓ Storage directories created${NC}"

echo ""
echo "======================================"
echo "Starting services..."
echo "======================================"
echo ""
echo "You need to run these commands in separate terminals:"
echo ""
echo -e "${YELLOW}Terminal 1 - FastAPI Server:${NC}"
echo "  cd backend && source venv/bin/activate"
echo "  uvicorn app.main:socket_app --host 0.0.0.0 --port 8000 --reload"
echo ""
echo -e "${YELLOW}Terminal 2 - Celery Worker:${NC}"
echo "  cd backend && source venv/bin/activate"
echo "  celery -A app.workers.celery_app worker --loglevel=info"
echo ""
echo -e "${YELLOW}Terminal 3 - Celery Beat (optional):${NC}"
echo "  cd backend && source venv/bin/activate"
echo "  celery -A app.workers.celery_app beat --loglevel=info"
echo ""
echo -e "${YELLOW}Terminal 4 - Flower (optional, monitoring):${NC}"
echo "  cd backend && source venv/bin/activate"
echo "  celery -A app.workers.celery_app flower --port=5555"
echo ""
echo "======================================"
echo "Service URLs:"
echo "======================================"
echo "FastAPI Backend: http://localhost:8000"
echo "API Documentation: http://localhost:8000/docs"
echo "WebSocket: ws://localhost:8000/socket.io/"
echo "Flower Dashboard: http://localhost:5555 (if running)"
echo ""
echo -e "${GREEN}Setup complete!${NC}"
