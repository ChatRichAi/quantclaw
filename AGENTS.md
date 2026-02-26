# AGENTS.md

## Cursor Cloud specific instructions

### Project overview

QuantClaw Pro v2.0 / Quant EvoMap — a Python quantitative trading system combining MBTI-based stock classification with a Darwinian strategy evolution ecosystem. Pure Python (no JS/TS), no formal test suite, no Docker.

### Hardcoded paths workaround

The codebase hardcodes `/Users/oneday/.openclaw/workspace/quantclaw` in many files. A symlink must exist pointing that path to `/workspace`:

```
sudo mkdir -p /Users/oneday/.openclaw/workspace
sudo ln -sf /workspace /Users/oneday/.openclaw/workspace/quantclaw
```

This is done by the update script automatically on each VM startup.

### Key services

| Service | Command | Port | Notes |
|---|---|---|---|
| **QuantClaw v2 analysis** | `python3 quantclaw_v2.py` | — | Runs portfolio analysis demo; fetches live Yahoo Finance data |
| **API gateway** | `python3 -m uvicorn api_server:app --host 127.0.0.1 --port 8889` | 8889 | FastAPI server; uses SQLite DBs in workspace root |
| **Research CLI** | `python3 run_research.py {demo,fetch,test,analyze}` | — | `--ticker TICKER` for analyze; `fetch` hits arXiv API |

### Dependencies

All required: `numpy pandas scipy yfinance requests fastapi uvicorn aiohttp schedule`. Optional (gracefully degrade): `py2neo` (Neo4j), `ib_insync` (Interactive Brokers).

### Gotchas

- `py2neo` is optional; knowledge graph runs in mock/SQLite mode without it (warning: `py2neo not installed. Running in mock mode.` is expected).
- The `GET /api/v1/genes` endpoint has a pre-existing 500 error when listing genes; other endpoints work fine.
- No `requirements.txt` exists in the repo despite the README referencing one; `requirements-evomap.txt` only lists `fastapi` and `uvicorn`.
- No automated test suite (`pytest`, `unittest`, etc.) exists in this codebase.
- No linter configuration exists (no `pyproject.toml`, `setup.cfg`, `.flake8`, etc.).
- `run_research.py analyze` requires `--ticker TICKER` flag (not a positional argument).
- ArXiv fetching and yfinance both require internet access.
