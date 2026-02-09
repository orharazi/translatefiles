# File Translation Service - Backend

FastAPI backend for the AI-powered file translation service.

## Features

- **RESTful API**: Clean, well-documented endpoints
- **File Upload**: Multipart form data with validation
- **Job Management**: Create, track, and manage translation jobs
- **Database**: SQLAlchemy ORM with SQLite (dev) / PostgreSQL (prod)
- **Storage**: Local filesystem with expiry management
- **Error Handling**: Global error handlers with structured responses
- **Logging**: Colored console output with job context
- **Type Safety**: Full type hints with Pydantic validation

## Setup

### Prerequisites

- Python 3.11+
- Redis (for Celery)
- FFmpeg (for audio processing)

### Installation

1. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Setup environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys
```

4. Initialize database:
```bash
# Database will be created automatically on first run
```

### Running the Server

Development mode:
```bash
uvicorn app.main:app --reload --port 8000
```

Production mode:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Documentation

Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Project Structure

```
backend/
├── app/
│   ├── main.py                 # FastAPI application
│   ├── config.py               # Configuration management
│   ├── api/
│   │   ├── routes/
│   │   │   ├── health.py       # Health check
│   │   │   ├── upload.py       # File upload
│   │   │   ├── jobs.py         # Job management
│   │   │   └── download.py     # File download
│   │   └── middleware/
│   │       └── error_handler.py # Global error handling
│   ├── models/
│   │   ├── job.py              # SQLAlchemy models
│   │   └── schemas.py          # Pydantic schemas
│   ├── services/
│   │   ├── job_service.py      # Job operations
│   │   └── storage_service.py  # File operations
│   └── utils/
│       ├── logger.py           # Logging setup
│       └── file_validator.py   # File validation
├── requirements.txt
└── .env.example
```

## API Endpoints

### Health Check
- `GET /api/v1/health` - Service health status

### Jobs
- `POST /api/v1/jobs` - Upload file and create job
- `GET /api/v1/jobs` - List all jobs (paginated)
- `GET /api/v1/jobs/{id}` - Get job details
- `GET /api/v1/jobs/{id}/status` - Get job status (lightweight)
- `GET /api/v1/jobs/{id}/download` - Download translated file
- `DELETE /api/v1/jobs/{id}` - Cancel/delete job

## Testing

Run tests:
```bash
pytest
```

With coverage:
```bash
pytest --cov=app --cov-report=html
```

## Environment Variables

See `.env.example` for all configuration options.

## Error Handling

All errors return standardized JSON responses:

```json
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": "Additional details"
  }
}
```

## Logging

Logs include job context and colored output:
```
[2024-11-25 10:30:45] [INFO] [job:abc-123] Starting translation
```

## Database

### SQLite (Development)
Default configuration uses SQLite for simplicity.

### PostgreSQL (Production)
Update `DATABASE_URL` in `.env`:
```
DATABASE_URL=postgresql://user:password@localhost/dbname
```

## Storage

Files are stored in three directories:
- `uploads/` - Original uploaded files
- `processed/` - Translated output files
- `temp/` - Temporary processing files

Files expire after 24 hours (configurable).

## Next Steps

1. Implement Celery tasks for background processing
2. Add WebSocket support for real-time progress
3. Implement parsers for each file type
4. Integrate AI services (Claude, Whisper, ElevenLabs)
5. Add authentication and authorization
6. Setup monitoring and alerting

## License

[Add your license here]
