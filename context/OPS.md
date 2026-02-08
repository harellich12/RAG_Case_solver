# Operations Context

## Common Commands
- Start services: `docker compose up -d --build`
- Ingest: `docker compose exec rag-app python /app/ingest.py`
- Health check: `curl -s http://localhost:8080/healthz`

## Troubleshooting
- Ollama down: `/healthz` will show `ollama: false`.
- Chroma down: `/healthz` will show `chroma: false`.
- Slow responses: enable `LOG_REQUESTS=1` in `.env` to log timing.

## Ingestion Queueing
- `/status` returns `pending: true` when uploads arrive mid‑ingest.
