# CASE RAG - Working Context

Purpose: Offline-first RAG stack for MBA case analysis with citations.

## Architecture Overview
- LLM: Ollama (`qwen2.5:14b` by default).
- Retrieval: Hybrid BGE-M3 dense embeddings + BM25, reranked by `bge-reranker-v2-m3`.
- Vector store: Chroma (HTTP server, persistent data in `./data/chroma`).
- API: FastAPI in `rag-app/app.py`.
- Web UI: React + Vite in `web/` with SSE streaming and upload UI.

## Data Flow
1) PDFs placed in `./cases/` (ingest scans recursively).
2) `rag-app/ingest.py`:
   - Extracts text per page, chunks into overlapping windows.
   - Embeds via Ollama `/api/embeddings` using `bge-m3`.
   - Upserts to Chroma with metadata (case_id, page, exhibit, source_pdf).
   - Builds BM25 index saved to `./data/bm25_index.jsonl`.
3) `rag-app/app.py`:
   - Hybrid retrieval with Chroma + BM25.
   - Reranks with `FlagReranker`.
   - Streams answer tokens from Ollama `/api/generate`.

## Services (docker-compose.yml)
- `ollama`: model host (GPU recommended).
- `chroma`: vector DB.
- `rag-app`: API service.
- `openwebui`: optional UI for Ollama.
- `web`: dev UI container running Vite.

## Key Files
- `rag-app/app.py`: FastAPI endpoints, retrieval, prompt, SSE streaming.
- `rag-app/ingest.py`: PDF ingestion, chunking, embedding, BM25 build.
- `web/src/App.jsx`: UI shell, SSE handling, status polling.
- `web/src/components/UploadModal.jsx`: upload to `/api/upload`.
- `web/src/components/ChatMessage.jsx`: markdown render + citations.
- `web/vite.config.js`: `/api` proxy to `http://rag-app:8080`.
- `README.md`: setup and quick start.
- `WEB_README.md`: notes about UI and CORS.
- `context/APP.md`: API and retrieval specifics.
- `context/API.md`: endpoint and SSE details.
- `context/INGEST.md`: ingestion pipeline specifics.
- `context/WEB_UI.md`: web UI specifics.
- `context/DOCKER.md`: docker/compose specifics.
- `context/OPS.md`: operational runbook and troubleshooting.
- `context/TUNING.md`: retrieval tuning knobs and heuristics.

## API Endpoints
- `GET /healthz`: ok status.
- `GET /status`: ingestion state (`{ ingesting: bool, pending: bool }`).
- `POST /upload`: multipart PDF upload, triggers background ingest.
- `POST /answer`: SSE stream of response + citations.

## SSE Message Types
- `meta`: `{ citations, used_k, model }`.
- `token`: `{ content }`.
- `error`: `{ content }`.
- `done`.
(`meta` includes `debug` when `debug: true` is passed in `/answer`.)

## Environment Variables (rag-app)
- `LLM_MODEL`, `LLM_TEMP`, `LLM_NUM_CTX`, `LLM_MAX_TOKENS`.
- `CHROMA_HOST`, `CHROMA_PORT`, `COLLECTION_NAME`.
- `CASES_DIR`, `DATA_DIR`.
- `DENSE_WEIGHT`, `BM25_WEIGHT`.
- `BM25_FRESH_TOL` (disable BM25 if index drift exceeds this ratio; default 0.05).
- `PER_PAGE_CAP` (cap chunks per page after rerank; default 3).
- `LOG_REQUESTS` (set to `1` to log request timings).
- `API_KEY` (if set, required for `/upload` via `x-api-key` header).
- `MAX_UPLOAD_MB` (per-file upload limit, default 50).
- `RERANK_MODEL_DIR`, `EMBED_DIM_HINT`.
- `OLLAMA_BASE_URL` (used for embeddings).

## Notes / Gotchas
- BM25 is optional; if missing, retrieval is dense-only.
- `CUDA_VISIBLE_DEVICES` is blank in `docker-compose.yml` for `rag-app` to keep GPU for Ollama.
- `web` container uses Vite dev server at `:5173`; CORS configured in API for `:5500`.
- `/healthz` now reports Ollama/Chroma readiness and BM25 presence.
- Prompt context is budgeted to fit within `LLM_NUM_CTX - LLM_MAX_TOKENS - safety`.
- Retrieval adapts k based on query length and caps chunks per page.
- `AGENTS.md` is the agent entrypoint for context loading order.
- For 12GB GPUs (e.g., RTX 4070 Super), prefer smaller models and moderate context (e.g., `LLM_NUM_CTX=8192`, `LLM_MAX_TOKENS<=900`).

## Common Commands
- Start services: `docker compose up -d --build`
- Ingest after adding PDFs: `docker compose exec rag-app python /app/ingest.py`
- Ask question: `curl -s http://localhost:8080/answer -H "Content-Type: application/json" -d '{"question":"...","k":6}'`
