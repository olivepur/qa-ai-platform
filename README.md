# AI Test Automation Intelligence Platform

Production-ready MVP for AI-powered test automation intelligence. Connects Jira, Codebeamer, and GitHub; indexes Gherkin/Cypress knowledge in Qdrant; generates tests via RAG + OpenAI.

## Features

- **Ingestion**: Jira, Codebeamer, GitHub, local `.feature` / Cypress files
- **Vector search**: Semantic search across requirements, Gherkin steps, Cypress code
- **AI generation**: Gherkin feature files + Cypress step implementations
- **Dashboard UI**: Dark-mode Next.js app with code editors and chat-style generator

## Quick Start (Docker)

### Prerequisites

- Docker & Docker Compose
- OpenAI API key (optional — fallback templates work without it)

### Setup

```bash
# Clone and enter project
cd testing-rag-sys

# Configure environment
cp .env.example .env
# Edit .env — set OPENAI_API_KEY for full AI generation

# Start all services
docker compose up --build
```

### URLs

| Service  | URL                        |
|----------|----------------------------|
| Frontend | http://localhost:3000      |
| Backend  | http://localhost:8000      |
| API Docs | http://localhost:8000/docs |
| Qdrant   | http://localhost:6333/dashboard |

### Seed Sample Data

```bash
# After services are healthy
bash scripts/seed-sample-data.sh
```

Or use the Dashboard UI: **Sync Jira**, **Sync Codebeamer**, **Sync GitHub**.

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Start Postgres & Qdrant (or use docker compose up postgres qdrant -d)
export POSTGRES_HOST=localhost QDRANT_HOST=localhost
export OPENAI_API_KEY=sk-...

uvicorn api.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
export NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/api/v1/ingest/jira` | Ingest Jira issues |
| POST | `/api/v1/ingest/codebeamer` | Ingest Codebeamer items |
| POST | `/api/v1/ingest/github` | Ingest GitHub repo files |
| POST | `/api/v1/ingest/local` | Upload local files |
| POST | `/api/v1/rag/query` | Semantic search |
| POST | `/api/v1/generate/gherkin` | Generate Gherkin feature |
| POST | `/api/v1/generate/cypress` | Generate Cypress steps |
| GET | `/api/v1/requirements` | List requirements |
| GET | `/api/v1/gherkin-steps` | List Gherkin steps |
| GET | `/api/v1/dashboard/stats` | Dashboard statistics |

## Configuration

See `.env.example` for all variables:

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for embeddings & generation |
| `JIRA_*` | Jira Cloud credentials |
| `CODEBEAMER_*` | Codebeamer REST API credentials |
| `GITHUB_*` | GitHub token and repository |

Without external credentials, ingestion returns **sample data** so you can demo the platform immediately.

### GitHub test-automation repo (selective indexing)

Configure `GITHUB_OWNER`, `GITHUB_REPO`, and `GITHUB_TOKEN` in `.env` to index an **external** Cypress/Cucumber repo (not this platform).

Only these paths are indexed:

- `features/**/*.feature`
- `step-definitions/**/*.{js,ts}`
- `support/**/*.{js,ts}`

Incremental re-index from your automation repo: copy [docs/github-actions/reindex-automation.yml](docs/github-actions/reindex-automation.yml) into `.github/workflows/` and set secret `AI_PLATFORM_URL`.

```bash
# Incremental API call (changed files only)
curl -X POST http://localhost:8000/api/v1/ingest/github \
  -H "Content-Type: application/json" \
  -d '{"changed_paths": ["features/login.feature"]}'
```

### Reuse-first workflow

```bash
# 1. Find reusable steps (primary MVP)
curl -X POST http://localhost:8000/api/v1/reuse/suggest \
  -H "Content-Type: application/json" \
  -d '{"requirement": "User can log in with valid credentials"}'

# 2. Generate Gherkin (reuses existing steps, lists missing only)
curl -X POST http://localhost:8000/api/v1/generate/gherkin \
  -H "Content-Type: application/json" \
  -d '{"requirement": "User can log in with valid credentials"}'
```

## Project Structure

```
├── backend/           # FastAPI + LangChain + Qdrant
│   ├── api/           # Routes & app entry
│   ├── ingestion/     # Jira, Codebeamer, GitHub, local
│   ├── rag/           # Retrieval
│   ├── embeddings/    # OpenAI embedding pipeline
│   ├── vectorstore/   # Qdrant client
│   ├── generation/    # Gherkin & Cypress generators
│   └── services/      # Business logic layer
├── frontend/          # Next.js + Tailwind + shadcn/ui
├── docker/            # Dockerfiles
├── docs/              # Architecture docs
└── scripts/           # Utility scripts
```

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed design.

## Future Extensibility

The modular layout supports:

- Browser workflow learning agents
- Autonomous test generation agents
- CI/CD pipeline hooks
- Slack / email ingestion
- Self-healing test automation

Add new connectors under `backend/ingestion/` and register routes in `backend/api/routes/`.

## License

Proprietary — internal use.
