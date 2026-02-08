# case-rag (offline MBA case RAG)

**What this is:** An offline-first RAG stack for analyzing MBA cases with citations.
- LLM via **Ollama** (default: `qwen2.5:14b`)
- Retrieval: **BGE-M3 embeddings** + **BM25** hybrid, reranked with **bge-reranker-v2-m3**
- Storage: **Chroma** (persisted to `./data`)

## Quick start
1) Install Docker + NVIDIA Container Toolkit.
2) (One-time online) fetch models:
   ```bash
   bash scripts/fetch_models.sh
   docker compose up -d ollama
   docker exec -it ollama ollama pull qwen2.5:14b
   # optional:
   # docker exec -it ollama ollama pull deepseek-r1:14b-qwen
   # docker exec -it ollama ollama pull llama3.1:8b-instruct
   ```
3) Copy `.env.example` to `.env` (tweak if desired).
4) Start services:
   ```bash
   docker compose up -d --build
   ```
5) Drop PDFs into `./cases/` and ingest:
   ```bash
   docker compose exec rag-app python /app/ingest.py
   ```
6) Ask a question (Postman or curl):
   ```bash
   curl -s http://localhost:8080/answer      -H "Content-Type: application/json"      -d '{"question":"Should we cut price on Alpha in Q4? Cite exhibits.","k":6}'
   ```

## Tuning
- `DENSE_WEIGHT` vs `BM25_WEIGHT`: raise `BM25_WEIGHT` for text-heavy cases; keep dense high for exhibit-driven content.
- For tougher logic, set `LLM_MODEL=deepseek-r1:14b-qwen` in `.env` and restart the `rag-app` service.
- Reduce `LLM_NUM_CTX` to `32768` if you hit VRAM limits.

## Structure & citations
Answers are structured as:
1) Issue
2) Options
3) Analysis (quant + risks)
4) Recommendation
5) What would change my mind

Every claim is backed by citations like `[Case / File / p.X / Exhibit]`.
