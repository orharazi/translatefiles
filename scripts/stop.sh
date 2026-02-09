#!/bin/bash

# Stop all running services

echo "Stopping all services..."

# Kill Celery workers
pkill -f "celery.*worker" && echo "✓ Celery worker stopped" || echo "No Celery worker running"

# Kill FastAPI server
pkill -f "uvicorn.*app.main" && echo "✓ Backend stopped" || echo "No backend running"

# Kill Next.js dev server
pkill -f "next dev" && echo "✓ Frontend stopped" || echo "No frontend running"

echo ""
echo "All services stopped"
