#!/usr/bin/env bas
source /mnt/c/Users/Harel-PC/.env/bin/activate
set -euo pipefail

mkdir -p ./models

echo "[*] Downloading BGE-M3 (embeddings)…"
huggingface-cli download BAAI/bge-m3 --local-dir ./models/BAAI/bge-m3 --exclude "onnx/*"

echo "[*] Downloading BGE reranker v2 m3…"
huggingface-cli download BAAI/bge-reranker-v2-m3 --local-dir ./models/BAAI/bge-reranker-v2-m3 --exclude "onnx/*"

echo "[*] Done. You can now run fully offline."
