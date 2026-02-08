# App Context (rag-app)

## Purpose
FastAPI service providing hybrid retrieval + RAG answering with citations over SSE.

## Key Files
- `rag-app/app.py`: API entrypoint.
- `rag-app/ingest.py`: ingestion pipeline (separate process).

## Core Flow (`/answer`)
1) Validate input.
2) Hybrid retrieve (dense + BM25) with rerank.
3) Build a context-limited prompt.
4) Stream tokens from Ollama via SSE.

## Endpoints
- `GET /healthz`: readiness for Ollama/Chroma + BM25 presence.
- `GET /status`: ingestion status (includes pending).
- `POST /upload`: save PDFs and trigger ingestion.
- `POST /answer`: SSE stream (meta, token, error, done).

## Retrieval
- Embeddings: Ollama `/api/embeddings` with model `bge-m3`.
- Hybrid scoring: normalized dense + normalized BM25 with weights.
- Rerank: `FlagReranker` (bge-reranker-v2-m3).
- Adaptive k: retrieval sizes increase for short queries, decrease for long queries.
- Diversity cap: per-page chunk limit (`PER_PAGE_CAP`, default 3).
- BM25 freshness: disabled if index drift vs Chroma exceeds `BM25_FRESH_TOL` (default 0.05).

## Prompt Budgeting
- Heuristic token estimate (1.3 tokens/word).
- Context truncated to fit `LLM_NUM_CTX - LLM_MAX_TOKENS - safety`.

## Error Handling
- Embedding failure -> SSE error with `type=error`.
- No hits -> friendly message (not “upload”).

## Debugging
- `POST /answer` accepts `debug: true` to include a `debug` block in the meta event.
- Debug meta includes retrieval params, BM25 usage, and prompt token estimates.
- `LOG_REQUESTS=1` logs basic timing metrics to stdout.

## Upload Limits
- If `API_KEY` is set, `/upload` requires `x-api-key`.
- `MAX_UPLOAD_MB` caps per-file size (default 50MB).

## Env Vars
See root `CONTEXT.md` for full list.
