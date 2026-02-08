# Case RAG — minimal web UI

Files:
- web/index.html
- CORS_PATCH.txt  (paste into rag-app/app.py after app = FastAPI(...))
- docker-compose.case-ui.fragment.yml (compose snippet)

Steps:
1) Paste the CORS block from CORS_PATCH.txt into rag-app/app.py, rebuild:
   docker compose build rag-app && docker compose up -d rag-app

2) Add the 'case-ui' service snippet to docker-compose.yml under services:, then:
   docker compose up -d case-ui
   # Open http://localhost:5500

If you prefer serving locally without NGINX:
  cd web && python3 -m http.server 5500
