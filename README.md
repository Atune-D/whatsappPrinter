# WhatsApp Print Kiosk System

A self-service print kiosk system that allows users to send documents via WhatsApp, receive a pickup code, and print at a kiosk with explicit confirmation.

## Architecture

- **Cloud Backend**: FastAPI server handling WhatsApp webhooks and kiosk API
- **Kiosk Controller**: Local Python service managing printer/scanner hardware
- **Kiosk UI**: React application running in kiosk mode on Chromium

## Features

- 📱 **WhatsApp to Print**: Send document → receive code → print at kiosk
- 📄 **Scan to WhatsApp**: Scan documents → receive PDF via WhatsApp
- 🖨️ **Copy**: Scan and print documents locally
- 🔒 **Security**: Explicit user confirmation required before printing
- 🔄 **Mock Mode**: Full system testable without hardware
- 🛡️ **Production Hardening**: Concurrency locks, token replay protection, rate limiting
- 📊 **Observability**: Heartbeat monitoring, event logging, metrics

## Quick Start (Development)

### Prerequisites

- Docker and Docker Compose
- Python 3.11+
- Node.js 18+

### Start Backend with Docker Compose

```bash
# Start PostgreSQL, Redis, MinIO, and Backend
docker-compose up -d

# Run migrations
docker-compose exec backend alembic upgrade head

# View logs
docker-compose logs -f backend
```

Backend will be available at http://localhost:8000
- API Documentation: http://localhost:8000/docs
- MinIO Console: http://localhost:9001 (admin/your_secure_password)

### Start Kiosk Controller (Mock Mode)

```bash
cd kiosk-controller
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Configure environment
cp env.example .env
# Edit .env:
# - Set PRINT_MODE=mock
# - Set SCAN_MODE=mock
# - Set BACKEND_URL=http://localhost:8000
# - Set KIOSK_TOKEN (generate using instructions in deployment.md)

# Start controller
uvicorn app.main:app --host 127.0.0.1 --port 7777 --reload
```

Controller API docs: http://localhost:7777/docs

### Start Kiosk UI

```bash
cd kiosk-ui
npm install

# Configure environment
echo "REACT_APP_BACKEND_URL=http://localhost:8000" > .env.local
echo "REACT_APP_CONTROLLER_URL=http://localhost:7777" >> .env.local

# Start development server
npm start
```

UI will open at http://localhost:3000

## Testing the System

### Test Print Flow (Mock Mode)

1. **Simulate WhatsApp Upload**: Call the webhook endpoint with a test document:

```bash
# Create a test PDF
echo "test" > test.txt
# Use the API to create a test job (or implement test endpoint)
```

2. **Enter Pickup Code**: Open UI at http://localhost:3000
   - Click "Print from WhatsApp"
   - Enter the 6-digit code
   - Preview and confirm
   - Check `kiosk-controller/printed/` for output

### Test Scan Flow (Mock Mode)

1. Open UI, click "Scan to WhatsApp"
2. Enter phone number
3. Start scan
4. Check `kiosk-controller/scans/` for mock output

## Project Structure

```
whatsappPrinter/
├── backend/                 # Cloud backend (FastAPI)
│   ├── app/
│   │   ├── api/            # API endpoints
│   │   ├── models/         # Database models
│   │   ├── services/       # Business logic
│   │   └── core/           # Configuration, security
│   ├── alembic/            # Database migrations
│   ├── tests/              # Backend tests
│   └── requirements.txt
├── kiosk-controller/        # Local hardware controller
│   ├── app/
│   │   ├── managers/       # Print/scan managers
│   │   ├── backend_client/ # API client
│   │   └── api/            # Local HTTP API
│   ├── systemd/            # Service files
│   └── requirements.txt
├── kiosk-ui/               # React frontend
│   ├── src/
│   │   ├── screens/        # UI screens
│   │   ├── services/       # API clients
│   │   └── state/          # State management
│   └── package.json
├── docs/
│   ├── deployment.md       # Production deployment guide
│   └── runbook.md          # Operations manual
└── docker-compose.yml
```

## Key Design Features

### State Machine
Jobs follow strict state transitions:
```
CREATED → READY → AWAIT_CONFIRMATION → PRINTING → COMPLETED
                                                 ↘ FAILED
                     ↘ EXPIRED
```

### Security
- Distributed locks prevent race conditions
- Single-use print tokens
- Short-lived signed URLs (5 minutes)
- Rate limiting (10 req/min per IP, 5 jobs/hour per phone)
- File size limits (50MB) and page limits (100 pages)

### Reliability
- Network failure recovery with exponential backoff
- Pending results queue for offline operations
- Auto-expiry of stuck jobs
- Redis AOF persistence with database fallback
- Heartbeat monitoring

## Documentation

- [Deployment Guide](docs/deployment.md) - Production setup instructions
- [Operations Runbook](docs/runbook.md) - Day-to-day operations and troubleshooting
- [API Documentation](http://localhost:8000/docs) - OpenAPI/Swagger docs (when backend running)

## Technology Stack

**Backend**:
- FastAPI (Python) - Async web framework
- PostgreSQL - Job metadata and events
- Redis - Code lookup cache and locking
- S3/MinIO - File storage
- Twilio - WhatsApp integration

**Controller**:
- FastAPI (Python) - Local API server
- CUPS - Printing
- SANE - Scanning
- asyncio - Concurrent operations

**Frontend**:
- React with TypeScript
- Axios - HTTP client
- Context API - State management

## Production Deployment

See [docs/deployment.md](docs/deployment.md) for complete deployment instructions.

Quick summary:
1. Deploy backend to cloud server with PostgreSQL + Redis
2. Configure S3/MinIO for file storage
3. Set up Twilio WhatsApp integration
4. Install controller + UI on kiosk PC
5. Configure printer and scanner
6. Generate and set kiosk tokens

## Development

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Controller tests
cd kiosk-controller
pytest

# UI tests
cd kiosk-ui
npm test
```

### Code Quality

```bash
# Python linting
flake8 backend/app
black backend/app

# TypeScript linting
cd kiosk-ui
npm run lint
```

## Contributing

This is an MVP implementation. Key areas for improvement:
- Admin dashboard for monitoring
- User accounts and reprinting
- Multiple payment options
- Advanced error recovery
- Comprehensive test coverage
- Load testing and optimization

## License

Proprietary

## Support

For issues or questions:
1. Check [docs/runbook.md](docs/runbook.md) for common issues
2. Review logs: `docker-compose logs backend` or `journalctl -u kiosk-controller`
3. Open an issue on the repository

---

**Status**: MVP Complete ✅
- All core features implemented
- Mock mode for hardware-free testing
- Production hardening applied
- Deployment scripts provided
- Documentation complete

