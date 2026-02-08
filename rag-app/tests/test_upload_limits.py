import importlib

from fastapi.testclient import TestClient


def load_app(monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    import app
    importlib.reload(app)
    return app


def test_upload_requires_api_key(monkeypatch):
    app = load_app(monkeypatch)
    client = TestClient(app.app)
    r = client.post("/upload", files=[("files", ("a.pdf", b"%PDF", "application/pdf"))])
    assert r.status_code == 401


def test_upload_size_limit(monkeypatch):
    app = load_app(monkeypatch)
    client = TestClient(app.app)
    big = b"x" * (2 * 1024 * 1024)
    r = client.post(
        "/upload",
        files=[("files", ("a.pdf", big, "application/pdf"))],
        headers={"x-api-key": "secret"},
    )
    assert r.status_code == 413
