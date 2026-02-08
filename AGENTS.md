# Agent Guide

This repository uses layered context. Always start with `CONTEXT.md`, then load only the relevant `context/*.md` files for the area you are working on.

## Start Here
1) Read `CONTEXT.md` (entry point).
2) Pick the relevant context module(s) below.

## Context Modules
- API changes: `context/APP.md` + `context/API.md`
- Ingestion changes: `context/INGEST.md`
- UI changes: `context/WEB_UI.md`
- Docker/ops changes: `context/DOCKER.md` + `context/OPS.md`
- Retrieval tuning: `context/TUNING.md`

## Debugging Guidance
- If debugging retrieval quality, read `context/TUNING.md` and use `debug: true` on `/answer`.
- If debugging ingestion, check `context/INGEST.md` and `/status`.
