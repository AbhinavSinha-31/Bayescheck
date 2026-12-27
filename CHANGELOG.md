# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- API foundation: configuration, request logging, one error format, health and system information.
- Workspace summary backed by a SQLite metadata store.
- Responsive interface with navigation, breadcrumbs, contextual help and connection status.
- Overview, Documentation and Settings pages, and descriptions of the planned modules.
- Unit, API, interface and end-to-end tests, including automated accessibility checks.
- Continuous integration and contributor documentation.
- Deployment instructions for Netlify and Render.
- Dataset API for local use: upload, list, preview, profile and delete CSV, TSV and TXT files. It is
  off in production by default. The database is upgraded to schema version 2.
- Dataset Explorer: upload with progress and explained errors, a preview that shows cells as they are
  in the file, column profiles, missing values, and deletion with confirmation.
- XLSX workbooks: one worksheet for each dataset, chosen by number. Formulas and macros are never
  run, and formulas without a saved result are refused. The database is upgraded to schema version 3.

### Fixed

- Buttons keep enough contrast while the pointer is over them.
- Pages other than the overview no longer return 404 on Netlify when opened directly or refreshed.
- The message for an unreachable API explains that an idle server may still be starting.
