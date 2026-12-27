# Architecture

BayesCheck has a FastAPI backend and a React interface. The backend performs every calculation.

## Backend

| Package | Responsibility |
| --- | --- |
| `api/routes` | HTTP input and output only |
| `core` | Configuration, errors, logging, module registry |
| `schemas` | Request and response models |
| `services` | Combine storage and statistics |
| `datasets` | Pure functions that read, classify and profile files |
| `storage` | SQLite metadata, never data values, and the files of each dataset |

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

### Endpoints

| Endpoint | Returns |
| --- | --- |
| `GET /api/v1/health` | 200 if the metadata store can be read, otherwise 503 |
| `GET /api/v1/system/info` | Software versions and module availability |
| `GET /api/v1/workspace/summary` | Datasets, analysis counts and recent items |
| `POST /api/v1/datasets/upload` | Stores, checks and profiles the file in the request body |
| `GET /api/v1/datasets` | Datasets, newest first, and the limits for uploads |
| `GET /api/v1/datasets/{id}` | One dataset and its warnings |
| `GET /api/v1/datasets/{id}/preview` | Rows as they are in the file |
| `GET /api/v1/datasets/{id}/profile` | Statistics of each column |
| `DELETE /api/v1/datasets/{id}` | Nothing; removes the dataset and its files |

The dataset endpoints do not exist when `BAYESCHECK_ENVIRONMENT=production`, unless
`BAYESCHECK_ENABLE_DATASETS=true`.

## Interface

- TanStack Query holds server state. Responses are checked with Zod before they are displayed.
- `utils/navigation.ts` is the single definition of pages, labels and help text.
- When the API cannot be reached, the interface shows an error instead of zeros, and reloads when
  the connection returns.
- The dataset pages ask for datasets only if `system/info` says that the module is available.
  Otherwise they explain that datasets are turned off on this server.
- Uploads use `XMLHttpRequest`, because `fetch` cannot report how much has been sent.
- Components in `components/ui` follow shadcn/ui conventions, and `components.json` is configured so
  that its command-line tool can add more.

## Dataset processing (Phase 2, in development)

`backend/app/datasets` contains pure functions:

| Module | Responsibility |
| --- | --- |
| `parsing` | Read a delimited file into unmodified text cells, or explain why it is rejected |
| `excel` | Read one worksheet of an XLSX workbook into text cells, or explain why it is rejected |
| `inference` | Decide what each column contains, without changing a cell |
| `profiling` | Calculate column statistics with pandas; undefined results carry a reason |

### Workbooks

- openpyxl reads the structure and number formats. Cells are read as a stream through defusedxml,
  because openpyxl does not tell an empty cell from a formula without a saved result. A workbook with
  5 million cells needs about 230 MB of memory.
- `sheet` is the number of the worksheet, where 1 is the first; chart sheets do not count. If several
  worksheets are visible and none is chosen, the error `sheet_required` lists them.
- The first row with content holds the column names. Values beside the named columns are refused.
- Numbers are written in the shortest form of the stored 64-bit value, so `0.28999999999999998`
  becomes `0.29`. Number formats are not applied; a warning says when they show percentages or
  leading zeros.
- Numbers with a date format become ISO 8601 text. Durations and times of day stay text.
- Formulas give their saved result, with a warning. A formula without one is refused.
- Merged cells are not filled in. Merged cells, hidden rows, hidden worksheets, blank rows and error
  values are reported.

### Storage

```text
<data directory>/
  bayescheck.db
  staging/<random id>/     unfinished uploads; emptied at every start
  datasets/<dataset id>/
    original               the uploaded bytes, unchanged
    profile.json           column statistics
```

An upload is received, checked and profiled in `staging`, then moved into `datasets` as a whole and
recorded in the database. If any step fails, its files are removed. Deleting moves the folder back to
`staging` first, so a crash cannot leave files of a dataset that seems to be deleted.

The preview reads the original file again and compares its checksum. The table used last stays in
memory. Run only one API process for each data directory.

`storage/database.py` upgrades an older database at startup, in one transaction. Earlier releases
refuse to open an upgraded database.

### Memory use

Reading a file still needs several times its size, mainly because every distinct cell is a Python
string. Measured with Python 3.13 on Windows for reading, type detection and profiling, as the peak
of the whole process:

| File | Before | Now | Time now |
| --- | --- | --- | --- |
| 48.6 MB, 2.4 million different decimal numbers | 495 MB | 310 MB | 7.4 s |
| 40.5 MB, 5 million cells with 4 different words | 555 MB | 165 MB | 1.7 s |

Two choices in `parsing` keep it down, and tests protect both. Lines are decoded one at a time,
because `io.StringIO` holds four bytes per character. Equal cells share one string. Neither affects
validation or the text of any cell.
