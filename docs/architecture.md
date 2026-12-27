# Architecture

BayesCheck has a FastAPI backend and a React interface. The backend performs every calculation.

## Backend

| Package | Responsibility |
| --- | --- |
| `api/routes` | HTTP input and output only |
| `core` | Configuration, errors, logging, module registry |
| `schemas` | Request and response models |
| `services` | Combine storage and statistics |
| `storage` | SQLite metadata, never data values |

`create_app(settings)` builds the application, so each test gets its own instance and folder.

### Module availability

`core/modules.py` lists each product module with the route that powers it. A module is reported as
available only if the API serves that route. The interface reads this from
`GET /api/v1/system/info`.

### Errors

Every error has the same form:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Some values in the request are not valid.",
    "details": [{ "field": "query.count", "message": "Input should be a valid integer" }],
    "request_id": "…"
  }
}
```

The request ID is also in the `X-Request-ID` header and the server log. Submitted values are not
repeated in errors, because they may be private.

### Endpoints in Phase 1

| Endpoint | Returns |
| --- | --- |
| `GET /api/v1/health` | 200 if the metadata store can be read, otherwise 503 |
| `GET /api/v1/system/info` | Software versions and module availability |
| `GET /api/v1/workspace/summary` | Datasets, analysis counts and recent items |

## Interface

- TanStack Query holds server state. Responses are checked with Zod before they are displayed.
- `utils/navigation.ts` is the single definition of pages, labels and help text.
- When the API cannot be reached, the interface shows an error instead of zeros, and reloads when
  the connection returns.
- Components in `components/ui` follow shadcn/ui conventions, and `components.json` is configured so
  that its command-line tool can add more.

## Dataset processing (Phase 2, in development)

No endpoint uses this code yet. `backend/app/datasets` contains pure functions:

| Module | Responsibility |
| --- | --- |
| `parsing` | Read a delimited file into unmodified text cells, or explain why it is rejected |
| `inference` | Decide what each column contains, without changing a cell |
| `profiling` | Calculate column statistics with pandas; undefined results carry a reason |

### Known issue: memory use

A file near the 50 MB limit needs far more memory than its size. Measured with Python 3.13 on
Windows, for the whole process:

| File | Peak now | Peak with the changes below |
| --- | --- | --- |
| 48.6 MB, 2.4 million different decimal numbers | 495 MB | 320 MB |
| 40.5 MB, 5 million cells with 4 different words | 554 MB | 191 MB |

Two causes were found. Both can be fixed without weakening validation, because the same strict
reader would still check every row. Neither change has been made yet.

1. `io.StringIO` stores four bytes per character, about 200 MB for a 50 MB file. Reading lines
   through `io.TextIOWrapper` over the original bytes avoids that copy.
2. Every cell is a separate string, even when a value repeats. Sharing equal strings while reading
   removes most of the cost for columns with few distinct values.

What remains is mainly one Python string per distinct cell. Until this is improved, process one file
at a time.
