# BayesCheck

**Understand Your Data. Validate Your Statistics. Trust Your Results.**

BayesCheck is an open-source application for checking statistical assumptions, choosing suitable
tests, running them and interpreting the results responsibly.

> **Status: Phase 1 of 10.** The foundation works: API, metadata store, navigation, Overview,
> Documentation and Settings. **Datasets cannot be uploaded and no statistical method can be run
> yet.** See the [implementation plan](docs/implementation-plan.md).

Despite the name, all currently planned methods are frequentist.

## Run it

You need Python 3.11 or newer and Node.js 22.22 or newer.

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
| `BAYESCHECK_ENVIRONMENT` | `development` | `development`, `test` or `production` |
| `BAYESCHECK_LOG_LEVEL` | `INFO` | Log detail |
| `BAYESCHECK_CORS_ORIGINS` | local port 5173 | JSON list of allowed browser origins |
| `VITE_GITHUB_URL` | empty | Repository link shown in the sidebar |
| `VITE_API_BASE_URL` | empty | Only needed if the API has a different origin |

Backend values can go in `backend/.env`, frontend values in `frontend/.env`. See the
`.env.example` files.

## Privacy

BayesCheck is for local use. It has no user accounts, so do not expose it to a network. Phase 1
stores no user data. See [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [architecture](docs/architecture.md).
Licensed under the [MIT License](LICENSE).
