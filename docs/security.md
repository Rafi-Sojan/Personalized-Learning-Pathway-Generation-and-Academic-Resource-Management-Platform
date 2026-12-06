# Security Baseline

**Document ID:** ILR-SEC-001
**Version:** 2.8
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-11-25

The development API uses short-lived signed JWTs, Argon2 password hashing, ownership checks, upload limits, request throttling, and baseline security headers. The production frontend Nginx configuration adds a restrictive content security policy, frame denial, MIME sniffing protection, referrer policy, permissions policy, and cross-origin opener isolation. Fresh local startup creates no sample account or course; learners register through the login screen, and an initial administrator is created only when explicit credentials are configured.

## Mandatory production controls

- Provide distinct high-entropy `SECRET_KEY` and `METRICS_AUTH_TOKEN` values through a secret manager or protected environment configuration. Production startup rejects placeholders, reused values, whitespace-padded values, or values shorter than 32 characters.
- Use an installed PostgreSQL driver URL for a named database and exact HTTPS `FRONTEND_ORIGIN` values in production. Wildcard/local HTTP origins, origin paths, credentials, queries, fragments, malformed ports, SQLite, and development initial-admin variables are rejected before the API or worker can accept work.
- Use PostgreSQL with restricted network access and TLS where supported.
- Keep uploads outside public executable paths and process them in an isolated, resource-limited worker.
- Retain upload-size, extracted-text, attempt, lease, and PDF-page ceilings. The 200-page development default covers the inventoried first-year syllabus books and remains an upper bound, not a trust exemption.
- Place Redis behind a private network and treat it as non-authoritative. While it is healthy, login and expensive-operation quotas use stable shared key namespaces across API processes; `ready-with-redis-fallback` is degraded because its local quota cannot protect a multi-instance deployment.
- Terminate TLS at the edge and configure a strict frontend origin.
- Configure `VITE_API_URL` and the origin-only `API_CONNECT_SRC` CSP value together from trusted deployment configuration. Do not allow an API path, user-controlled input, or an unreviewed host to widen the frontend `connect-src`. The API response CSP is deliberately self-only and does not carry localhost development origins; it is a separate policy from the frontend document policy.
- Use versioned digest pins for container base images, Compose service images, CI service images, and the DAST scanner; `scripts/verify_release.py` rejects a missing controlled reference. Treat every pin refresh as a scan/SBOM/runtime-review change, not an automatic upgrade.
- Retain centralized request/audit logging, monitoring, alerting, backup, and restore verification.
- Define privacy retention, deletion, and export procedures for learner records.
- Run the production process only after migrations have been applied; production startup does not create schema or seed demo data.
- Enforce student, instructor, and administrator roles server-side; never trust a browser-supplied role.
- Use the S3-compatible storage backend for durable private document storage when local volumes are not acceptable.
- Protect `/metrics` behind the internal network or authenticated monitoring gateway; `METRICS_AUTH_TOKEN` is mandatory in production and the endpoint is intentionally excluded from the public OpenAPI contract.
