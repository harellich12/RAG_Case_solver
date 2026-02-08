# Retrieval Tuning

## Weights
- `DENSE_WEIGHT` / `BM25_WEIGHT` control the hybrid balance.
- Increase `BM25_WEIGHT` for term‑exact queries and exhibit lookups.

## Freshness
- `BM25_FRESH_TOL` disables BM25 if it drifts from Chroma count.
- Use lower values when ingestion is rare.

## Diversity
- `PER_PAGE_CAP` limits chunks per page after rerank.
- Increase if key evidence is concentrated on a single page.

## Adaptive k
Short queries get more candidates; long queries get fewer.
Adjust thresholds in `compute_retrieval_params`.
