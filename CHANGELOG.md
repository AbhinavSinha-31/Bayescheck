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

### Fixed

- Pages other than the overview no longer return 404 on Netlify when opened directly or refreshed.
- The message for an unreachable API explains that an idle server may still be starting.
