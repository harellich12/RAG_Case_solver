# Web UI Context (web/)

## Purpose
React + Vite UI for chat + upload over SSE.

## Key Files
- `web/src/App.jsx`: app shell, SSE handling, status polling.
- `web/src/components/ChatInput.jsx`: input handling and send logic.
- `web/src/components/ChatMessage.jsx`: message render + citations.
- `web/src/components/UploadModal.jsx`: PDF upload modal.
- `web/vite.config.js`: `/api` proxy to `rag-app:8080`.

## API Usage
- `POST /api/answer` (SSE).
- `GET /api/status` (ingesting + pending flags).
- `POST /api/upload` (multipart).

## SSE Protocol
`meta` -> `token` stream -> `done` (error may appear).

## Debug Toggle
- Chat input includes a Debug toggle that sends `debug: true` in `/api/answer`.
- When present, debug metadata is rendered under assistant messages.
