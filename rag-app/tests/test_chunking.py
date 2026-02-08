import importlib


def test_split_sections_detects_exhibit():
    import ingest
    importlib.reload(ingest)

    text = "Background The firm grew fast. Exhibit 3 Revenue by Year. More details."
    parts = ingest.split_sections(text)
    assert len(parts) >= 2
    assert any("Exhibit 3" in p for p in parts)


def test_chunk_text_preserves_small_sections():
    import ingest
    importlib.reload(ingest)

    text = "Background Short section. Exhibit A Short table."
    chunks = ingest.chunk_text(text, max_words=50, overlap=10)
    assert len(chunks) >= 2
