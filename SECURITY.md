# Security

## Reporting a vulnerability

Do not open a public issue. Use **Report a vulnerability** on the repository's
[Security tab](https://github.com/AbhinavSinha-31/Bayescheck/security). Include the steps to
reproduce the problem and its possible effect. Do not include private data.
(Maintainers: enable private vulnerability reporting in the repository settings.)

Only the latest version on `main` is supported.

## Current limits

- **No accounts or access control.** Anyone who can reach the API can use every endpoint.
- **No separation between users.** Everyone who uses the same API shares one workspace.
- **Datasets are for local use.** The dataset API stores uploaded files on the computer that
  runs it. It is off when `BAYESCHECK_ENVIRONMENT=production`, and in that case no
  endpoint accepts or stores user data.
- **No rate limiting.** A public deployment relies on its hosting provider for protection against
  excessive traffic.
- **Data is stored unencrypted** in `BAYESCHECK_DATA_DIR`: uploaded files and their statistics in
  `datasets`, and names, sizes and warnings in a SQLite file. Anyone with access to your account on
  the computer can read them. Datasets stay until you delete them. Delete the folder to remove
  everything.

## Running it locally

The development server listens on `127.0.0.1` by default, so other computers cannot reach it. Keep
it that way unless you mean to share it.

The dataset API has these safeguards:

- It answers only to the host names in `BAYESCHECK_ALLOWED_HOSTS`, so a website cannot reach it by
  pointing its own domain name at your computer.
- Uploads need a content type and header that a browser sends to another site only with permission.
- Files are stored under generated identifiers. The name of an uploaded file is only a label.
- File size, cells, columns and total storage are limited. Files are read as text and never run.
- A failed or cancelled upload leaves no files. What a crash leaves behind is removed at the next
  start.
- Every stored file has a checksum. If the file was changed, the preview refuses to show it.
- XLSX workbooks are limited to 200 MB once decompressed, and this is checked before anything is
  decompressed. Their XML is read with defusedxml, which refuses entities and external references.
  Formulas are never calculated, links are never followed, and workbooks with macros are refused.

## Public deployment

The application can be deployed publicly while the dataset API is off, because it then holds no
user data. In a public deployment:

- These are visible to everyone: health, workspace summary, the API reference at `/api/docs`, and
  the Python and package versions at `/api/v1/system/info`.
- Allow only your interface's address in `BAYESCHECK_CORS_ORIGINS`. This limits which websites can
  read responses in a browser. It is not access control, and other programs can still call the API.
- Do not put secrets in `VITE_` variables. They are part of the public JavaScript.

**Do not set `BAYESCHECK_ENABLE_DATASETS=true` on a public server.** Before uploads are offered there,
the project needs accounts, separation between users, a limit on the request rate and lasting storage.

## Logs and errors

- The application logs the method, path, status and duration of requests, but not query strings or
  bodies. Uvicorn's own access log does include query strings and client addresses; add
  `--no-access-log` to turn it off. Hosting providers may keep their own logs.
- Error responses do not repeat submitted values or reveal internal details. They include a request
  ID that matches the server log.
