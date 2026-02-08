# API

## `GET /healthz`
Returns `{ ok, ollama, chroma, bm25 }`.

## `GET /status`
Returns `{ ingesting, pending }`.

## `POST /upload`
Multipart field: `files` (PDF only).
Response: `{ message, files }`.
If `API_KEY` is set, pass `x-api-key` header.
Max file size enforced by `MAX_UPLOAD_MB`.

## `POST /answer`
JSON:
```json
{
  "question": "...",
  "k": 6,
  "case_id": "OptionalCaseId",
  "pages": "Optional",
  "exhibit": "Optional",
  "debug": true
}
```

SSE events:
- `meta`: `{ citations, used_k, model, debug? }`
- `token`: `{ content }`
- `error`: `{ content }`
- `done`
