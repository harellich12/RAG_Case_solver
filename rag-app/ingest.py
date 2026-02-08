import os, re, json, uuid, pathlib, csv
from typing import List, Tuple
import fitz  # PyMuPDF
from rank_bm25 import BM25Okapi
import chromadb
from chromadb.config import Settings
# from FlagEmbedding import BGEM3FlagModel  <-- Removed
import requests

CASES_DIR  = os.environ.get("CASES_DIR", "/workspace/cases")
DATA_DIR   = os.environ.get("DATA_DIR", "/workspace/data")
COLL_NAME  = os.environ.get("COLLECTION_NAME", "cases")
CHROMA_HOST= os.environ.get("CHROMA_HOST","chroma")
CHROMA_PORT= int(os.environ.get("CHROMA_PORT","8000"))
# EMBED_DIR  = os.environ.get("EMBED_MODEL_DIR","/models/BAAI/bge-m3") <-- Unused
OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434")
EMBED_MODEL = "bge-m3"

TOPICS_CSV = os.path.join(CASES_DIR, "topics.csv")

os.makedirs(DATA_DIR, exist_ok=True)

def load_case_topics():
    m = {}
    if os.path.exists(TOPICS_CSV):
        with open(TOPICS_CSV, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                cid = (row["case_id"] or "").strip()
                topics = [(t.strip()) for t in (row["topics"] or "").split(",") if t.strip()]
                if cid: m[cid] = topics
    return m

case_topics = load_case_topics()

def extract_text_blocks(pdf_path: str) -> List[Tuple[int, str]]:
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text")
        text = re.sub(r'\s+', ' ', text).strip()
        pages.append((i+1, text))
    doc.close()
    return pages

def guess_exhibit_labels(text: str) -> str:
    m = re.search(r'(Exhibit\s+[A-Z]|\bExhibit\s+\d+)', text, re.I)
    return m.group(0) if m else ""

def split_sections(text: str) -> List[str]:
    """
    Split text into sections using simple structural cues (headings/exhibits).
    Falls back to the full text if no markers are found.
    """
    # Insert markers before common headings/exhibits to preserve them
    markers = [
        r"\bExhibit\s+\w+",
        r"\bAppendix\b",
        r"\bCase\s+Overview\b",
        r"\bBackground\b",
        r"\bSituation\b",
        r"\bProblem\b",
        r"\bDecision\b",
        r"\bRecommendation\b",
        r"\bConclusion\b",
    ]
    pattern = re.compile(r"(" + "|".join(markers) + r")", re.IGNORECASE)
    parts = []
    last = 0
    for m in pattern.finditer(text):
        if m.start() > last:
            parts.append(text[last:m.start()].strip())
        last = m.start()
    if last < len(text):
        parts.append(text[last:].strip())
    # Filter empties
    parts = [p for p in parts if p]
    return parts if parts else [text]

def chunk_text(text: str, max_words=800, overlap=120) -> List[str]:
    chunks = []
    for section in split_sections(text):
        words = section.split()
        if len(words) <= max_words:
            chunks.append(" ".join(words))
            continue
        start = 0
        while start < len(words):
            end = min(len(words), start + max_words)
            chunks.append(" ".join(words[start:end]))
            if end == len(words):
                break
            start = max(0, end - overlap)
    return chunks

from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm

def embed_single(text):
    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBED_MODEL, "prompt": text},
            timeout=120
        )
        resp.raise_for_status()
        return resp.json()["embedding"]
    except Exception as e:
        print(f"[!] Error embedding text: {e}")
        return None

def embed_dense(texts):
    """
    Get embeddings from Ollama (bge-m3) in parallel.
    """
    embeddings = []
    # Ollama handles concurrency well, but don't overload it. 4-8 workers is usually safe.
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(tqdm(executor.map(embed_single, texts), total=len(texts), desc="Embedding"))
    
    # Filter out failures (None) - wait, we need to align with texts for upsert.
    # If any failed, we have a problem. 
    # For now, if any failed, we should probably crash or fill with zeros?
    # Let's fill with zeros if failed to keep alignment, but log it.
    # Actually, if we return None, the upsert will fail or we need to filter both texts and embeddings.
    # Let's just assume success or crash.
    
    for i, res in enumerate(results):
        if res is None:
             # Create a zero vector of correct dimension? We don't know dim yet.
             # Just raise.
             raise RuntimeError(f"Failed to embed chunk {i}")
        embeddings.append(res)
        
    return embeddings

client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT, settings=Settings(allow_reset=False))
try:
    collection = client.get_collection(COLL_NAME)
except Exception:
    collection = client.create_collection(COLL_NAME)

BM25_JSON = os.path.join(DATA_DIR, "bm25_index.jsonl")

def tokenize(t: str):
    return re.findall(r"[A-Za-z0-9$%\-\.\,]+", t.lower())

def save_bm25_index(corpus_tokens, ids):
    with open(BM25_JSON, "w", encoding="utf-8") as f:
        for tok, _id in zip(corpus_tokens, ids):
            f.write(json.dumps({"id": _id, "tokens": tok}) + "\n")

def main():
    pdfs = sorted(pathlib.Path(CASES_DIR).rglob("*.pdf"))
    if not pdfs:
        print(f"[!] No PDFs found in {CASES_DIR}")
        return

    all_chunk_texts, all_ids, all_metas, bm25_tokens = [], [], [], []

    for pdf in pdfs:
        case_id = pdf.stem
        print(f"[*] Ingesting: {case_id}")
        pages = extract_text_blocks(str(pdf))

        for page_num, page_text in pages:
            exhibit = guess_exhibit_labels(page_text)
            chunks = chunk_text(page_text, max_words=800, overlap=120)
            for idx, ch in enumerate(chunks):
                _id = f"{case_id}::p{page_num}::c{idx}::{uuid.uuid4().hex[:8]}"
                meta = {
                    "case_id": case_id,
                    "page": page_num,
                    "chunk": idx,
                    "exhibit": exhibit,
                    "source_pdf": pdf.name,
                    "topics": ",".join(case_topics.get(case_id, [])),
                }
                all_chunk_texts.append(ch)
                all_ids.append(_id)
                all_metas.append(meta)
                bm25_tokens.append(tokenize(ch))

    print(f"[*] Embedding {len(all_chunk_texts)} chunks…")
    embeddings = embed_dense(all_chunk_texts)

    print("[*] Upserting into Chroma…")
    batch = 500
    for i in range(0, len(all_ids), batch):
        collection.upsert(
            ids=all_ids[i:i+batch],
            documents=all_chunk_texts[i:i+batch],
            embeddings=embeddings[i:i+batch],
            metadatas=all_metas[i:i+batch],
        )

    print("[*] Saving BM25 index…")
    save_bm25_index(bm25_tokens, all_ids)
    print("[*] Done.")

if __name__ == "__main__":
    main()
