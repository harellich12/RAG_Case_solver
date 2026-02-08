# API Context

## Endpoints
- `GET /healthz`
  - Returns readiness status for Ollama, Chroma, and BM25.
- `GET /status`
  - `{ ingesting: bool, pending: bool }`
- `POST /upload`
  - Multipart: `files` (PDF only).
  - Response: `{ message, files }`.
  - If `API_KEY` is set, pass `x-api-key`.
  - Max file size enforced by `MAX_UPLOAD_MB`.
- `POST /answer`
  - JSON: `{ question, k?, case_id?, pages?, exhibit?, debug? }`
  - SSE stream: `meta`, `token`, `error`, `done`.

## SSE `meta`
- `citations`: list of citation strings.
- `used_k`: number of context blocks.
- `model`: LLM model string.
- `debug` (optional): retrieval params, BM25 usage, prompt token estimates.

## Error Handling
- Embedding failure returns `type=error`.
- No hits returns a friendly “No relevant documents found…” message.
