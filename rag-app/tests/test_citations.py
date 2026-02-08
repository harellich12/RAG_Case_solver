import importlib
import json

from fastapi.testclient import TestClient


class DummyResp:
    def __init__(self):
        self.status_code = 200

    def raise_for_status(self):
        return None

    def iter_lines(self):
        yield b'{"response": ""}'

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def load_app(monkeypatch):
    monkeypatch.setenv("LLM_NUM_CTX", "256")
    monkeypatch.setenv("LLM_MAX_TOKENS", "128")
    import app
    importlib.reload(app)
    return app


def test_citations_match_context_blocks(monkeypatch):
    app = load_app(monkeypatch)

    # Force only one block to fit
    def big_tokens(_text):
        return 600

    monkeypatch.setattr(app, "estimate_tokens", big_tokens)

    # Stub retrieval to return multiple hits
    hits = [("id1", {"doc": "doc1", "meta": {"case_id": "A", "page": 1, "source_pdf": "a.pdf", "exhibit": ""}}),
            ("id2", {"doc": "doc2", "meta": {"case_id": "B", "page": 2, "source_pdf": "b.pdf", "exhibit": ""}})]
    monkeypatch.setattr(app, "hybrid_retrieve", lambda *args, **kwargs: hits)

    # Stub Ollama generate
    monkeypatch.setattr(app.requests, "post", lambda *args, **kwargs: DummyResp())

    client = TestClient(app.app)
    r = client.post("/answer", json={"question": "x", "k": 2})
    assert r.status_code == 200

    # Parse first SSE meta line
    first_line = r.text.splitlines()[0]
    assert first_line.startswith("data:")
    payload = first_line[len("data:"):].strip()
    meta = json.loads(payload)
    assert len(meta["citations"]) == 1
