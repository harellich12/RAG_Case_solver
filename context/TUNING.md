# Retrieval Tuning Context

## Key Knobs
- `DENSE_WEIGHT` / `BM25_WEIGHT`: balance semantic vs lexical retrieval.
- `BM25_FRESH_TOL`: disable BM25 if index drift exceeds this ratio.
- `PER_PAGE_CAP`: limit chunks per page after rerank.
- Adaptive k logic: in `compute_retrieval_params`.

## Heuristics (current defaults)
- Short queries (<=6 tokens): increase candidate pool.
- Long queries (>=18 tokens): reduce candidate pool.
- Balanced depth: `PER_PAGE_CAP=3`.

## When To Adjust
- Exhibit‑heavy questions: raise BM25 weight, raise `PER_PAGE_CAP`.
- Narrative/strategy: keep balanced cap, slightly reduce BM25.
- Frequent ingest updates: increase `BM25_FRESH_TOL` to avoid disabling BM25.
