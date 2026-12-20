# Setup and Deployment

## Prerequisites

- Python `3.10+` (verified on Python `3.14.10`)
- Node.js `20+` and npm `10+` (verified on Node `v20.20.2`, npm `10.8.2`)
- Git `2.x` (verified on Git `2.53.0`)

## 1. Local Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
# Core API + validation runtime (also used by Vercel serverless)
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional: offline ML training, GroupKFold evaluation, and deck generation
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt

Set-Location frontend
npm install
npm run build
Set-Location ..
```

## 1b. Vercel Deployment Configuration
- [vercel.json](file:///d:/educate.ai2/vercel.json) builds `frontend/dist` and routes `/api/*` to the Python ASGI entrypoint [api/index.py](file:///d:/educate.ai2/api/index.py).
- When `VERCEL=1` is set, [backend/api.py](file:///d:/educate.ai2/backend/api.py) writes SQLite/JSONL runtime state to `/tmp/flowguard_data` and [backend/flowguard/scorer.py](file:///d:/educate.ai2/backend/flowguard/scorer.py) runs pure-JSON logistic regression weights (`ml/artifacts/risk_model_weights.json`) without heavy ML wheels.

Optional environment file: copy `.env.example` to `.env` if overriding defaults (no external LLM API keys are needed).

## 2. Acquiring / Refreshing Real OSS Benchmarks

`real_data/repos/` is gitignored so external repositories are not committed twice. If cloning into a fresh checkout:

```powershell
New-Item -ItemType Directory -Force -Path real_data\repos | Out-Null
$env:GIT_TERMINAL_PROMPT='0'
git clone --depth=120 https://github.com/cloudevents/spec.git real_data/repos/cloudevents-spec
git clone --depth=120 https://github.com/cloudevents/sdk-python.git real_data/repos/cloudevents-sdk-python
git clone --depth=120 https://github.com/modelcontextprotocol/modelcontextprotocol.git real_data/repos/mcp-spec
git clone --depth=120 https://github.com/asyncapi/spec-json-schemas.git real_data/repos/asyncapi-schemas
git clone --depth=120 https://github.com/frictionlessdata/specs.git real_data/repos/frictionless-specs
git clone --depth=60 https://github.com/box/box-openapi.git real_data/repos/box-openapi

.\.venv\Scripts\python.exe real_data\build_real_benchmark.py
.\.venv\Scripts\python.exe ml\real_eval.py
```

## 3. Running Tests & Application

```powershell
# Full unit, ML, API, real-data, and synthetic consumer test suite
.\.venv\Scripts\python.exe -m pytest tests synthetic_repo/tests -v

# Start FastAPI backend serving built frontend/dist
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8765
```

For frontend hot-reload development, run `npm run dev` inside `frontend/` (proxies `/api` to `127.0.0.1:8000` configured in [vite.config.ts](file:///d:/educate.ai2/frontend/vite.config.ts); update target port if running Uvicorn on `8765`).

## 4. Deployment Notes

- Runtime audit records are stored locally in `data/flowguard.db` (SQLite) and `data/audit_trail.jsonl`.
- Before exposing beyond localhost, place FastAPI behind an authenticated reverse proxy (TLS + OIDC/SSO) so reviewer identity on `/api/runs/{run_id}/approve` is verified server-side.
