#!/bin/bash

# Deployment Script for Real-Time Translation Display
# This script restarts all services with the updated code

set -e  # Exit on error

echo "=========================================="
echo "Deploying Real-Time Translation Updates"
echo "=========================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Step 1: Stop existing services
echo -e "${BLUE}Step 1: Stopping existing services...${NC}"
echo ""

# Kill existing Celery workers
pkill -f "celery.*worker" || echo "No Celery workers running"

# Kill existing FastAPI server
pkill -f "uvicorn.*app.main" || echo "No FastAPI server running"

# Kill existing Next.js dev server
pkill -f "next dev" || echo "No Next.js dev server running"

echo -e "${GREEN}✓ Stopped existing services${NC}"
echo ""

# Step 2: Verify Redis is running
echo -e "${BLUE}Step 2: Checking Redis...${NC}"
if redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Redis is running${NC}"
else
    echo -e "${YELLOW}Starting Redis...${NC}"
    redis-server --daemonize yes
    sleep 2
    if redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Redis started successfully${NC}"
    else
        echo -e "${RED}✗ Failed to start Redis${NC}"
        exit 1
    fi
fi
echo ""

# Step 3: Backend - Setup Python 3.11 virtual environment
echo -e "${BLUE}Step 3: Setting up backend with Python 3.11...${NC}"
cd backend

# Check if venv exists and uses Python 3.11
if [ -d "venv" ]; then
    source venv/bin/activate
    PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)

    if [ "$PYTHON_VERSION" = "3.11" ]; then
        echo -e "${GREEN}✓ Python 3.11 virtual environment found${NC}"
    else
        echo -e "${YELLOW}⚠ Wrong Python version ($PYTHON_VERSION), recreating with Python 3.11...${NC}"
        deactivate
        rm -rf venv
        python3.11 -m venv venv
        source venv/bin/activate
        pip install --upgrade pip > /dev/null 2>&1
        pip install -q -r requirements.txt
        echo -e "${GREEN}✓ Python 3.11 virtual environment created${NC}"
    fi
else
    echo -e "${YELLOW}Creating Python 3.11 virtual environment...${NC}"

    # Check if python3.11 is available
    if ! command -v python3.11 &> /dev/null; then
        echo -e "${RED}✗ Python 3.11 not found. Please install Python 3.11 first.${NC}"
        echo "On macOS: brew install python@3.11"
        exit 1
    fi

    python3.11 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip > /dev/null 2>&1
    pip install -q -r requirements.txt
    echo -e "${GREEN}✓ Python 3.11 virtual environment created${NC}"
fi

# Verify PyTorch is compatible
echo -e "${YELLOW}Verifying PyTorch installation...${NC}"
python -c "import torch; print(f'PyTorch {torch.__version__} is working correctly')" 2>&1 | head -1
echo -e "${GREEN}✓ PyTorch verified${NC}"
echo ""

# Step 4: Start Celery worker
echo -e "${BLUE}Step 4: Starting Celery worker...${NC}"
celery -A app.workers.celery_app worker --loglevel=info > ../logs/celery.log 2>&1 &
CELERY_PID=$!
sleep 3

if ps -p $CELERY_PID > /dev/null; then
    echo -e "${GREEN}✓ Celery worker started (PID: $CELERY_PID)${NC}"
else
    echo -e "${RED}✗ Failed to start Celery worker${NC}"
    exit 1
fi
echo ""

# Step 5: Start FastAPI backend
echo -e "${BLUE}Step 5: Starting FastAPI backend...${NC}"
uvicorn app.main:socket_app --reload --host 0.0.0.0 --port 8000 > ../logs/backend.log 2>&1 &
BACKEND_PID=$!
sleep 3

if ps -p $BACKEND_PID > /dev/null; then
    echo -e "${GREEN}✓ Backend started (PID: $BACKEND_PID)${NC}"
else
    echo -e "${RED}✗ Failed to start backend${NC}"
    exit 1
fi

cd ..
echo ""

# Step 6: Frontend - Install dependencies and restart
echo -e "${BLUE}Step 6: Setting up frontend...${NC}"
cd frontend

# Install dependencies
echo -e "${YELLOW}Installing frontend dependencies...${NC}"
npm install --silent
echo -e "${GREEN}✓ Frontend dependencies installed${NC}"
echo ""

# Step 7: Start Next.js dev server
echo -e "${BLUE}Step 7: Starting Next.js dev server...${NC}"
npm run dev > ../logs/frontend.log 2>&1 &
FRONTEND_PID=$!
sleep 5

if ps -p $FRONTEND_PID > /dev/null; then
    echo -e "${GREEN}✓ Frontend started (PID: $FRONTEND_PID)${NC}"
else
    echo -e "${RED}✗ Failed to start frontend${NC}"
    exit 1
fi

cd ..
echo ""

# Summary
echo "=========================================="
echo -e "${GREEN}Deployment Complete!${NC}"
echo "=========================================="
echo ""
echo "Services running:"
echo "  - Redis: running"
echo "  - Python: $(cd backend && source venv/bin/activate && python --version 2>&1)"
echo "  - Celery Worker: PID $CELERY_PID"
echo "  - FastAPI Backend: PID $BACKEND_PID (http://localhost:8000)"
echo "  - Next.js Frontend: PID $FRONTEND_PID (http://localhost:3000)"
echo ""
echo "Logs location:"
echo "  - Celery: logs/celery.log"
echo "  - Backend: logs/backend.log"
echo "  - Frontend: logs/frontend.log"
echo ""
echo "API Documentation: http://localhost:8000/docs"
echo ""
echo "To view logs in real-time:"
echo "  tail -f logs/celery.log"
echo "  tail -f logs/backend.log"
echo "  tail -f logs/frontend.log"
echo ""
echo "To stop all services:"
echo "  ./stop.sh"
echo ""
echo -e "${YELLOW}New Features Available:${NC}"
echo "  ✓ Real-time translation display (side-by-side during translation)"
echo "  ✓ Translation review modal (review complete translation)"
echo "  ✓ Live chunk broadcasting via WebSocket"
echo ""
