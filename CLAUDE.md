# Hunyuan Translation System

> **⚠️ CRITICAL FOR CLAUDE CODE CLI**: This project has **6 specialized agents** (api-backend, document-processor, translation-pipeline, frontend-ui, testing, general-purpose) built specifically for this codebase in `.claude/agents/`. **Before starting ANY task**, read the **"🤖 CLAUDE CODE AGENTS"** section below to use the right agent. **Using the correct agent will make your work 10x faster and follow project best practices!**

## Overview

AI-powered document translation platform powered by Tencent's **Hunyuan-MT-7B** model (WMT25 competition winner). The system translates PPTX, PDF, and DOCX files while preserving their original structure and formatting.

## Core Features

- **Multi-format Support**: PPTX, PDF, DOCX only (no audio)
- **36 Languages**: Comprehensive language support via Hunyuan-MT-7B
- **Batch Processing**: Intelligent chunking for large files
- **Real-time Progress**: WebSocket-based progress tracking
- **Format Preservation**: Maintains layouts, styles, and structure
- **State-of-the-art Translation**: Using Tencent's WMT25-winning model

---

## 🤖 CLAUDE CODE AGENTS - USE PROACTIVELY!

**CRITICAL**: This project has **6 specialized agents** built specifically for this codebase located in `.claude/agents/`. **ALWAYS use the appropriate specialized agent** for tasks matching their domain. These agents know the codebase architecture and best practices.

### 📋 Agent Priority Matrix - USE THIS!

| Task Domain | Use This Agent | DON'T Do This Manually |
|------------|----------------|------------------------|
| Backend API work | **api-backend-agent** | Don't write FastAPI/Celery without agent |
| Document processing | **document-processor-agent** | Don't implement parsers without agent |
| Translation logic | **translation-pipeline-agent** | Don't integrate Hunyuan without agent |
| Frontend work | **frontend-ui-agent** | Don't write React/Next.js without agent |
| Testing | **testing-agent** | Don't write tests without agent |
| General search/refactor | **general-purpose** | Don't manually grep 5+ files |

### Custom Specialized Agents

#### 1. 🔧 **api-backend-agent** → Backend API Development

**Expertise**: FastAPI, Celery, Redis, WebSocket, SQLAlchemy, file handling

**USE THIS AGENT WHEN USER ASKS**:
- "Create/modify an API endpoint"
- "Implement file upload/download"
- "Add WebSocket support" / "Real-time updates"
- "Create Celery tasks" / "Background jobs"
- "Modify job management"
- "Update database models"
- "Fix API errors" / "API debugging"

**Agent File**: `.claude/agents/api-backend-agent.md`
**Related Code**: `backend/app/api/`, `backend/app/workers/`, `backend/app/services/`

**Example Triggers**:
```
✅ "Create an endpoint to cancel translation jobs"
✅ "Add WebSocket broadcasting for progress updates"
✅ "Implement the job status API"
✅ "Fix Celery task retry logic"
```

---

#### 2. 📄 **document-processor-agent** → Document Parsing & Reconstruction

**Expertise**: python-pptx, python-docx, PyPDF2, pdfplumber, ReportLab, segment extraction

**USE THIS AGENT WHEN USER ASKS**:
- "Implement/fix PPTX parser"
- "Implement/fix PDF parser"
- "Implement/fix DOCX parser"
- "Fix document reconstruction"
- "Improve layout preservation"
- "Handle edge cases in documents"
- "Add support for tables/images"
- "Segment-based extraction"

**Agent File**: `.claude/agents/document-processor-agent.md`
**Related Code**: `backend/app/core/parsers/`, `backend/app/core/reconstructors/`

**Example Triggers**:
```
✅ "Fix the PPTX parser to handle empty slides"
✅ "Improve PDF layout preservation"
✅ "Add table support to DOCX reconstructor"
✅ "Debug segment extraction in presentations"
```

---

#### 3. 🌐 **translation-pipeline-agent** → Translation & AI Integration

**Expertise**: Hunyuan-MT-7B, batch processing, context preservation, chunking, segment translation

**USE THIS AGENT WHEN USER ASKS**:
- "Integrate/fix Hunyuan translator"
- "Implement batch processing"
- "Optimize translation quality"
- "Add context preservation"
- "Fix translation errors"
- "Optimize chunking algorithm"
- "Handle large documents"
- "Translation memory"

**Agent File**: `.claude/agents/translation-pipeline-agent.md`
**Related Code**: `backend/app/core/translators/`, `backend/app/services/ai_service.py`

**Example Triggers**:
```
✅ "Optimize the Hunyuan batch processing"
✅ "Add context preservation between chunks"
✅ "Fix translation API integration"
✅ "Improve segment translation coherence"
```

---

#### 4. 💻 **frontend-ui-agent** → Next.js Frontend Development

**Expertise**: Next.js 14, React, TypeScript, Tailwind CSS, Socket.io-client, React Query

**USE THIS AGENT WHEN USER ASKS**:
- "Create/modify React components"
- "Implement file upload UI"
- "Add real-time progress tracking"
- "Create language selector"
- "Build job dashboard"
- "Fix frontend bugs"
- "Improve UI/UX"
- "WebSocket integration"

**Agent File**: `.claude/agents/frontend-ui-agent.md`
**Related Code**: `frontend/src/components/`, `frontend/src/hooks/`, `frontend/src/app/`

**Example Triggers**:
```
✅ "Create the file uploader component"
✅ "Add WebSocket progress tracking"
✅ "Build the language selector dropdown"
✅ "Implement job history dashboard"
```

---

#### 5. 🧪 **testing-agent** → Test Suite Development

**Expertise**: pytest, Jest, React Testing Library, mocking, fixtures, code coverage

**USE THIS AGENT WHEN USER ASKS**:
- "Write tests for X"
- "Add test coverage"
- "Create unit/integration tests"
- "Mock AI services"
- "Test component behavior"
- "Add E2E tests"
- "Fix failing tests"

**Agent File**: `.claude/agents/testing-agent.md`
**Related Code**: `backend/tests/`, `frontend/__tests__/`, `tests/fixtures/`

**Example Triggers**:
```
✅ "Write tests for the PPTX parser"
✅ "Add integration tests for translation pipeline"
✅ "Create component tests for FileUploader"
✅ "Mock Hunyuan API responses for testing"
```

---

#### 6. 🔍 **general-purpose** Agent (Built-in)

**Tools**: ALL tools available

**USE THIS AGENT WHEN USER ASKS**:
- "Find all places where X is used"
- "Search for files containing Y"
- "Investigate why Z is not working" (multi-file debugging)
- "Refactor all instances of A to B"
- "Trace how feature X works across files"
- "Analyze patterns across codebase"

**When NOT to use**: If task clearly matches one of the 5 specialized agents above, use that instead!

**Example Triggers**:
```
✅ "Find all usages of HunyuanTranslator"
✅ "Search for WebSocket implementation across frontend and backend"
✅ "Trace the complete translation flow from upload to download"
❌ "Create an API endpoint" → Use api-backend-agent instead!
❌ "Implement PPTX parser" → Use document-processor-agent instead!
```

---

### 🎯 Agent Selection Decision Tree

```
USER REQUEST ABOUT...
    │
    ├─ API/backend/Celery/WebSocket/database?
    │  └─ Use: api-backend-agent
    │
    ├─ Parsing/reconstructing PPTX/PDF/DOCX?
    │  └─ Use: document-processor-agent
    │
    ├─ Translation/Hunyuan/batch processing/AI?
    │  └─ Use: translation-pipeline-agent
    │
    ├─ React/Next.js/frontend UI/components?
    │  └─ Use: frontend-ui-agent
    │
    ├─ Testing/pytest/Jest/mocking?
    │  └─ Use: testing-agent
    │
    └─ Searching/finding code in multiple files?
       └─ Use: general-purpose
```

---

### Agent Best Practices

#### ✅ DO: Launch Multiple Agents in Parallel
```
User: "Implement upload API and create upload UI"

✅ GOOD: Launch 2 agents in parallel
  - api-backend-agent: Upload API endpoint
  - frontend-ui-agent: Upload UI component
(Use single message with 2 Task tool calls)

❌ BAD: Do one agent, wait, then do the other
```

#### ✅ DO: Be Specific About Tasks
```
✅ GOOD: "Use document-processor-agent to implement segment-based PPTX parser
that extracts text from slides while preserving layout positions"

❌ BAD: "Use an agent to parse PowerPoint"
```

#### ✅ DO: Trust Agent Results
Agents know the codebase architecture and follow project best practices.

---

### 🚀 Quick Reference Table

| User Says... | Use Agent | Reason |
|--------------|-----------|--------|
| "Create API endpoint..." | api-backend-agent | Backend API expertise |
| "Fix file upload..." | api-backend-agent | File handling is backend |
| "Parse PDF/DOCX/PPTX..." | document-processor-agent | Document expert |
| "Fix translation..." | translation-pipeline-agent | Translation expert |
| "Optimize Hunyuan..." | translation-pipeline-agent | AI integration expert |
| "Create React component..." | frontend-ui-agent | Frontend expert |
| "Add real-time updates..." | frontend-ui-agent | WebSocket UI expert |
| "Write tests for..." | testing-agent | Testing expert |
| "Find all usages of..." | general-purpose | Multi-file search |
| "How does X work?" | general-purpose | Cross-cutting analysis |

---

### 📝 Custom Slash Commands (Located in `.claude/commands/`)

Quick commands for common operations:

- **`/deploy-local`** - Deploy complete app with Docker Compose
- **`/check-job <job_id>`** - Check translation job status
- **`/test-pipeline <file_path>`** - Run complete pipeline on test file
- **`/start-backend`** - Start backend services (FastAPI, Celery, Redis)
- **`/start-frontend`** - Start Next.js frontend development server
- **`/run-all-tests`** - Run full test suite (backend + frontend)
- **`/test-parser <file_path>`** - Test document parser on specific file
- **`/test-translation <text>`** - Test Hunyuan translation directly
- **`/check-ai-services`** - Verify AI services (Hunyuan) are working
- **`/setup-dev`** - Setup development environment from scratch

**Usage**: Type `/command-name` in Claude Code CLI

---

## Tech Stack

### Frontend
- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS
- **State Management**: React Query
- **WebSocket**: Socket.io-client
- **HTTP Client**: axios

### Backend
- **Framework**: Python FastAPI
- **Task Queue**: Celery + Redis
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **WebSocket**: Socket.io
- **Python Version**: 3.11+

### AI Translation
- **Model**: Tencent Hunyuan-MT-7B (7 billion parameters)
- **Inference**: Local model or HuggingFace Inference API (when available)
- **Languages**: 36 languages supported
- **Performance**: State-of-the-art quality (WMT25 winner in 30/31 categories)

### Document Processing
- **PowerPoint**: python-pptx
- **Word**: python-docx
- **PDF Reading**: PyPDF2 + pdfplumber
- **PDF Writing**: ReportLab

## Supported Languages (36)

Chinese (zh, zh-hans, zh-hant), English (en), French (fr), Portuguese (pt), Spanish (es), Japanese (ja), Turkish (tr), Russian (ru), Arabic (ar), Korean (ko), Thai (th), Italian (it), German (de), Vietnamese (vi), Malay (ms), Indonesian (id), Filipino (tl), Hindi (hi), Polish (pl), Czech (cs), Dutch (nl), Khmer (km), Burmese (my), Persian (fa), Gujarati (gu), Urdu (ur), Telugu (te), Marathi (mr), Hebrew (he), Bengali (bn), Tamil (ta), Ukrainian (uk), Tibetan (bo), Kazakh (kk), Mongolian (mn)

## Architecture

### Processing Pipeline

```
Upload → Validate → Parse → Translate (Batched) → Reconstruct → Store → Download
```

#### 1. Upload & Validation
- File type validation (extension + MIME type)
- Size limits: 100MB for documents
- Storage in `backend/user-generated-data/uploads/`
- Generate unique job ID

#### 2. Parsing (File-Specific)
Extract content while preserving structure metadata using segment-based extraction for better layout preservation.

**PPTX**:
- Extract text from slides, shapes, text boxes, notes
- Store layout information, themes, animations
- Preserve image references and positioning
- Use `SegmentPPTXParser` for segment-level extraction

**PDF**:
- Extract text using pdfplumber
- Extract metadata using PyPDF2
- Store font and layout information (best effort)
- Use `SegmentPDFParser` for layout preservation

**DOCX**:
- Extract paragraphs, tables, headers, footers
- Preserve style information (fonts, colors, sizes)
- Maintain document structure (sections, lists)
- Use `SegmentDOCXParser` for segment-level extraction

#### 3. Translation
- **Model**: Hunyuan-MT-7B (tencent/Hunyuan-MT-7B)
- **Method**: Segment-based translation for layout preservation
- **Batch processing**: Segment translator with intelligent chunking
- **Chunk size**: 800 characters (configurable)
- **Overlap**: 50 characters between chunks
- **Device**: CPU or CUDA (configurable)
- **Parallel processing**: Up to 5 concurrent requests
- **Retry logic**: 3 attempts with exponential backoff

#### 4. Reconstruction
Rebuild file with translated content using segment-based reconstructors:

**PPTX**: `SegmentPPTXReconstructor`
- Use python-pptx to create new presentation
- Apply original layouts and themes
- Insert translated text maintaining positioning
- Preserve animations and transitions

**PDF**: `SegmentPDFReconstructor`
- Use ReportLab for document generation
- Apply original fonts and styles (when possible)
- Maintain layout structure
- Note: Complex PDFs may lose some formatting

**DOCX**: `SegmentDOCXReconstructor`
- Use python-docx to create new document
- Apply original styles and formatting
- Rebuild tables and structures
- Maintain sections and page breaks

#### 5. Storage & Delivery
- Save to `backend/user-generated-data/processed/`
- 24-hour expiry on processed files
- Provide download link via API
- Clean up temporary files

### Segment-Based Translation

The system uses a segment-based approach for better layout preservation:

1. **Segment Extraction**: Extract individual text segments with positional metadata
2. **Translation**: Translate each segment independently while maintaining context
3. **Reconstruction**: Place translated text back in exact original positions

**Benefits**:
- Preserves layouts and formatting better than full-text extraction
- Maintains tables, columns, and complex structures
- Handles mixed-language documents
- Better for documents with embedded objects

## Project Structure

```
traslateFiles/
├── frontend/                           # Next.js application
│   ├── public/                        # Static assets
│   ├── src/
│   │   ├── app/                       # Next.js app router
│   │   │   ├── page.tsx              # Main upload page
│   │   │   ├── layout.tsx            # Root layout
│   │   │   └── api/                  # API routes (if needed)
│   │   ├── components/
│   │   │   ├── FileUploader.tsx      # Drag-and-drop uploader
│   │   │   ├── LanguageSelector.tsx  # Language dropdown
│   │   │   ├── ProgressTracker.tsx   # Real-time progress display
│   │   │   ├── DownloadButton.tsx    # Download completed file
│   │   │   └── LiveTranslationViewer.tsx  # Real-time translation preview
│   │   ├── hooks/
│   │   │   ├── useFileUpload.ts      # Upload logic
│   │   │   ├── useProgress.ts        # WebSocket progress
│   │   │   └── useJobStatus.ts       # Job polling/status
│   │   ├── services/
│   │   │   └── api.ts                # Backend API client
│   │   ├── types/
│   │   │   └── index.ts              # TypeScript types
│   │   └── utils/
│   │       ├── fileValidation.ts     # Client-side validation
│   │       └── constants.ts          # App constants
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.js
│   └── .env.local.example            # Frontend env config
│
├── backend/                            # FastAPI application
│   ├── app/
│   │   ├── main.py                   # FastAPI app entry
│   │   ├── config.py                 # Configuration management
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── upload.py        # File upload endpoint
│   │   │   │   ├── jobs.py          # Job status endpoints
│   │   │   │   ├── download.py      # File download endpoint
│   │   │   │   └── health.py        # Health check
│   │   │   └── middleware/
│   │   │       ├── auth.py          # Authentication (future)
│   │   │       └── error_handler.py # Global error handling
│   │   ├── core/
│   │   │   ├── parsers/
│   │   │   │   ├── base_parser.py            # Abstract parser
│   │   │   │   ├── pptx_parser.py            # PowerPoint parser
│   │   │   │   ├── pdf_parser.py             # PDF parser
│   │   │   │   ├── docx_parser.py            # Word parser
│   │   │   │   ├── segment_pptx_parser.py    # Segment PPTX parser
│   │   │   │   ├── segment_pdf_parser.py     # Segment PDF parser
│   │   │   │   └── segment_docx_parser.py    # Segment DOCX parser
│   │   │   ├── translators/
│   │   │   │   ├── hunyuan_translator.py     # Hunyuan-MT-7B translator
│   │   │   │   └── segment_translator.py     # Segment-based translator
│   │   │   ├── reconstructors/
│   │   │   │   ├── base_reconstructor.py          # Abstract reconstructor
│   │   │   │   ├── pptx_reconstructor.py          # PowerPoint builder
│   │   │   │   ├── pdf_reconstructor.py           # PDF builder
│   │   │   │   ├── docx_reconstructor.py          # Word builder
│   │   │   │   ├── segment_pptx_reconstructor.py  # Segment PPTX builder
│   │   │   │   ├── segment_pdf_reconstructor.py   # Segment PDF builder
│   │   │   │   └── segment_docx_reconstructor.py  # Segment DOCX builder
│   │   │   └── pipeline/
│   │   │       └── processor.py     # Main processing orchestrator
│   │   ├── services/
│   │   │   ├── job_service.py       # Job management
│   │   │   └── storage_service.py   # File storage operations
│   │   ├── models/
│   │   │   ├── job.py               # Job database model
│   │   │   └── schemas.py           # Pydantic schemas
│   │   ├── workers/
│   │   │   ├── celery_app.py        # Celery configuration
│   │   │   └── tasks.py             # Async tasks
│   │   └── utils/
│   │       ├── file_validator.py    # File validation utilities
│   │       └── logger.py            # Logging configuration
│   ├── user-generated-data/          # File storage
│   │   ├── uploads/                 # Original uploads
│   │   ├── processed/               # Translated files
│   │   └── temp/                    # Temporary processing files
│   ├── requirements.txt
│   ├── .env                          # SINGLE SOURCE OF TRUTH
│   ├── .env.example                  # Environment variables template
│   ├── Dockerfile
│   └── start_services.sh             # Backend startup script
│
├── scripts/                           # Deployment scripts
│   ├── deploy.sh                     # Full deployment script
│   ├── stop.sh                       # Stop all services
│   └── start.sh                      # Interactive startup
│
├── docker-compose.yml                 # Docker orchestration
├── .gitignore
├── README.md
└── CLAUDE.md                          # This file
```

## Development Guidelines

### Code Style

#### Python (Backend)
- Follow PEP 8 style guide
- Use type hints for all functions
- Maximum line length: 100 characters
- Docstrings: Google style
- Naming: snake_case for functions/variables, PascalCase for classes

```python
from typing import List, Optional

def process_document(
    file_path: str,
    target_language: str,
    chunk_size: int = 800
) -> Optional[str]:
    """
    Process and translate a document using Hunyuan-MT-7B.

    Args:
        file_path: Path to the document file
        target_language: Target language code (e.g., 'es', 'fr')
        chunk_size: Size of translation chunks in characters

    Returns:
        Path to translated document, or None if failed
    """
    # Implementation
    pass
```

#### TypeScript (Frontend)
- Strict mode enabled
- ESLint + Prettier
- No `any` types (use `unknown` if necessary)
- Naming: camelCase for functions/variables, PascalCase for components/types

```typescript
interface TranslationJob {
  id: string;
  fileName: string;
  sourceLanguage: string;
  targetLanguage: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
}

const useJobStatus = (jobId: string): TranslationJob | null => {
  // Implementation
};
```

### API Conventions

#### Endpoints
- RESTful design
- Versioned: `/api/v1/`
- Consistent naming (plural for collections)

```
POST   /api/v1/jobs              # Create translation job
GET    /api/v1/jobs              # List all jobs
GET    /api/v1/jobs/{id}         # Get job details
GET    /api/v1/jobs/{id}/status  # Get job status
GET    /api/v1/jobs/{id}/download # Download result
DELETE /api/v1/jobs/{id}         # Cancel/delete job
```

#### Request/Response Format

**Request** (multipart/form-data):
```json
{
  "file": "<binary>",
  "source_language": "en",
  "target_language": "es"
}
```

**Response** (application/json):
```json
{
  "success": true,
  "data": {
    "job_id": "uuid-here",
    "status": "pending",
    "estimated_time": 300
  },
  "message": "Job created successfully"
}
```

**Error Response**:
```json
{
  "success": false,
  "error": {
    "code": "INVALID_FILE_TYPE",
    "message": "File type not supported",
    "details": "Only PPTX, PDF, and DOCX files are allowed"
  }
}
```

### Error Handling

#### Backend
- Use custom exception classes
- Log all errors with context
- Return user-friendly error messages
- Automatic retry for transient failures (3 attempts)

```python
class TranslationError(Exception):
    """Base exception for translation errors."""
    pass

class ParseError(TranslationError):
    """Error parsing document."""
    pass

class HunyuanError(TranslationError):
    """Error communicating with Hunyuan model."""
    pass
```

#### Frontend
- Display error messages to user
- Provide retry option
- Log errors to console (dev) / service (prod)
- Graceful degradation

### Logging

#### Levels
- **DEBUG**: Detailed diagnostic information
- **INFO**: General informational messages
- **WARNING**: Warning messages
- **ERROR**: Error messages
- **CRITICAL**: Critical errors

#### Format
```
[2024-12-23 10:30:45] [INFO] [job:abc-123] Starting translation pipeline
[2024-12-23 10:30:46] [DEBUG] [job:abc-123] Parsing PPTX file: document.pptx
[2024-12-23 10:31:15] [INFO] [job:abc-123] Translation completed: 15 segments
[2024-12-23 10:31:20] [ERROR] [job:abc-123] Reconstruction failed: Invalid layout
```

## Environment Variables

**SINGLE SOURCE OF TRUTH**: `backend/.env`

Required environment variables (see `backend/.env.example`):

```bash
# Application Settings
APP_ENV=development
DEBUG=true
SECRET_KEY=your-secret-key-here-change-this-in-production

# Hunyuan Translation
HUNYUAN_MODEL=tencent/Hunyuan-MT-7B
HUNYUAN_TOKEN=                       # HuggingFace token (optional)
HUNYUAN_USE_INFERENCE_API=false      # Use Inference API when available
HUNYUAN_DEVICE=cpu                   # or 'cuda' if you have GPU

# Database
DATABASE_URL=sqlite:///./app.db      # Database connection string

# Redis
REDIS_URL=redis://localhost:6379/0   # Redis for Celery

# File Storage
STORAGE_PATH=./user-generated-data   # Base storage path
UPLOAD_MAX_SIZE=104857600            # Max upload size (100MB)
FILE_EXPIRY_HOURS=24                 # File expiry time

# Supported file types
ALLOWED_FILE_TYPES=.pptx,.pdf,.docx

# Translation Configuration
TRANSLATION_BATCH_SIZE=5             # Concurrent translation requests
CHUNK_SIZE=800                       # Translation chunk size (characters)
CHUNK_OVERLAP=50                     # Overlap between chunks (characters)

# API Configuration
API_RATE_LIMIT=100                   # Requests per minute
API_TIMEOUT=300                      # Request timeout (seconds)
MAX_CONCURRENT_JOBS=5                # Concurrent jobs per user

# WebSocket
WS_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Celery Configuration
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
CELERY_WORKER_CONCURRENCY=4
CELERY_TASK_TIME_LIMIT=3600
CELERY_TASK_SOFT_TIME_LIMIT=3300

# Frontend Configuration
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=http://localhost:8000
```

## Deployment

### Local Development

```bash
# Start all services
cd /path/to/traslateFiles
./scripts/deploy.sh

# Stop all services
./scripts/stop.sh

# Or use interactive startup
./scripts/start.sh
```

### Manual Backend Startup

```bash
cd backend
./start_services.sh
```

### Docker (Production)

```bash
# Build and start all services
docker-compose up --build

# Access application
# Frontend: http://localhost:3000
# Backend: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Production Considerations

- Use Docker containers
- Environment-based configuration
- Reverse proxy (nginx)
- SSL/TLS certificates
- Monitoring and logging (e.g., Sentry, DataDog)
- Horizontal scaling for workers
- S3 or similar for file storage
- PostgreSQL instead of SQLite

## Claude Code Agents

**See the comprehensive "🤖 CLAUDE CODE AGENTS - USE PROACTIVELY!" section at the top of this document** for detailed information about:
- All available agents and when to use them
- Specific examples for this project
- Best practices for launching agents
- Quick reference table

**REMEMBER**: Always use the general-purpose agent when searching for code, investigating bugs, or performing multi-file operations. Don't manually grep/read files when an agent can do it better!

## Troubleshooting

### Common Issues

**Issue**: Translation quality is poor
- **Solution**: Increase chunk size, ensure proper language codes

**Issue**: PDF reconstruction loses formatting
- **Solution**: Complex PDFs are challenging; consider manual review or use simpler layouts

**Issue**: Model requires ~14GB RAM
- **Solution**: Use CPU device (slower but works), or get HuggingFace Inference API access

**Issue**: Large files timeout
- **Solution**: Increase timeout limits in config, optimize batch size

**Issue**: Progress bar not updating
- **Solution**: Check WebSocket connection, verify Celery tasks are running

**Issue**: Transformers library error
- **Solution**: Upgrade to transformers >= 4.57.3
  ```bash
  pip install --upgrade transformers accelerate sentencepiece protobuf
  ```

**Issue**: Model not found
- **Solution**: Check internet connection, verify HuggingFace model access

## Future Enhancements

### Phase 2 Features
- **HuggingFace Inference API**: When available, use serverless inference
- **User Authentication**: User accounts and job history
- **Batch File Processing**: Upload multiple files at once
- **Translation Memory**: Reuse previous translations
- **Custom Glossaries**: User-defined term translations
- **OCR Support**: Extract text from scanned PDFs and images
- **Quality Control**: Review and edit translations before download
- **API Access**: RESTful API for programmatic access
- **Webhooks**: Notify external services on job completion

### Technical Improvements
- **Caching**: Cache translations to reduce compute
- **Compression**: Compress stored files to save space
- **CDN**: Serve static assets via CDN
- **Streaming**: Stream large file downloads
- **Background Cleanup**: Automated cleanup of expired files
- **Analytics**: Usage statistics and reporting
- **Multi-tenancy**: Support for multiple organizations
- **GPU Optimization**: Better GPU utilization for faster translation

## Support

For issues, questions, or contributions:
- Create GitHub issues for bugs
- Submit pull requests for features
- Check documentation at `/docs`
- Contact development team

## License

[Add your license here]
- after changes, restart the service you updated not on docker, locally