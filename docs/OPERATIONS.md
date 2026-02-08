# Operations

## Run
- `docker compose up -d --build`
- UI: http://localhost:5173
- API: http://localhost:8080

## Ingest
- `docker compose exec rag-app python /app/ingest.py`

## Health
- `curl -s http://localhost:8080/healthz`
- `curl -s http://localhost:8080/status`

## Troubleshooting
- Ollama down: `/healthz` shows `ollama: false`.
- Chroma down: `/healthz` shows `chroma: false`.
- Slow responses: set `LOG_REQUESTS=1` in `.env`.
