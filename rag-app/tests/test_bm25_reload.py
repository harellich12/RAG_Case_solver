import importlib
import json
from pathlib import Path


def test_bm25_reload_on_mtime_change(tmp_path, monkeypatch):
    bm25_path = tmp_path / "bm25_index.jsonl"
    bm25_path.write_text(json.dumps({"id": "a", "tokens": ["x"]}) + "\n")

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    import app
    importlib.reload(app)

    # Initial load
    app.maybe_reload_bm25()
    assert app.bm25_ids == ["a"]

    # Update file
    bm25_path.write_text(json.dumps({"id": "b", "tokens": ["y"]}) + "\n")
    app.maybe_reload_bm25()
    assert app.bm25_ids == ["b"]
