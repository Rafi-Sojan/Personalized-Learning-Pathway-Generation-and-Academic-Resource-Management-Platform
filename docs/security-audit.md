# Security Audit and Operating Posture

**Document ID:** ILR-AUD-001
**Version:** 3.4
**Status:** Development audit with dependency remediation verified; external acceptance pending
**Last reviewed:** 2026-12-16

## Scope

The audit covers the FastAPI API, frontend toolchain, upload path, database boundaries, Redis integration, containers, and GitHub Actions. It is a source review plus local tests; it is not a penetration test or a production certification.

## Assessment conclusion

The implementation closes the repository-owned hardening targets. It remains a development baseline rather than a production certification because external penetration testing, operator-controlled infrastructure, and release approval are outside source changes.

## Controls currently implemented

### Identity and access

- Registration validates email format and password length.
- Passwords are stored as Argon2 hashes, never plaintext.
- Login returns signed JWT access tokens with configurable expiry.
- Private routes reject missing, invalid, or expired tokens.
- User-owned objects are filtered by authenticated user ID.
- Progress and quiz attempts are scoped to the authenticated user.

### Input and file handling

- Syllabus text is bounded to 200,000 characters.
- PDF uploads require a `.pdf` extension and `application/pdf` content type.
- Upload size is bounded by `MAX_UPLOAD_SIZE_MB`.
- Storage filenames are generated UUIDs rather than client filenames.
- SHA-256 checksums are recorded.
- Queued processing verifies the stored file checksum before extraction.
- PDF extraction writes derived text to a private processed directory.
- Uploads are not exposed as public static files.

### Infrastructure

- CORS origins are configuration-driven rather than wildcarded.
- Production startup fails closed unless it receives distinct high-entropy signing and metrics secrets without surrounding whitespace, a named database using the installed PostgreSQL driver, explicit HTTPS browser origins without URL components or credentials, and no development bootstrap-admin variables. Compose propagates the critical browser-origin and metrics-token settings to the worker as well as the API.
- API responses include baseline security headers. Their CSP permits `connect-src 'self'` only; deployment-specific API origins are confined to the separately rendered frontend CSP rather than whitelisted in API responses.
- The production frontend adds CSP, frame denial, MIME-sniffing protection, referrer and permissions policies, and opener isolation; deployments must approve any additional API origin added to CSP.
- SQLite enables foreign-key enforcement in development and tests, and account lifecycle regression coverage exercises deletion with those constraints active.
- Failed or all-duplicate historical-paper imports roll back metadata and remove the uncommitted private object.
- Rate limiting uses stable login/expensive Redis namespaces when available, so API processes share one quota per client and limiter category; Redis loss falls back to process-local enforcement and is a monitored degraded state.
- PostgreSQL and Redis Compose ports bind to localhost for local development.
- The backend container runs as a non-root user.
- Backend/OCR Python, frontend-build Node, frontend-runtime Nginx, Compose PostgreSQL/Redis, CI PostgreSQL/Redis, and the DAST ZAP image use versioned digest references. The controlled release verifier rejects removal of those references; image refreshes still require candidate-specific scan and runtime evidence.

## Toolchain advisory boundary

`npm audit` reports vulnerabilities in the application dependency graph described by `frontend/package-lock.json`. It does not prove that the installed npm CLI or Node.js runtime is secure.

The development machine was observed using Node `v24.11.1` and npm `11.6.2`. Node.js published a security release for the 22.x, 24.x, and 26.x lines on 21 October 2026. Node 24.22.1 contains fixes for the listed high-severity DNS, TLS, and Brotli issues. Upgrade local Node before deployment and keep CI/container versions on a patched supported release line.

- [Node.js October 2026 security release](https://nodejs.org/en/blog/vulnerability/october-2026-security-releases)
- [Node.js 24.22.1 security fixes](https://nodejs.org/en/blog/release/v24.22.1)
- [npm CLI 11.21.1 release](https://github.com/npm/cli/releases/tag/v11.21.1)

The frontend Dockerfile and CI workflow use Node `24.22.1` with npm `11.21.1`; the container builder is additionally fixed to its Alpine 3.24 digest. Keep npm explicitly upgraded in CI and container builds rather than relying on the runner image default.

## Dependency scan and remediation record

On 2026-11-01, the first Python advisory scan found vulnerable pinned versions of `python-multipart`, `pytest`, `PyJWT`, `pypdf`, `Pillow`, and Starlette. The frontend audit found a high-severity Playwright browser-download certificate advisory. The direct pins were updated to `python-multipart 0.0.33`, `pytest 9.0.3`, `PyJWT 2.15.0`, `pypdf 6.21.4`, `Pillow 13.0.0`, `FastAPI 0.162.0`, `Starlette 1.10.0`, and `@playwright/test 1.64.1`. `httpx2 2.16.2` replaces the deprecated Starlette test-client transport, carries PyPI publish provenance, and restores public type aliases broken in 2.16.1; it remains an exact pin until the supported CI dependency audit and test suite record the update.

The follow-up `pip-audit` scan across backend, OCR, storage, and ML requirement files reported no known vulnerabilities. The follow-up `npm audit --audit-level=high` reported zero vulnerabilities. These are point-in-time dependency-graph results, not a guarantee that later advisories will not be published. The release workflow repeats both checks for each release candidate.

The 2026-11-07 security workflow run `42335747431` passed the Python audit, npm audit, both image builds, and the backend image scan. Its frontend image scan failed. A local Trivy `0.76.2` reproduction against `nginx:1.29.2-alpine` found 64 HIGH and three CRITICAL findings with available fixes. The replacement digest for `nginx:1.30.6-alpine` cleared that scan at the time. The 2026-11-25 hardening pass pinned versioned digests for backend and OCR Python, frontend-build Node, PostgreSQL, Redis, and ZAP.

### 2026-12-06 local verification

The isolated verification environment used Node `24.22.1` and npm `11.21.1`. The initial npm audit reported two high-severity React Router advisories. Pinning `react-router-dom` and its resolved `react-router` to `7.18.7` cleared the lockfile audit. The locked install, production build, and all 17 Chromium scenarios passed. `pip-audit 2.10.1` reported zero advisories across 59 resolved packages from the backend, OCR, storage, and ML requirements. [React Router advisory GHSA-2rq8-3rm6-2w8f](https://github.com/advisories/GHSA-2rq8-3rm6-2w8f) [React Router advisory GHSA-qhgm-jj2j-75wj](https://github.com/advisories/GHSA-qhgm-jj2j-75wj)

The backend and OCR images apply targeted Debian TLS and compression package updates. The frontend uses `nginx:1.30.8-alpine` at manifest digest `sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3` and applies targeted Alpine updates. Local WSL Podman rebuilt all three release images. Trivy `0.77.0` used its 2026-12-06 13:05 UTC vulnerability database. Counts are HIGH or CRITICAL package findings, so one advisory can appear in multiple packages or images. [NGINX security advisories](https://nginx.org/en/security_advisories.html)

| Image | Initial findings | Initial findings with fixes | Rebuilt findings | Rebuilt findings with fixes |
|---|---:|---:|---:|---:|
| Backend | 54 | 7 | 47 | 0 |
| OCR backend | 84 | 7 | 77 | 0 |
| Frontend | 20 | 20 | 0 | 0 |

All three rebuilt images passed the gate for HIGH and CRITICAL findings with available fixes. The full OCR report includes one CRITICAL `libxml2` finding, `CVE-2026-6653`. Debian lists the package as vulnerable in Trixie with no stable fix recorded at review time. Release owners must review the remaining findings and record their disposition. [Debian security tracker](https://security-tracker.debian.org/tracker/CVE-2026-6653)

Local JSON reports, image IDs, and SPDX 2.3 inventories were saved under `.venv-verification/advisories-20261206/`. Rebuilt image evidence is in `after/`. The GitHub security workflow runs the dependency audits and three image targets independently, retains the full HIGH/CRITICAL reports and SBOMs, and preserves `dependency-and-container-scan` as the aggregate check. A hosted candidate run and runtime smoke tests for the rebuilt images remain open.

### Backend image remediation on 2026-12-15

The [image scans for a39e6bf](https://github.com/Rafi-Sojan/Personalized-Learning-Pathway-Generation-and-Academic-Resource-Management-Platform/actions/runs/48645221995) reported [CVE-2026-136270](https://security-tracker.debian.org/tracker/CVE-2026-136270) in Debian's `libc6` and `libc-bin` packages at `2.41-12+deb13u5`. Both backend builds now request security upgrades for these packages. The release verifier checks both Dockerfiles for the required upgrade list. The aggregate scan depends on the individual image results and retains the existing severity threshold.

Both local rebuilds installed `2.41-12+deb13u6` for both packages. Trivy 0.77.0 reported zero fixable HIGH or CRITICAL findings in each rebuilt image. This check excludes findings without an available fix. The GitHub Actions rerun remains pending.

### Local recheck on 2026-12-16

A fresh Trivy database identified [CVE-2026-150246](https://security-tracker.debian.org/tracker/CVE-2026-150246) in `login.defs` and `passwd`. Both backend builds now upgrade these packages alongside the existing library updates. The Debian security repository supplied `1:4.17.5-0+deb13u1`. Release verification checks the package lists in both build files.

| Image | Fixable HIGH or CRITICAL | All HIGH or CRITICAL |
|---|---:|---:|
| API | 0 | 49 |
| OCR API and worker | 0 | 79 |
| Frontend | 0 | 0 |

The full OCR scan still includes a CRITICAL `libxml2` finding, `CVE-2026-6653`. Trivy reported no available fix for this installation. Retain the full reports and SPDX files, review applicability and rescan before any public deployment. The local pass did not modify the scan threshold, issue exceptions, or approve residual risks. See [image identities](staging-release-evidence.md#6-local-rehearsal-on-2026-12-16).

## Residual risks

- The Compose development secret must not be reused outside local development.
- Logout increments a per-user token version, revoking all previously issued tokens for that account; short expiry and secret rotation remain additional controls.
- PDF processing is queued and has a worker path; production deployments still need operator-configured job-level monitoring, retry alerting, and an S3-compatible bucket if local storage is not appropriate.
- OCR is optional and isolated behind bounded page/text limits; the Tesseract binary must be patched and monitored in production.
- GitHub Actions are pinned to immutable commit SHAs with release comments; Dependabot is configured to propose updates.
- Container image scanning and SBOM publication are now part of the security workflow for the standard backend, optional OCR backend, and frontend images; all GitHub Actions references are pinned to immutable commit SHAs.
- Request audit logging with request IDs is emitted without credentials or document contents, and durable audit events have configurable retention and purge support.
- DAST is automated through `.github/workflows/dast.yml` and `scripts/run_dast.ps1`; an external penetration test remains an acceptance activity.
- S3-compatible storage is supported through `STORAGE_BACKEND=s3`; credentials and bucket lifecycle policies remain operator-managed.
- Prometheus scrape and alert baselines are version-controlled under `monitoring/`; notification routing, secret-backed metrics authentication, and on-call ownership remain operator-managed.

## Release checklist

Before deployment:

1. Set production `ENVIRONMENT`, distinct high-entropy `SECRET_KEY` and `METRICS_AUTH_TOKEN` values, PostgreSQL, and explicit HTTPS browser origins; do not set development bootstrap-admin variables.
2. Upgrade Node and npm to patched supported versions.
3. Run Python and npm advisory scans against fresh lockfiles.
4. Run Alembic migrations against PostgreSQL.
5. Confirm that no default account is provisioned and replace all Compose credentials.
6. Restrict CORS to the deployed frontend origin.
7. Keep Redis and PostgreSQL on private networks.
8. Review image scan and DAST results, retain SBOM artifacts, run `scripts/backup_database.py` and a confirmed restore drill, and verify monitoring and alerting.
