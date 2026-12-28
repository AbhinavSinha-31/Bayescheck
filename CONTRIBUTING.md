# Contributing

Set up the project as described in [README.md](README.md). Then, from the repository root with the
Python environment active, run `pre-commit install`.

## Checks

CI runs all of these. From the repository root:

```bash
ruff format backend
ruff check backend
mypy backend/app
pytest --cov
mkdocs build --strict
```

From `frontend/`:

```bash
npm run lint
npm test
npm run build
```

From `tests/e2e/`, with the Python environment active and frontend packages installed:

```bash
npm ci
npx playwright install chromium
npm test
```

The workbooks in `backend/app/tests/excel_files` were saved by Microsoft Excel. Do not recreate them
with another program, and remove personal details from the file properties of any you add.

## Statistical code

- Compute in the backend only.
- Write pure functions that take arrays and return typed results.
- Test against SciPy, Statsmodels or a published worked example, and name the source in the test.
- Test empty, constant, very small, missing and extreme input.
- Report excluded rows and transformations. Never fill in missing values silently.
- Describe evidence. Do not write that a test proves an assumption or shows causation.

## Adding a module

Serving the module's route (see `backend/app/core/modules.py`) marks it as available. Replace its
placeholder route in `frontend/src/App.tsx` in the same pull request.

## Dependencies

Edit `backend/requirements*.in`, then run the command at the top of that file. Resolve for Python
3.11 so that every supported version uses the same numerical packages.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/), for example
`feat(datasets): validate duplicate column names`.
