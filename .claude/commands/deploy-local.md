Deploy the complete application locally using Docker Compose.

Steps:
1. Check if Docker and Docker Compose are installed
2. Verify docker-compose.yml exists
3. Check if .env file has all required variables
4. Build Docker images:
   - docker-compose build
   - Show build progress
5. Start all services:
   - docker-compose up -d
   - Backend (FastAPI)
   - Frontend (Next.js)
   - Redis
   - Celery workers
6. Wait for all services to be healthy
7. Run database migrations if needed
8. Display service status and URLs:
   - Frontend: http://localhost:3000
   - Backend: http://localhost:8000
   - API Docs: http://localhost:8000/docs

Provide:
- Build and startup logs
- Service health status
- Access URLs
- Container status (docker ps)
- Resource usage
- Instructions to view logs (docker-compose logs -f)
- Instructions to stop (docker-compose down)

Monitor for:
- Build failures
- Port conflicts
- Volume mount issues
- Network issues
- Container crashes

If deployment fails, provide:
- Error logs from failed containers
- Troubleshooting steps
- Common issues and solutions
