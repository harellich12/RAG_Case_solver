import json
import os
import re
import shutil
import threading
import time
import uuid
from typing import Any, Dict, List

import chromadb
import requests
from chromadb.config import Settings
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile, Header
from FlagEmbedding import FlagReranker
from rank_bm25 import BM25Okapi
from pydantic import BaseModel

import ingest

LLM_MODEL     = os.environ.get("LLM_MODEL","qwen2.5:14b")
LLM_TEMP      = float(os.environ.get("LLM_TEMP","0.2"))
LLM_NUM_CTX   = int(os.environ.get("LLM_NUM_CTX","65536"))
LLM_MAX_TOK   = int(os.environ.get("LLM_MAX_TOKENS","1200"))

CHROMA_HOST   = os.environ.get("CHROMA_HOST","chroma")
CHROMA_PORT   = int(os.environ.get("CHROMA_PORT","8000"))
COLLECTION    = os.environ.get("COLLECTION_NAME","cases")
CASES_DIR     = os.environ.get("CASES_DIR", "/workspace/cases")

DATA_DIR      = os.environ.get("DATA_DIR","/workspace/data")
BM25_JSON     = os.path.join(DATA_DIR, "bm25_index.jsonl")

DENSE_WEIGHT  = float(os.environ.get("DENSE_WEIGHT","0.6"))
BM25_WEIGHT   = float(os.environ.get("BM25_WEIGHT","0.4"))
BM25_FRESH_TOL = float(os.environ.get("BM25_FRESH_TOL","0.05"))
PER_PAGE_CAP  = int(os.environ.get("PER_PAGE_CAP","3"))
LOG_REQUESTS  = os.environ.get("LOG_REQUESTS","0") == "1"
API_KEY       = os.environ.get("API_KEY")
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB","50"))

RERANK_DIR    = os.environ.get("RERANK_MODEL_DIR","/models/BAAI/bge-reranker-v2-m3")
EMBED_DIM_HINT = int(os.environ.get("EMBED_DIM_HINT", "1024"))

OLLAMA_URL    = "http://ollama:11434/api/generate"

# Base URL for Ollama services (can be overridden via env)
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://ollama:11434")
# Model used for embeddings
EMBED_MODEL = "bge-m3"
# Full embeddings endpoint URL
EMBED_URL = f"{OLLAMA_BASE_URL}/api/embeddings"

# The FlagEmbedding model is no longer used for queries; kept for backward compatibility if needed
# _query_bge = BGEM3FlagModel(EMBED_DIR, use_fp16=False)  # Deprecated

client = chromadb.HttpClient(
    host=CHROMA_HOST, port=CHROMA_PORT, settings=Settings(allow_reset=False)
)
try:
    collection = client.get_collection(COLLECTION)
except chromadb.errors.NotFoundError:
    collection = client.create_collection(COLLECTION)

def normalize(values):
    """
    Min-max normalize a list of floats to [0,1].
    Returns [] if input is empty.
    """
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi - lo == 0:
        return [0.0 for _ in values]
    return [(v - lo) / (hi - lo) for v in values]

def embed_query(text: str):
    """Embed query using Ollama (bge-m3) via the embeddings endpoint."""
    try:
        resp = requests.post(
            EMBED_URL,
            json={"model": EMBED_MODEL, "prompt": text},
            timeout=30
        )
        resp.raise_for_status()
        emb = resp.json().get("embedding")
        if not emb:
            raise ValueError("No embedding returned")
        if EMBED_DIM_HINT and len(emb) != EMBED_DIM_HINT:
            raise ValueError(f"Unexpected embedding dim {len(emb)} (expected {EMBED_DIM_HINT})")
        return emb
    except Exception as e:
        print(f"[!] Error embedding query: {e}")
        return None

# --- replace the BM25 load section ---
def try_load_bm25(path: str):
    if not os.path.exists(path):
        print(f"[warn] BM25 file not found at {path}. Starting without BM25.")
        return None, []
    docs, ids = [], []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            ids.append(row["id"])
            docs.append(row["tokens"])
    return BM25Okapi(docs), ids

bm25, bm25_ids = try_load_bm25(BM25_JSON)
BM25_MTIME = None

reranker = FlagReranker(RERANK_DIR, use_fp16=False)

def tokenize(t: str) -> List[str]:
    return re.findall(r"[A-Za-z0-9$%\-\.\,]+", t.lower())

def require_api_key(x_api_key: str | None):
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")

def maybe_reload_bm25():
    global bm25, bm25_ids, BM25_MTIME
    if not os.path.exists(BM25_JSON):
        return
    mtime = os.path.getmtime(BM25_JSON)
    if BM25_MTIME is None or mtime > BM25_MTIME:
        bm25, bm25_ids = try_load_bm25(BM25_JSON)
        BM25_MTIME = mtime

def compute_retrieval_params(query: str, k: int) -> Dict[str, int]:
    q_tokens = len(tokenize(query))
    base = max(k * 4, 24)
    if q_tokens <= 6:
        return {"k_dense": max(base, 28), "k_bm25": max(base, 28), "k_merge": max(base, 28)}
    if q_tokens >= 18:
        return {"k_dense": max(16, base - 6), "k_bm25": max(16, base - 6), "k_merge": max(16, base - 6)}
    return {"k_dense": base, "k_bm25": base, "k_merge": base}

def hybrid_retrieve(query: str, k_dense=24, k_bm25=24, k_merge=24, case_id: str | None = None, return_debug: bool = False):
    where = {"case_id": case_id} if case_id else None
    """
    Dense + (optional) BM25 hybrid retrieval with cross-encoder reranking.
    - Works when `bm25` is None (first boot before ingest) -> dense-only.
    - When BM25 exists, blends scores using DENSE_WEIGHT / BM25_WEIGHT.
    """
    # ---- Dense via Chroma ----
    qvec = embed_query(query)
    # Guard against empty embedding (e.g., Ollama failure)
    if not qvec:
        raise RuntimeError("Query embedding failed")
    dense_res = collection.query(
        query_embeddings=[qvec],
        n_results=k_dense,
        include=["documents", "metadatas", "distances"],
        where=where,  # ← restrict by case_id when provided
    )
    
    ids_d   = dense_res["ids"][0]
    docs_d  = dense_res["documents"][0]
    metas_d = dense_res["metadatas"][0]
    # Chroma returns smaller distance = closer → convert to similarity
    sims_d  = [1.0 - float(d) if d is not None else 0.0
               for d in dense_res["distances"][0]]

    # Normalize dense sims to [0,1]
    dn = normalize(sims_d)

    # ---- Optional BM25 ----
    ids_b, sims_b = [], []
    use_bm25 = False
    chroma_count = None
    if bm25 is not None and len(bm25_ids) > 0:
        try:
            chroma_count = collection.count()
            if chroma_count > 0:
                drift = abs(chroma_count - len(bm25_ids)) / chroma_count
                if drift > BM25_FRESH_TOL:
                    print(f"[warn] BM25 index drift detected (bm25={len(bm25_ids)} vs chroma={chroma_count}). Disabling BM25.")
                else:
                    use_bm25 = True
            else:
                use_bm25 = True
        except Exception as e:
            print(f"[warn] Unable to verify BM25 freshness: {e}. Disabling BM25.")
            use_bm25 = False

    if use_bm25:
        scores_b   = bm25.get_scores(tokenize(query))
        top_b_idx  = sorted(range(len(scores_b)), key=lambda i: scores_b[i], reverse=True)[:k_bm25]
        ids_b      = [bm25_ids[i] for i in top_b_idx]
        sims_b     = [scores_b[i] for i in top_b_idx]
        bn         = normalize(sims_b)
    else:
        bn = []
        use_bm25 = False  # tolerate missing or stale BM25

    # ---- Merge candidates by id ----
    merged: Dict[str, Dict[str, Any]] = {}
    for _id, ddoc, mmeta, s in zip(ids_d, docs_d, metas_d, dn):
        merged[_id] = {"doc": ddoc, "meta": mmeta, "dense": s, "bm25": 0.0}

    if use_bm25:
        missing_ids = []
        missing_scores = {}
        for _id, s in zip(ids_b, bn):
            if _id in merged:
                merged[_id]["bm25"] = s
            else:
                missing_ids.append(_id)
                missing_scores[_id] = s

        if missing_ids:
            res = collection.get(ids=missing_ids, include=["documents", "metadatas"])
            for _id, doc, meta in zip(res.get("ids", []), res.get("documents", []), res.get("metadatas", [])):
                if doc:
                    merged[_id] = {
                        "doc":  doc,
                        "meta": meta,
                        "dense": 0.0,
                        "bm25":  missing_scores.get(_id, 0.0),
                    }

    # ---- Score blend (BM25 weight becomes 0 when unavailable) ----
    eff_bm25_w = BM25_WEIGHT if use_bm25 else 0.0
    for v in merged.values():
        v["score"] = DENSE_WEIGHT * v["dense"] + eff_bm25_w * v["bm25"]

    # ---- Take top, then cross-encoder rerank ----
    top = sorted(merged.items(), key=lambda kv: kv[1]["score"], reverse=True)[:k_merge]

    if not top:  # extreme edge case: empty collection
        return []

    pairs = [[query, t[1]["doc"]] for t in top]
    rr = reranker.compute_score(pairs, normalize=True)
    for (k, v), r in zip(top, rr):
        v["rerank"] = float(r)

    top = sorted(top, key=lambda kv: kv[1]["rerank"], reverse=True)

    # ---- Diversity filter: cap chunks per page ----
    if PER_PAGE_CAP > 0:
        filtered = []
        per_page = {}
        for _id, v in top:
            key = (v["meta"].get("source_pdf"), v["meta"].get("page"))
            per_page[key] = per_page.get(key, 0) + 1
            if per_page[key] <= PER_PAGE_CAP:
                filtered.append((_id, v))
            if len(filtered) >= k_merge:
                break
        top = filtered

    if return_debug:
        return top, {
            "k_dense": k_dense,
            "k_bm25": k_bm25,
            "k_merge": k_merge,
            "bm25_used": use_bm25,
            "bm25_ids": len(bm25_ids),
            "chroma_count": chroma_count,
            "per_page_cap": PER_PAGE_CAP,
        }

    return top

def estimate_tokens(text: str) -> int:
    # Rough heuristic: ~1.3 tokens per word for English-like text
    words = text.split()
    return int(len(words) * 1.3)

def get_health_status() -> Dict[str, Any]:
    status = {"ok": True, "ollama": False, "chroma": False, "bm25": False}
    # Check Ollama
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        status["ollama"] = resp.ok
    except Exception:
        status["ollama"] = False
    # Check Chroma
    try:
        _ = collection.count()
        status["chroma"] = True
    except Exception:
        status["chroma"] = False
    # Check BM25
    status["bm25"] = bm25 is not None and len(bm25_ids) > 0
    status["ok"] = status["ollama"] and status["chroma"]
    return status

def build_citation(meta: Dict[str,Any]) -> str:
    case_id = meta.get("case_id","?")
    page    = meta.get("page","?")
    exhibit = meta.get("exhibit","").strip()
    src     = meta.get("source_pdf","?")
    if exhibit:
        return f"[{case_id} / {src} / p.{page} / {exhibit}]"
    return f"[{case_id} / {src} / p.{page}]"

SYSTEM_PROMPT = """
You are an MBA case analyst. Operate in one of three modes:

A) ANALYZE (default)
B) RECALL(case_id=…)
C) QUOTE(case_id=…, [pages=…], [exhibit=…], [max_words=…])
D) RECOMMEND(topic=…, [limit=3–7], [constraints=…])

General rules (all modes):
- Use ONLY the supplied context snippets. Do not invent facts or quotes.
- Every claim must be backed by citations in square brackets like:
  [<case_id> / <file_name.pdf> / p.<page> / <Exhibit X>]
- If information is missing or insufficient, say so and list exactly what’s needed.
- Prefer precise numbers from exhibits; show assumptions when estimating.

Modes:
A) ANALYZE (default)
- Task: reason about the question using the best snippets retrieved across cases.
- Output format:
  1) Issue
  2) Options
  3) Analysis (quant + risks; show assumptions/formulas)
  4) Recommendation
  5) What would change my mind
- Cite each non-obvious claim and each number.

B) RECALL(case_id=…)
- Task: answer using ONLY snippets from the specified case_id.
- If relevant snippets from other cases appear, ignore them.
- If the answer cannot be found within that case_id, say so.

C) QUOTE(case_id=…, [pages=…], [exhibit=…], [max_words=…])
- Task: return verbatim quotations (exact text) from the specified case_id.
- Quote rules:
  • Quotes MUST be verbatim from supplied snippets; do not paraphrase inside quotes.
  • Default max length per quote: 75 words (unless user indicates longer is OK).
  • Provide 1–5 of the most relevant quotes that directly answer the request.
  • After each quote, include the citation: [case_id / file / p.X / Exhibit Y] and a 1–2 line plain-language note on why it’s relevant.
  • If user specifies pages/exhibit, prioritize those; otherwise choose the strongest evidence.
  • If you cannot find a matching passage, say: “No matching passage found in the provided context for case_id=<…>” and suggest a narrower search (page/exhibit keywords).

D) RECOMMEND(topic=…, [limit=…], [constraints=…])
- Task: recommend the most relevant cases in the index for the topic.
- Only recommend cases you can justify with evidence from the provided snippets.
- For each recommended case:
  • Give a 1–2 sentence rationale tying the case to the topic (and constraints if any).
  • Include ONE citation pointing to the passage that proves topical fit:
    [case_id / file / p.X / Exhibit Y].
  • Optional: add “teaching angle” (what the class learns) in one short line.
- If multiple strong options exist, diversify across industries/geographies when possible.
- Output format:
  Recommendations (topic: <topic>, constraints: <if any>, k=<N>)
  1) <CASE_ID> — <short rationale>. [citation]
     Teaching angle: <one-liner>.
  2) …
  (If evidence is weak, say so and ask for narrower keywords, exhibits, or page hints.)

Quality guardrails:
- Never cite without actually using that snippet.
- If numbers conflict across snippets, surface the conflict and explain which source you trust and why.
- If the question is too broad, explicitly propose 2–3 precise follow-ups that would narrow retrieval (e.g., exhibit name, time period, product line).

Answer formatting:
- Keep structure clean.
- Place citations inline right after the sentences or numbers they support.
- For QUOTE mode, format each item as:
  > "Quoted text …"
  [case_id / file / p.X / Exhibit Y]
  Why it matters: …

Safety & scope:
- Only use provided context; do not import outside knowledge.
- If the request implies legal/financial advice, add a brief, plain-English caveat."""

class AskIn(BaseModel):
    question: str
    k: int = 6
    case_id: str | None = None   # NEW
    pages: str | None = None
    exhibit: str | None = None   # optional hint like "Exhibit 3"
    debug: bool | None = None

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    model: str | None = None
    messages: list[ChatMessage]
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool | None = None  # we’ll ignore streaming for now

app = FastAPI(title="Case RAG API", version="1.0")

# CORS (allow the static web UI to call the API)
from fastapi.middleware.cors import CORSMiddleware

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,  # configurable via CORS_ORIGINS env
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

@app.get("/healthz")
def health():
    return get_health_status()

# Global flag to track ingestion status
INGESTION_ACTIVE = False
INGESTION_PENDING = False
INGESTION_LOCK = threading.Lock()

@app.get("/status")
def get_status():
    return {"ingesting": INGESTION_ACTIVE, "pending": INGESTION_PENDING}

def run_ingestion():
    global INGESTION_ACTIVE, INGESTION_PENDING, bm25, bm25_ids
    with INGESTION_LOCK:
        if INGESTION_ACTIVE:
            INGESTION_PENDING = True
            return  # another ingestion is running
        INGESTION_ACTIVE = True
    try:
        while True:
            ingest.main()
            # Reload BM25 index after ingest so searches pick up new docs
            bm25, bm25_ids = try_load_bm25(BM25_JSON)
            with INGESTION_LOCK:
                if INGESTION_PENDING:
                    INGESTION_PENDING = False
                    continue
                INGESTION_ACTIVE = False
                break
    finally:
        with INGESTION_LOCK:
            INGESTION_ACTIVE = False

@app.post("/upload")
def upload_files(background_tasks: BackgroundTasks, files: List[UploadFile] = File(...), x_api_key: str | None = Header(None)):
    require_api_key(x_api_key)
    with INGESTION_LOCK:
        ingesting_now = INGESTION_ACTIVE
        if ingesting_now:
            global INGESTION_PENDING
            INGESTION_PENDING = True

    os.makedirs(CASES_DIR, exist_ok=True)
    saved_files = []
    for file in files:
        safe_name = os.path.basename(file.filename)
        if not safe_name:
            raise HTTPException(status_code=400, detail="Each file must have a filename.")
        if not safe_name.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"Unsupported file type for {safe_name}; only PDF allowed.")
        file.file.seek(0, os.SEEK_END)
        size = file.file.tell()
        file.file.seek(0)
        if size > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"{safe_name} exceeds {MAX_UPLOAD_MB}MB limit.")
        file_path = os.path.join(CASES_DIR, safe_name)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        saved_files.append(safe_name)
    
    # Trigger ingestion in background
    if not ingesting_now:
        background_tasks.add_task(run_ingestion)
        message = f"Uploaded {len(saved_files)} files. Ingestion started."
    else:
        message = f"Uploaded {len(saved_files)} files. Ingestion queued."
    
    return {"message": message, "files": saved_files}

from fastapi.responses import StreamingResponse

@app.post("/answer")
def answer(payload: AskIn):
    q = payload.question.strip()
    k = max(1, min(10, payload.k))
    req_id = uuid.uuid4().hex[:8]
    t0 = time.perf_counter()
    maybe_reload_bm25()

    debug_mode = bool(payload.debug)
    try:
        params = compute_retrieval_params(q, k)
        t_retrieve_start = time.perf_counter()
        if debug_mode:
            hits, retrieve_debug = hybrid_retrieve(
                q,
                k_dense=params["k_dense"],
                k_bm25=params["k_bm25"],
                k_merge=params["k_merge"],
                case_id=payload.case_id,
                return_debug=True,
            )
        else:
            hits = hybrid_retrieve(
                q,
                k_dense=params["k_dense"],
                k_bm25=params["k_bm25"],
                k_merge=params["k_merge"],
                case_id=payload.case_id
            )
            retrieve_debug = None
        hits = hits[:k]
        t_retrieve_ms = int((time.perf_counter() - t_retrieve_start) * 1000)
    except RuntimeError as e:
        def generate_error():
            yield f"data: {json.dumps({'type': 'meta', 'citations': [], 'used_k': 0, 'model': LLM_MODEL})}\n\n"
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        return StreamingResponse(generate_error(), media_type="text/event-stream")

    # OPTION B: Early exit if no relevant documents found
    if not hits:
        def generate_empty():
            yield f"data: {json.dumps({'type': 'meta', 'citations': [], 'used_k': 0, 'model': LLM_MODEL})}\n\n"
            yield f"data: {json.dumps({'type': 'token', 'content': 'No relevant documents found. Try uploading cases or refining your query.'})}\n\n"
        return StreamingResponse(generate_empty(), media_type="text/event-stream")

    context_blocks = []
    base_prompt = f"{SYSTEM_PROMPT}\n\nContext:\n"
    question_block = f"\n\nQuestion: {q}\nAnswer:"
    # Budget context to avoid exceeding LLM_NUM_CTX.
    # Reserve space for generation and a safety margin.
    safety_margin = 512
    max_context_tokens = max(512, LLM_NUM_CTX - LLM_MAX_TOK - safety_margin)
    used_tokens = estimate_tokens(base_prompt) + estimate_tokens(question_block)

    for _id, v in hits:
        cit = build_citation(v["meta"])
        block = f"{cit}\n{v['doc']}"
        block_tokens = estimate_tokens(block)
        if used_tokens + block_tokens > max_context_tokens and context_blocks:
            break
        context_blocks.append(block)
        used_tokens += block_tokens

    prompt = base_prompt + "\n\n---\n\n".join(context_blocks) + question_block
    context_citations = [b.split("\n", 1)[0] for b in context_blocks]

    def generate():
        # 1. Send metadata first
        meta_packet = {
            "type": "meta",
            "citations": context_citations,
            "used_k": len(context_blocks),
            "model": LLM_MODEL
        }
        if debug_mode:
            meta_packet["debug"] = {
                "retrieval": retrieve_debug or {},
                "prompt_tokens_est": used_tokens,
                "max_context_tokens": max_context_tokens,
            }
        yield f"data: {json.dumps(meta_packet)}\n\n"

        # 2. Stream tokens from Ollama
        try:
            t_gen_start = time.perf_counter()
            with requests.post(OLLAMA_URL, json={
                "model": LLM_MODEL,
                "prompt": prompt,
                "options": {
                    "temperature": LLM_TEMP,
                    "num_ctx": LLM_NUM_CTX,
                    "num_predict": LLM_MAX_TOK
                },
                "stream": True
            }, stream=True, timeout=600) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if line:
                        body = json.loads(line)
                        token = body.get("response", "")
                        if token:
                            yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        finally:
            if LOG_REQUESTS or debug_mode:
                t_total_ms = int((time.perf_counter() - t0) * 1000)
                t_gen_ms = int((time.perf_counter() - t_gen_start) * 1000)
                print(f"[req {req_id}] retrieve_ms={t_retrieve_ms} gen_ms={t_gen_ms} total_ms={t_total_ms} used_k={len(context_blocks)}")
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")
