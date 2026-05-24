# Architecture

## Overview

The AI Test Automation Intelligence Platform is a modular monorepo designed for RAG-powered test generation.

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Frontend   │────▶│   FastAPI    │────▶│   Qdrant    │
│  (Next.js)  │     │   Backend    │     │  Vector DB  │
└─────────────┘     └──────┬───────┘     └─────────────┘
                           │
                    ┌──────┴───────┐
                    │  PostgreSQL  │
                    └──────────────┘
```

## Backend Layers

| Layer | Responsibility |
|-------|----------------|
| `api/routes` | HTTP endpoints, request validation |
| `services` | Business orchestration |
| `ingestion/` | External system connectors |
| `embeddings/` | Chunking, embedding, indexing |
| `vectorstore/` | Qdrant operations |
| `rag/` | Semantic retrieval |
| `generation/` | LLM-powered Gherkin/Cypress generation |

## Vector Collections

- `requirements` — Jira/Codebeamer items (semantic embeddings)
- `gherkin_steps` — Individual Gherkin steps with feature/scenario/tags (semantic)
- `cypress_implementations` — Step defs + support utils (technical embeddings)
- `feature_files` — Scenario-level chunks from `.feature` files (semantic)

## GitHub Ingestion (Selective)

The platform indexes **external** test-automation repositories only:

- `features/**/*.feature`
- `step-definitions/**/*.{js,ts}`
- `support/**/*.{js,ts}`

Excluded: `node_modules`, screenshots, reports, unrelated app code.

Incremental re-index via `changed_paths` in `POST /api/v1/ingest/github`.

## Reuse-First Generation

1. `POST /api/v1/reuse/suggest` — semantic + implementation similarity
2. `POST /api/v1/generate/gherkin` — reuse mandatory, generate missing only
3. `POST /api/v1/generate/cypress` — missing steps only

## Extensibility Points

Future agents and integrations can plug in via:

1. New ingestion modules under `ingestion/`
2. New Qdrant collections in `vectorstore/qdrant_client.py`
3. New generation services under `generation/`
4. Workflow orchestration layer (planned) on top of services

## Data Flow

1. **Ingest** → Fetch from source → Normalize to `VectorDocument` → Chunk → Embed → Upsert Qdrant
2. **Query** → Embed query → Similarity search → Ranked results
3. **Generate** → RAG context retrieval → LLM prompt → Structured JSON response
