# Docker Context

## Compose Services
- `ollama`: LLM host (GPU recommended).
- `chroma`: vector DB.
- `rag-app`: API service (FastAPI).
- `openwebui`: optional UI for Ollama.
- `web`: Vite dev server for the Case RAG UI.

## Volumes
- `./models`: local models (read-only in rag-app).
- `./cases`: PDFs.
- `./data`: Chroma + BM25 index.
