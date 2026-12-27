# Pigeon — AI Job Automation Platform

Open-source, scalable job aggregation and AI career-automation platform built with **FastAPI**, **Next.js**, **PostgreSQL + pgvector**, **Redis**, and **Garage** (S3-compatible object storage).

Pigeon aggregates global job listings from job boards and direct company ATS portals into a unified feed, lays the groundwork for RAG-based resume matching and conversational AI search, and is structured to grow into an event-driven, horizontally scalable system.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS (`frontend/`) |
| **Backend API** | FastAPI, SQLAlchemy 2.0, Pydantic v2, `httpx` (`backend/`) |
| **Database & Vectors** | SQLite (default local) / PostgreSQL 16 + `pgvector` (`docker-compose.yml`) |
| **Cache & Queue** | Redis 7 (`redis:7-alpine`) + `arq` |
| **Object Storage** | Garage (`dxflrs/garage:v2.6.0`) — open-source S3-compatible storage |

---

## What's Implemented vs. Roadmap

### Implemented
- **Job Aggregation & Sync:** Concurrent `httpx` fetcher with deduplicated upsert persistence ([`job_sync_service.py`](backend/app/services/job_sync_service.py)).
- **6 Built-in Connectors:**
  - Job Boards: `remotive`, `arbeitnow` (EU/visa-sponsored), `remoteok`
  - Company ATS Portals: `greenhouse`, `lever`, `ashby`
- **REST API (`/api/v1`):** Health checks, job source CRUD, sync triggers, round-robin paginated job filtering, and Redis-backed OTP connection flows for third-party providers & workspace integrations (with local memory fallback).
- **Frontend Workspace:** Monochrome feed UI, job detail drawer, portal management modal, provider OTP connect modal, application tracker, and AI chat panel (currently in preview mode).

### Open Roadmap (Great Areas to Contribute)
- **Async Resume Pipeline:** Upload PDF/DOCX resumes to Garage (S3), store metadata in PostgreSQL, process text chunking & vector embeddings asynchronously via Redis/ARQ workers, and store vectors in `pgvector`.
- **Live AI Chat & Semantic Matching:** Wire [`ai_router.py`](backend/app/services/ai_router.py) (Gemini / OpenAI / Groq / Anthropic failover) to backend chat and resume-to-job semantic matching endpoints.
- **Full-Text & Hybrid Search:** Add Elasticsearch indexing alongside PostgreSQL to replace `ILIKE` filtering in [`jobs.py`](backend/app/api/v1/jobs.py).
- **More Job Connectors:** Add new connectors in [`backend/app/connectors/`](backend/app/connectors/).
- **Persistence & Auto-Apply Workers:** Build API routes for `CandidateProfile` & `JobApplication` models ([`candidate.py`](backend/app/models/candidate.py)) and background auto-apply workflows.
- **DevOps:** Production `Dockerfile`s, Kubernetes manifests (HPA/Ingress), and GitHub Actions CI/CD.

---

## Project Structure

```text
job-automation-platform/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI route modules (health, jobs, sources, providers, integrations)
│   │   ├── connectors/      # Job board & ATS connectors (BaseJobConnector + registry)
│   │   ├── core/            # Settings, database engine, logging
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   └── services/        # Sync engine, Redis OTP service, AI router
│   ├── tests/               # Pytest suite
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── app/             # Next.js App Router pages & styles
│       ├── components/      # Workspace UI, job feed, modals, AI chat panel
│       ├── lib/             # API client & text utilities
│       └── types/           # TypeScript types
├── docker-compose.yml       # Redis, PostgreSQL + pgvector, Garage S3 storage
└── garage.toml              # Single-node Garage configuration
```

---

## Local Development Setup

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** and `npm`
- **Docker Desktop** (for Redis, PostgreSQL + `pgvector`, and Garage)

### 1. Start Infrastructure (Docker)
From the repository root:

```bash
docker compose up -d
```

Initialize Garage (one-time setup for single-node local S3):

> **Note:** Make sure `replication_factor = 1` in `garage.toml` for single-node local development.

```bash
docker compose exec garage /garage status
# Copy the Node ID from the output above, then run:
docker compose exec garage /garage layout assign <NODE_ID> -z dc1 -c 5G
docker compose exec garage /garage layout apply --version 1
docker compose exec garage /garage bucket create pigeon-resumes
docker compose exec garage /garage key create pigeon-backend-key
docker compose exec garage /garage bucket allow --read --write pigeon-resumes --key pigeon-backend-key
```

### 2. Run the Backend (FastAPI)

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install dependencies and configure environment variables:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` as needed (for example, add an AI API key such as `GEMINI_API_KEY`, or point `DATABASE_URL` to PostgreSQL on port `5433` if using the Docker container).

Start the API server:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

> **Windows Note:** If your shell sets `DEBUG=WARN`, Pydantic boolean parsing for `debug` will fail—unset `DEBUG` in that terminal session before starting `uvicorn`.

### 3. Run the Frontend (Next.js)

```bash
cd frontend
cp .env.example .env.local   # or set NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## Running Tests & Checks

### Backend (`pytest`)
```bash
cd backend
pytest -v
```

### Frontend (`eslint` / `build`)
```bash
cd frontend
npm run lint
npm run build
```

---

## How to Contribute

Contributions of all sizes are welcome—bug fixes, new job connectors, AI matching features, tests, and documentation!

1. **Fork** the repository and create a feature branch:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. **Make focused changes** and keep secrets (`.env`, API keys, `.db` files) out of git.
3. **Add or update tests** for backend changes in `backend/tests/`.
4. **Verify locally:** run `pytest -v` in `backend/` and `npm run lint` in `frontend/`.
5. **Open a Pull Request** describing what changed, why, and how you tested it.

### Example: Adding a New Job Connector
1. Create a new file in `backend/app/connectors/` (e.g., `my_board.py`).
2. Subclass `BaseJobConnector` from `backend/app/connectors/base.py` and implement `async def fetch_jobs(...) -> List[NormalizedJob]`.
3. Register an instance of your connector in `backend/app/connectors/registry.py`.
4. Add unit tests in `backend/tests/test_connectors.py`.

---

## License

Add a `LICENSE` file (such as MIT or Apache-2.0) before publishing your repository on GitHub so contributors know the terms of use.
