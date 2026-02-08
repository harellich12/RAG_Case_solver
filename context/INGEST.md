# Ingestion Context (rag-app/ingest.py)

## Purpose
Ingest PDFs from `./cases/`, chunk, embed, and upsert into Chroma. Build BM25 index for hybrid retrieval.

## Steps
1) Discover PDFs under `CASES_DIR` recursively.
2) Extract per-page text via PyMuPDF.
3) Chunk text (default 800 words, 120 overlap).
4) Embed chunks via Ollama `/api/embeddings` using `bge-m3`.
5) Upsert into Chroma with metadata.
6) Save BM25 tokens to `./data/bm25_index.jsonl`.

## Metadata
- `case_id`, `page`, `chunk`, `exhibit`, `source_pdf`, `topics`.

## Known Constraints
- Embedding failures raise and stop ingest.
- No incremental ingest logic (rebuilds and upserts all).
- Uploads during ingestion are queued (pending) and will trigger a follow-up ingest.
