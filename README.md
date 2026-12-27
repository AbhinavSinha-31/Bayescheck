# BayesCheck

**Understand Your Data. Validate Your Statistics. Trust Your Results.**

BayesCheck is an open-source web application that is being built to help people check statistical
assumptions, choose suitable tests, run them and interpret the results responsibly.

> **Status: Phase 1 of 10 is complete and Phase 2 is in development.** The API can store and profile
> datasets on your own computer, but **the interface cannot upload them and no statistical method can
> be run yet.**

Demo: <https://bayescheck.netlify.app>. Its API runs on a free server that sleeps when idle, so the
first visit can take about a minute to connect.

Despite the name, all currently planned methods are frequentist.

## What works today

| Phase 1, available now | Planned, not available yet |
| --- | --- |
| API with health, system information and workspace summary | Dataset upload, validation, preview and profiling (Phase 2) |
| Overview, Documentation and Settings pages | Descriptive statistics and hypothesis tests (Phases 3 and 4) |
| Live connection status and module availability | Assumption checks and test recommendations (Phases 5 and 6) |
| Pages that describe each planned module | Diagnostics and reports (Phases 7 and 8) |

The interface shows "0 of 6 available" for modules because none of the planned ones exist yet. The
[implementation plan](docs/implementation-plan.md) describes every phase.

## Technology

| Part | Built with |
| --- | --- |
| Interface | TypeScript, React, Vite, Tailwind CSS, TanStack Query, Zod |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Storage | SQLite, for workspace metadata only |
| Tests | pytest, Vitest, Playwright |

NumPy, pandas, SciPy, Statsmodels and scikit-learn are installed for later phases. Phase 1 only
reports their versions.

## Architecture

```text
Browser ── interface (static files) ── /api/v1 requests ──> FastAPI ──> SQLite
```

- `backend/` holds the API. `create_app` in `backend/app/main.py` builds the application.
- `frontend/` holds the interface. It performs no calculations and shows only what the API returns.
- In development, Vite forwards `/api` to port 8000, so both parts share one origin. When deployed,
  they have separate addresses: the interface uses `VITE_API_BASE_URL`, and the API must allow the
  interface's address in `BAYESCHECK_CORS_ORIGINS`.

See [docs/architecture.md](docs/architecture.md) for details.

## Run it locally

You need Python 3.11 or newer and Node.js 22.22 or newer. CI tests Python 3.11 and 3.13.

Terminal 1, the API:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:create_app --factory --reload
```

Terminal 2, the interface:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The API reference is at <http://localhost:5173/api/docs>; that page
loads its viewer from a public CDN, so it needs an internet connection.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `BAYESCHECK_DATA_DIR` | `.bayescheck` | Where workspace metadata is stored |
| `BAYESCHECK_ENVIRONMENT` | `development` | `development`, `test` or `production`; shown in Settings |
| `BAYESCHECK_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `BAYESCHECK_CORS_ORIGINS` | local port 5173 | JSON list of allowed browser origins |
| `BAYESCHECK_ENABLE_DATASETS` | on, but off in production | Whether the dataset API exists. Read [SECURITY.md](SECURITY.md) before turning it on in production |
| `BAYESCHECK_ALLOWED_HOSTS` | this computer | JSON list of host names the dataset API answers to |
| `BAYESCHECK_MAX_UPLOAD_BYTES` | `50000000` | Largest file |
| `BAYESCHECK_MAX_CELLS` | `5000000` | Most cells in a file |
| `BAYESCHECK_MAX_COLUMNS` | `500` | Most columns in a file |
| `BAYESCHECK_MAX_STORAGE_BYTES` | `1000000000` | Most space for all datasets |
| `VITE_API_BASE_URL` | empty | Address of the API if it has a different origin, without `/api/v1` |
| `VITE_GITHUB_URL` | empty | Repository link shown in the sidebar; must start with `https://` |

Backend values can go in `backend/.env`, frontend values in `frontend/.env`. See the
`.env.example` files. `VITE_` values are built into the public JavaScript, so never put a secret in
them.

## Deploy it

Both services have free tiers. Read [SECURITY.md](SECURITY.md) first. Deploy the API first, because
the interface needs its address.

### 1. API on Render

Create a **Web Service** from the repository:

| Setting | Value |
| --- | --- |
| Language | Python 3 |
| Branch | `main` |
| Root directory | `backend` |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT --no-access-log` |
| Health check path | `/api/v1/health` |

| Environment variable | Value |
| --- | --- |
| `PYTHON_VERSION` | `3.13.5` |
| `BAYESCHECK_ENVIRONMENT` | `production` |
| `BAYESCHECK_LOG_LEVEL` | `INFO` |
| `BAYESCHECK_CORS_ORIGINS` | `["https://bayescheck.netlify.app"]` |

`BAYESCHECK_CORS_ORIGINS` must be a JSON list, and the addresses must not end with a slash. Use your
own site's address if you deploy a copy. Render sets `PORT` itself.

When the service is live, `https://YOUR-RENDER-SERVICE.onrender.com/api/v1/health` returns
`{"status":"ok","version":"0.1.0"}`. The bare address returns a 404 error, which is expected.

### 2. Interface on Netlify

| Setting | Value |
| --- | --- |
| Base directory | `frontend` |
| Build command | `npm run build` |
| Publish directory | `frontend/dist` |

| Environment variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | `https://YOUR-RENDER-SERVICE.onrender.com` |
| `VITE_GITHUB_URL` | `https://github.com/AbhinavSinha-31/Bayescheck` |

Vite reads these values during the build, so **deploy again after changing them**.
`frontend/public/_redirects` lets pages such as `/settings` be opened directly.

## Known limitations

- No dataset upload and no statistical analysis yet.
- No accounts: everyone who uses the same API shares one workspace.
- A free Render service sleeps after 15 minutes without traffic and takes about a minute to wake.
  The interface reports the API as not reachable during that time, then reconnects by itself.
- Files on a free Render service, including the SQLite database, are erased whenever it sleeps,
  restarts or is deployed again. Nothing is lost in Phase 1, because no user data is stored.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [architecture](docs/architecture.md).
Licensed under the [MIT License](LICENSE).
