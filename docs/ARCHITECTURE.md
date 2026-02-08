# Architecture Overview

## Flow
1) PDFs in `./cases/`
2) `ingest.py` extracts text, chunks, embeds, and upserts to Chroma
3) BM25 index built in `./data/bm25_index.jsonl`
4) `/answer` retrieves (dense + BM25), reranks, builds prompt
5) Ollama generates via SSE to the UI

## Services
- `ollama`: LLM + embeddings
- `chroma`: vector DB
- `rag-app`: FastAPI API
- `web`: Vite + React UI

## Diagram (Mermaid)
```mermaid
flowchart LR
  subgraph Ingest
    C[Cases PDF<br/>./cases] --> I[ingest.py]
    I -->|chunks + embeddings| CH[(Chroma)]
    I -->|tokens| BM[BM25 Index<br/>./data/bm25_index.jsonl]
  end

  subgraph Runtime
    UI[Web UI] -->|/answer SSE| API[rag-app FastAPI]
    API -->|dense query| CH
    API -->|BM25 scores| BM
    API -->|rerank + prompt| O[Ollama]
    O -->|tokens SSE| API
  end
```

## Diagram (ASCII)
```
PDFs -> ingest.py -> Chroma
            |        |
            v        |
         BM25 index  |
                     |
UI -> /answer -> rag-app -> Ollama
         ^               |
         |---- SSE -------|
```
