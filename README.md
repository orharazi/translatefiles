# File Translation System

AI-powered translation platform for documents (PPTX, PDF, DOCX) and voice recordings with format preservation.

## Features

- 📄 **Multi-Format Support**: Translate PowerPoint, PDF, Word documents, and audio files
- 🌍 **50+ Languages**: Comprehensive language support
- 🎨 **Format Preservation**: Maintains layouts, styles, and structure
- 🎙️ **Voice Synthesis**: AI-generated voice in target language
- 📊 **Real-time Progress**: WebSocket-based progress tracking
- ⚡ **Batch Processing**: Intelligent chunking for large files
- 🔄 **Job Management**: Track, retry, and manage translation jobs

## Tech Stack

### Frontend
- Next.js 14 (React)
- TypeScript
- Tailwind CSS
- Socket.io (WebSocket)

### Backend
- Python 3.11+ (FastAPI)
- Celery + Redis (Task Queue)
- SQLite/PostgreSQL (Database)

### AI Services
- Anthropic Claude (Translation)
- OpenAI Whisper (Transcription)
- ElevenLabs (Voice Synthesis)

## Project Structure

```
translate-files/
├── frontend/              # Next.js application
├── backend/               # FastAPI application
├── user-generated-data/   # File storage
│   ├── uploads/          # Original files
│   ├── processed/        # Translated files
│   └── temp/             # Temporary files
├── .claude/              # Claude Code configuration
│   ├── commands/         # Custom commands
│   └── agents/           # Specialized agents
├── docker-compose.yml    # Docker orchestration
├── .env.example          # Environment variables template
├── README.md             # This file
└── claude.md             # Detailed documentation
```

## Prerequisites

### System Requirements
- **Python**: 3.11 or higher
- **Node.js**: 18 or higher
- **Redis**: Latest stable version
- **Docker** (optional): For containerized deployment

### API Keys Required
1. **Anthropic Claude API**: [Get key](https://console.anthropic.com/)
2. **OpenAI API**: [Get key](https://platform.openai.com/api-keys)
3. **ElevenLabs API**: [Get key](https://elevenlabs.io/)

## Quick Start

### Option 1: Docker (Recommended)

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd translate-files
   cp .env.example .env
   ```

2. **Configure environment**:
   Edit `.env` and add your API keys:
   ```bash
   ANTHROPIC_API_KEY=sk-ant-api03-...
   OPENAI_API_KEY=sk-...
   ELEVENLABS_API_KEY=...
   ```

3. **Start services**:
   ```bash
   docker-compose up --build
   ```

4. **Access application**:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Docs: http://localhost:8000/docs
   - Celery Flower: http://localhost:5555

### Option 2: Local Development

#### Backend Setup

1. **Navigate to backend**:
   ```bash
   cd backend
   ```

2. **Create virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**:
   ```bash
   cp ../.env.example ../.env
   # Edit .env and add your API keys
   ```

5. **Start Redis** (in separate terminal):
   ```bash
   redis-server
   ```

6. **Start FastAPI server** (in separate terminal):
   ```bash
   cd backend
   source venv/bin/activate
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

7. **Start Celery worker** (in separate terminal):
   ```bash
   cd backend
   source venv/bin/activate
   celery -A app.workers.celery_app worker --loglevel=info
   ```

#### Frontend Setup

1. **Navigate to frontend**:
   ```bash
   cd frontend
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Start development server**:
   ```bash
   npm run dev
   ```

4. **Access application**:
   - Frontend: http://localhost:3000

## Claude Code Integration

This project includes custom Claude Code configuration for enhanced development.

### Custom Commands

Use these slash commands in Claude Code:

- `/setup-dev` - Initialize development environment
- `/test-parser [type]` - Test specific parser (pptx/pdf/docx/audio)
- `/test-translation [from] [to]` - Test translation between languages
- `/test-pipeline [file]` - Run full processing pipeline
- `/check-job [id]` - Check job status
- `/run-all-tests` - Run complete test suite
- `/start-backend` - Start backend services
- `/start-frontend` - Start frontend dev server
- `/deploy-local` - Deploy with Docker Compose
- `/check-ai-services` - Verify AI API connections

### Specialized Agents

The project includes 6 specialized Claude agents:

1. **document-processor-agent** - Parse and reconstruct documents
2. **translation-pipeline-agent** - Translation logic and batching
3. **audio-specialist-agent** - Audio transcription and synthesis
4. **api-backend-agent** - FastAPI backend development
5. **frontend-ui-agent** - Next.js UI components
6. **testing-agent** - Test coverage and quality

## Usage

### Web Interface

1. Open http://localhost:3000
2. Upload a file (PPTX, PDF, DOCX, or audio)
3. Select source and target languages
4. Click "Translate"
5. Monitor real-time progress
6. Download translated file when complete

### API Usage

#### Create Translation Job

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -F "file=@document.pptx" \
  -F "source_language=en" \
  -F "target_language=es"
```

Response:
```json
{
  "success": true,
  "data": {
    "job_id": "abc-123-def-456",
    "status": "pending",
    "estimated_time": 300
  }
}
```

#### Check Job Status

```bash
curl http://localhost:8000/api/v1/jobs/abc-123-def-456/status
```

#### Download Result

```bash
curl -O http://localhost:8000/api/v1/jobs/abc-123-def-456/download
```

## File Processing Details

### PowerPoint (PPTX)
- ✅ Preserves layouts and themes
- ✅ Maintains animations and transitions
- ✅ Keeps image positioning
- ⚠️ Complex SmartArt may need manual review

### PDF
- ✅ Extracts text content
- ✅ Maintains basic layout
- ⚠️ Complex layouts may lose formatting
- ⚠️ Scanned PDFs require OCR (future feature)

### Word (DOCX)
- ✅ Preserves styles and formatting
- ✅ Maintains tables and lists
- ✅ Keeps headers and footers
- ✅ Preserves document structure

### Audio (MP3, WAV, M4A)
- ✅ Transcribes with Whisper API
- ✅ Translates transcript
- ✅ Synthesizes voice in target language
- ⚠️ Large files (1+ hour) take longer
- ⚠️ Background noise may affect quality

## Testing

### Run All Tests

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Frontend tests
cd frontend
npm test

# Or use Claude Code command
/run-all-tests
```

### Test Specific Components

```bash
# Test parser
/test-parser pptx

# Test translation
/test-translation en es

# Test full pipeline
/test-pipeline tests/fixtures/sample.pptx
```

## Configuration

### Environment Variables

See `.env.example` for all available configuration options. Key settings:

```bash
# API Keys (required)
ANTHROPIC_API_KEY=...
OPENAI_API_KEY=...
ELEVENLABS_API_KEY=...

# File Settings
UPLOAD_MAX_SIZE=104857600  # 100MB
FILE_EXPIRY_HOURS=24

# Translation Settings
TRANSLATION_BATCH_SIZE=5
CHUNK_SIZE=1500
CHUNK_OVERLAP=100

# Audio Settings
AUDIO_CHUNK_DURATION=30
AUDIO_CHUNK_OVERLAP=2
```

## Troubleshooting

### Backend won't start
- Check if Redis is running: `redis-cli ping`
- Verify Python version: `python --version` (should be 3.11+)
- Check virtual environment is activated
- Verify all API keys are set in `.env`

### Frontend won't start
- Check Node.js version: `node --version` (should be 18+)
- Clear cache: `rm -rf .next && rm -rf node_modules && npm install`
- Verify backend is running

### Translation fails
- Verify API keys are valid: `/check-ai-services`
- Check Celery worker is running
- Review logs in `logs/app.log`
- Check Redis connection: `redis-cli ping`

### File upload fails
- Check file size limits (default: 100MB)
- Verify file type is supported
- Check disk space in `user-generated-data/`
- Review backend logs

### WebSocket not connecting
- Verify backend WebSocket endpoint is accessible
- Check CORS settings in `.env`
- Review browser console for errors

## Performance Optimization

### For Large Files
- Increase batch size: `TRANSLATION_BATCH_SIZE=10`
- Use more Celery workers: `celery -A app.workers.celery_app worker --concurrency=8`
- Enable translation cache: `ENABLE_TRANSLATION_CACHE=true`

### For High Traffic
- Use PostgreSQL instead of SQLite
- Add more Celery workers
- Implement rate limiting
- Use Redis for caching
- Consider horizontal scaling

## Deployment

### Production Checklist

- [ ] Change `SECRET_KEY` to random string
- [ ] Set `DEBUG=false`
- [ ] Use PostgreSQL instead of SQLite
- [ ] Configure proper CORS origins
- [ ] Enable HTTPS (`FORCE_HTTPS=true`)
- [ ] Set up proper logging and monitoring
- [ ] Configure file cleanup cron job
- [ ] Set up backup strategy
- [ ] Configure rate limiting
- [ ] Set up error tracking (Sentry)

### Deploy to Production

```bash
# Build production images
docker-compose -f docker-compose.prod.yml build

# Start services
docker-compose -f docker-compose.prod.yml up -d

# Check status
docker-compose ps
```

## Cost Estimates

Based on default pricing (as of 2024):

### Translation (Claude API)
- Small document (10 pages): ~$0.05 - $0.20
- Large document (50 pages): ~$0.25 - $1.00
- Presentation (20 slides): ~$0.10 - $0.40

### Audio (Whisper + ElevenLabs)
- 10-minute podcast: ~$0.20 - $0.50
- 1-hour podcast: ~$1.20 - $3.00

Actual costs vary based on:
- Document complexity
- Language pair
- Voice quality settings
- Audio quality

## Roadmap

### Phase 2 (Planned)
- [ ] S3 storage integration
- [ ] User authentication
- [ ] Batch file processing
- [ ] Translation memory
- [ ] Custom glossaries
- [ ] OCR for scanned PDFs

### Phase 3 (Future)
- [ ] API access with rate limiting
- [ ] Webhooks for job completion
- [ ] Multi-tenant support
- [ ] Advanced analytics
- [ ] Mobile app

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Commit changes: `git commit -m "Add feature"`
4. Push to branch: `git push origin feature-name`
5. Submit pull request

## License

[Add your license here]

## Support

For issues and questions:
- Check `claude.md` for detailed documentation
- Review API docs: http://localhost:8000/docs
- Create GitHub issue
- Contact development team

## Acknowledgments

- Anthropic Claude for translation
- OpenAI Whisper for transcription
- ElevenLabs for voice synthesis
- FastAPI framework
- Next.js framework

---

Built with ❤️ using Claude Code
# translatefiles
