Start the backend services (FastAPI + Celery + Redis).

Steps:
1. Check if Redis is running, if not offer to start it
2. Verify .env file exists with required variables
3. Check if virtual environment is activated
4. Start FastAPI server in background:
   - uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
5. Start Celery worker in background:
   - celery -A app.workers.celery_app worker --loglevel=info
6. Wait for services to be ready (health check)
7. Display service status and URLs:
   - API: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Celery: Number of active workers

Provide:
- Service startup logs
- Health check results
- Access URLs
- Instructions to stop services
- Logs location for debugging

Monitor for:
- Port conflicts (8000 already in use)
- Missing environment variables
- Redis connection issues
- Import errors

If services fail to start, provide troubleshooting steps.
