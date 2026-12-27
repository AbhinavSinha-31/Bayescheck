# Security

## Reporting a vulnerability

Do not open a public issue. Use **Report a vulnerability** on the repository's Security tab.
(Maintainers: enable private vulnerability reporting in the repository settings.)

Only the latest release is supported.

## Current limits

- **Local use only.** There are no accounts or access control. Anyone who can reach the port can use
  the API. Keep it bound to `127.0.0.1`, which is the default.
- **Metadata is stored unencrypted** in `BAYESCHECK_DATA_DIR`. Delete that folder to remove it.
- **Logs** contain the method, path, status and duration of requests, but not query strings or
  bodies. The development server's own access log does include query strings; add `--no-access-log`
  to turn it off.
- **File upload does not exist yet.** Its safeguards are listed in the implementation plan and must
  be in place before it ships.
