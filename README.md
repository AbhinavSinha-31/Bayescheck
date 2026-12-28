# BayesCheck

**Understand Your Data. Validate Your Statistics. Trust Your Results.**

BayesCheck is an open-source web application that is being built to help people check statistical
assumptions, choose suitable tests, run them and interpret the results responsibly.

> **Status: Phases 1 and 2 of 10 are complete.** You can upload, preview and profile datasets when
> you run BayesCheck on your own computer. The demo does not accept datasets, and **no statistical
> test can be run yet.**

Demo: <https://bayescheck.netlify.app>. It shows the interface only: **no backend is connected at
present**, so datasets and live information are not available there. To use them,
[run BayesCheck locally](#run-it-locally).

Despite the name, all currently planned methods are frequentist.

## What works today

| Available now | Planned, not available yet |
| --- | --- |
| Upload, validation, preview and column profiles of CSV, TSV, TXT and XLSX files, on your own computer | Descriptive statistics and hypothesis tests (Phases 3 and 4) |
| Overview, Documentation and Settings pages | Assumption checks and test recommendations (Phases 5 and 6) |
| Live connection status and module availability | Diagnostics and reports (Phases 7 and 8) |

Column profiles contain counts, missing and distinct values, and for numbers the mean, standard
deviation, quartiles, skewness and kurtosis. [File formats](docs/file-formats.md) explains what is
read, what is refused and which version of Excel was tested. The
[implementation plan](docs/implementation-plan.md) describes every phase.

## Technology

| Part | Built with |
| --- | --- |
| Interface | TypeScript, React, Vite, Tailwind CSS, TanStack Query, Zod |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Files and profiles | pandas, openpyxl, defusedxml |
| Storage | SQLite for metadata, and a local folder for uploaded files |
| Tests | pytest, Vitest, Playwright |

SciPy, Statsmodels and scikit-learn are installed for later phases. So far, BayesCheck only reports
their versions.

## Architecture

```text
Browser ── interface (static files) ── /api/v1 requests ──> FastAPI ──> SQLite and local files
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

Open https://bayescheck.netlify.app/ . The API reference is athttps://bayescheck.netlify.app/ ; that page
loads its viewer from a public CDN, so it needs an internet connection.

To try it, open **Dataset Explorer** and drop in a CSV, TSV, TXT or XLSX file. The file is stored
unchanged in `backend/.bayescheck` until you delete the dataset.

An update may upgrade the database in that folder when the API starts. An older version of
BayesCheck cannot open it afterwards, so copy the folder first if you may want to go back.

### Run the tests

```bash
pytest                           # in the main folder, with the Python environment active
npm test --prefix frontend
```

The end-to-end tests start their own servers and use temporary folders. With the Python environment
active and the frontend packages installed:

```bash
cd tests/e2e
npm ci
npx playwright install chromium
npm test
```

[CONTRIBUTING.md](CONTRIBUTING.md) lists every check that CI runs.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `BAYESCHECK_DATA_DIR` | `.bayescheck` | Folder for the database and uploaded files |
| `BAYESCHECK_ENVIRONMENT` | `development` | `development`, `test` or `production`; shown in Settings |
| `BAYESCHECK_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `BAYESCHECK_CORS_ORIGINS` | local port 5173 | JSON list of allowed browser origins |
| `BAYESCHECK_ENABLE_DATASETS` | on, but off in production | Whether the dataset API exists. Read [SECURITY.md](SECURITY.md) before turning it on in production |
| `BAYESCHECK_ALLOWED_HOSTS` | this computer | JSON list of host names the dataset API answers to |
| `BAYESCHECK_MAX_UPLOAD_BYTES` | `50000000` | Largest file |
| `BAYESCHECK_MAX_CELLS` | `5000000` | Most cells in a file |
| `BAYESCHECK_MAX_COLUMNS` | `500` | Most columns in a file |
| `BAYESCHECK_MAX_EXPANDED_BYTES` | `200000000` | Largest size of an XLSX workbook once it is decompressed |
| `BAYESCHECK_MAX_STORAGE_BYTES` | `1000000000` | Most space for all datasets |
| `VITE_API_BASE_URL` | empty | Address of the API if it has a different origin, without `/api/v1` |
| `VITE_GITHUB_URL` | empty | Repository address for the source and installation links; must start with `https://` |

Backend values can go in `backend/.env`, frontend values in `frontend/.env`. See the
`.env.example` files. `VITE_` values are built into the public JavaScript, so never put a secret in
them.

## Deploy it

**Current state:** only the interface is deployed, on Netlify, which publishes `main`
automatically. `VITE_API_BASE_URL` is not set, so the site describes itself as a demo without a
backend. No public API is running.

The steps below also connect an API. Both services have free tiers. Read [SECURITY.md](SECURITY.md)
first. Deploy the API first, because the interface needs its address. **Datasets stay off in
production even with an API**; it adds only live status and module information.

To deploy the interface alone, follow step 2 without `VITE_API_BASE_URL`.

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

Vite reads these values during the build, so **deploy again after changing them**. Without
`VITE_GITHUB_URL`, the sidebar says "Link not configured" and the demo notice has no link.
`frontend/public/_redirects` lets pages such as `/settings` be opened directly.

## Known limitations

- No statistical analysis yet: no tests, charts or reports.
- The preview cannot be sorted or searched, cells cannot be edited, and Parquet, `.xls`, `.xlsb` and
  `.ods` files are not supported.
- Datasets work only on your own computer. They are off in production, and the demo has no backend.
- No accounts: everyone who uses the same API shares one workspace.
- If you connect an API on a free Render service, it sleeps after 15 minutes without traffic and
  takes about a minute to wake. The interface reports the API as not reachable during that time,
  then reconnects by itself.
- Files on a free Render service, including the SQLite database, are erased whenever it sleeps,
  restarts or is deployed again. Nothing is lost while datasets are off, because no user data is
  stored.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [architecture](docs/architecture.md).
Licensed under the [MIT License](LICENSE).
