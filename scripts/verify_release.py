"""Verify repository-owned release invariants without contacting external services."""

from __future__ import annotations

import ast
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "README.md",
    ".env.example",
    "docker-compose.yaml",
    "docs/document-control.md",
    "docs/requirements-traceability.md",
    "docs/deployment-and-release.md",
    "docs/operational-readiness.md",
    "docs/privacy-impact-assessment.md",
    "docs/service-level-objectives.md",
    "docs/accessibility-and-performance.md",
    "docs/security-acceptance.md",
    "docs/security-audit.md",
    "docs/release-acceptance.md",
    "docs/staging-release-evidence.md",
    "docs/academic-review-protocol.md",
    "docs/rvce-catalog.md",
    "monitoring/prometheus.yml",
    "monitoring/alert-rules.yml",
    "monitoring/alert-rules.test.yml",
    "monitoring/README.md",
    "database/rvce_catalog.json",
    "database/rvce_source_documents.json",
    "database/rvce-course-record.schema.json",
    "database/rvce_courses.json",
    "database/rvce_course_candidates.json",
    "database/rvce_course_conflicts.json",
    "backend/app/api/v1/catalog.py",
    "backend/app/core/config.py",
    "backend/app/infrastructure/rate_limiter.py",
    "backend/app/main.py",
    "backend/app/schemas/rvce.py",
    "backend/app/api/v1/progress.py",
    "backend/app/api/v1/syllabus.py",
    "backend/app/api/v1/exams.py",
    "backend/app/api/v1/roadmap.py",
    "backend/app/schemas/learning.py",
    "ml/scheduling/course_roadmap.py",
    "frontend/src/pages/RvceCatalog.tsx",
    "frontend/src/pages/SyllabusSources.tsx",
    "frontend/src/pages/StudyRoadmap.tsx",
    "frontend/src/pages/Exams.tsx",
    "frontend/src/pages/Dashboard.tsx",
    "frontend/src/App.tsx",
    "frontend/src/pages/Admin.tsx",
    "frontend/src/services/rvce.ts",
    "frontend/src/services/syllabus.ts",
    "frontend/src/services/roadmap.ts",
    "frontend/src/services/exams.ts",
    "docs/frontend-design.md",
    "docs/api-specification.md",
    "scripts/extract_rvce_candidates.py",
    "scripts/import_rvce_candidates.py",
    "scripts/validate_rvce_courses.py",
    "scripts/check_environment.py",
    "scripts/check_release_environment.py",
    "scripts/smoke_stack.py",
    "scripts/load_test.py",
    "scripts/evaluate_exam_layout.py",
    "scripts/database_backup_common.py",
    "scripts/backup_database.py",
    "scripts/restore_database.py",
    "scripts/export_rvce_review_packet.py",
    "scripts/export_academic_review_packet.py",
    "scripts/run_dast.ps1",
    "docs/implementation-record.md",
    "docs/remaining-targets.md",
    "backend/tests/test_rvce_catalog.py",
    "backend/requirements.txt",
    "backend/requirements-ocr.txt",
    "backend/requirements-storage.txt",
    "backend/Dockerfile.ocr",
    "ml/requirements.txt",
    "frontend/package-lock.json",
    "frontend/Dockerfile",
    "frontend/nginx.conf",
    ".github/workflows/backend-tests.yml",
    ".github/workflows/compose-smoke.yml",
    ".github/workflows/security-scan.yml",
    ".github/workflows/backup-restore.yml",
    ".github/workflows/dast.yml",
    ".github/workflows/release-gates.yml",
    "docs/code-commenting-standard.md",
    "database/init.sql",
    "backend/migrations/versions/0006_processing_reliability.py",
    "backend/migrations/versions/0007_rvce_syllabus_courses.py",
    "backend/migrations/versions/0008_rvce_source_page.py",
    "backend/migrations/versions/0009_concept_syllabus_provenance.py",
    "backend/migrations/versions/0010_exam_question_sections.py",
    "backend/migrations/versions/0011_ingestion_provenance_review.py",
    "backend/migrations/versions/0012_course_academic_scope.py",
    "backend/migrations/versions/0013_matcher_evidence.py",
    "backend/migrations/versions/0014_course_aware_roadmaps.py",
    "backend/migrations/versions/0015_exam_source_identity.py",
    "backend/migrations/versions/0016_exam_pdf_page_identity.py",
    "backend/migrations/versions/0017_nullable_exam_year.py",
    "backend/migrations/versions/0018_private_object_cleanup.py",
    "backend/migrations/versions/0019_exam_paper_scopes.py",
    "backend/app/services/syllabus_service.py",
    "backend/tests/test_course_aware_roadmaps.py",
    "backend/tests/test_metrics_protection.py",
    "backend/tests/test_production_configuration.py",
    "backend/tests/test_rate_limiter.py",
    "tests/test_rvce_review_packet.py",
    "tests/test_release_environment.py",
    "tests/test_exam_layout_evaluation.py",
    "tests/test_database_backup_common.py",
    "tests/test_academic_review_packet.py",
    "ml/tests/test_course_roadmap.py",
)
REQUIRED_ENV = (
    "SECRET_KEY=",
    "POSTGRES_PASSWORD=",
    "DOCUMENT_MAX_PROCESSING_ATTEMPTS=",
    "DOCUMENT_RETRY_DELAY_SECONDS=",
    "METRICS_AUTH_TOKEN=",
    "VITE_API_URL=",
    "API_CONNECT_SRC=",
)
DOCUMENTED_PYTHON_ROOTS = ("backend", "ml", "scripts", "tests")
IGNORED_PYTHON_PARTS = {".venv", "venv", "env", "site-packages", "__pycache__"}
TS_FUNCTION_DECLARATION = re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)")
TS_FUNCTION_VARIABLE = re.compile(r"^\s*(?:export\s+)?(?:const|let)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(.*)$")
CPP_METHOD_DECLARATION = re.compile(r"^\s*(?:Score|std::vector<Score>)\s+\w+\s*\([^;]*\)\s*const;\s*$")
DOCUMENT_ID_PATTERN = re.compile(r"^\*\*Document ID:\*\*[ \t]+(?P<identifier>ILR-(?:[A-Z]+-)+\d+)[ \t]*$", re.MULTILINE)


def verify_frontend_function_comments() -> tuple[int, list[str]]:
    """Require leading JSDoc for named frontend functions and callable variables."""
    count = 0
    failures: list[str] = []
    for source_file in (ROOT / "frontend" / "src").rglob("*.ts*"):
        if source_file.suffix not in {".ts", ".tsx"}:
            continue
        lines = source_file.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            declaration = TS_FUNCTION_DECLARATION.match(line)
            if declaration is None:
                declaration = TS_FUNCTION_VARIABLE.match(line)
                if declaration is None:
                    continue
                initializer_lines = [declaration.group(2)]
                for following in lines[index + 1 : index + 6]:
                    if re.match(r"^\s*(?:const|let|return)\b", following):
                        break
                    initializer_lines.append(following)
                    if ";" in following:
                        break
                initializer = "\n".join(initializer_lines)
                initializer_head = initializer.lstrip()
                direct_callable = re.match(r"(?:async\s*)?\([^)]*\)\s*(?::[^=]+)?\s*=>", initializer_head, re.DOTALL)
                callback_factory = re.match(r"useCallback\(\s*(?:async\s*)?\([^)]*\)\s*=>", initializer_head, re.DOTALL)
                if not (direct_callable or callback_factory):
                    continue
            count += 1
            previous = index - 1
            while previous >= 0 and not lines[previous].strip():
                previous -= 1
            comment = lines[previous].strip() if previous >= 0 else ""
            if not (comment.startswith("/**") or comment.startswith("*") or comment.startswith("//")):
                relative = source_file.relative_to(ROOT).as_posix()
                failures.append(f"missing function JSDoc: {relative}:{index + 1}:{declaration.group(1)}")
    return count, failures


def verify_cpp_api_comments() -> tuple[int, list[str]]:
    """Require Doxygen comments on public scorer declarations and comments on entry points."""
    count = 0
    failures: list[str] = []
    header = ROOT / "scoring-engine" / "include" / "scoring" / "scorer.hpp"
    lines = header.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if CPP_METHOD_DECLARATION.match(line):
            count += 1
            previous = lines[index - 1].strip() if index else ""
            if not (previous.startswith("///") or previous.startswith("/**") or previous.endswith("*/")):
                failures.append(f"missing C++ API comment: {header.relative_to(ROOT).as_posix()}:{index + 1}")

    entry_point = re.compile(r"^\s*int\s+main\s*\(")
    for source_file in (ROOT / "scoring-engine").rglob("*.cpp"):
        if "CMakeFiles" in source_file.relative_to(ROOT / "scoring-engine").parts:
            continue
        lines = source_file.read_text(encoding="utf-8").splitlines()
        for index, line in enumerate(lines):
            if entry_point.match(line):
                previous = index - 1
                while previous >= 0 and not lines[previous].strip():
                    previous -= 1
                comment = lines[previous].strip() if previous >= 0 else ""
                if not (comment.startswith("//") or comment.startswith("/*") or comment.endswith("*/")):
                    failures.append(f"missing C++ entry-point comment: {source_file.relative_to(ROOT).as_posix()}:{index + 1}")
    return count, failures


def verify_ci_runtime_invariants() -> list[str]:
    """Guard service-test import paths and immutable frontend runtime images."""
    failures: list[str] = []
    backend_workflow = (ROOT / ".github" / "workflows" / "backend-tests.yml").read_text(encoding="utf-8")
    integration_step = re.search(
        r"- name: Run service integration checks(?P<body>.*?)(?:\n\s*- name:|\Z)",
        backend_workflow,
        flags=re.DOTALL,
    )
    if integration_step is None or not re.search(
        r"^\s+PYTHONPATH:\s*backend\s*$",
        integration_step.group("body"),
        flags=re.MULTILINE,
    ):
        failures.append("service integration workflow does not expose backend on PYTHONPATH")

    dockerfile_lines = (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8").splitlines()
    runtime_images = [line.strip() for line in dockerfile_lines if line.strip().startswith("FROM ")]
    pinned_nginx = re.compile(r"FROM nginx:\d+\.\d+\.\d+-alpine@sha256:[0-9a-f]{64}$")
    if not runtime_images or pinned_nginx.fullmatch(runtime_images[-1]) is None:
        failures.append("frontend runtime image is not an immutable nginx Alpine patch release")
    dockerfile_text = "\n".join(dockerfile_lines)
    nginx_template = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    if "API_CONNECT_SRC" not in dockerfile_text or "/etc/nginx/templates/default.conf.template" not in dockerfile_text:
        failures.append("frontend image does not template its approved API CSP source")
    if "${API_CONNECT_SRC}" not in nginx_template:
        failures.append("frontend nginx CSP does not use the configured API connection source")
    api_main = (ROOT / "backend" / "app" / "main.py").read_text(encoding="utf-8")
    if "connect-src 'self' http://localhost" in api_main:
        failures.append("API CSP still whitelists localhost development origins")
    if "connect-src 'self';" not in api_main:
        failures.append("API CSP does not retain a self-only connection policy")
    rate_limiter = (ROOT / "backend" / "app" / "infrastructure" / "rate_limiter.py").read_text(encoding="utf-8")
    for requirement in (
        'namespace="login"',
        'namespace="expensive"',
        'f"roadmap:rate:{self.namespace}:{key}"',
    ):
        if requirement not in rate_limiter:
            failures.append(f"rate limiter lacks stable shared Redis key control: {requirement}")
    if "id(self)" in rate_limiter:
        failures.append("rate limiter still uses process-local object identity in Redis keys")
    return failures


def verify_backup_restore_invariants() -> list[str]:
    """Require guarded backup and restore evidence in scheduled and release workflows."""
    failures: list[str] = []
    scheduled_drill = (ROOT / ".github" / "workflows" / "backup-restore.yml").read_text(encoding="utf-8")
    scheduled_requirements = (
        "python scripts/backup_database.py",
        "python scripts/restore_database.py",
        "backup-drill@example.invalid",
    )
    for requirement in scheduled_requirements:
        if requirement not in scheduled_drill:
            failures.append(f"scheduled backup drill lacks required guard: {requirement}")

    release_gate = (ROOT / ".github" / "workflows" / "release-gates.yml").read_text(encoding="utf-8")
    release_requirements = (
        "sha256sum --check release-backup.dump.sha256",
        "pg_restore --list",
        "--exit-on-error",
        "--single-transaction",
        "--no-owner",
        "backup-drill@example.invalid",
    )
    for requirement in release_requirements:
        if requirement not in release_gate:
            failures.append(f"release backup gate lacks required guard: {requirement}")
    return failures


def verify_ocr_release_invariants() -> list[str]:
    """Require OCR migration startup, scan coverage, and a real runtime release check."""
    failures: list[str] = []
    for name in ("Dockerfile", "Dockerfile.ocr"):
        dockerfile = (ROOT / "backend" / name).read_text(encoding="utf-8")
        upgrades = re.findall(r"--only-upgrade[ \t]+([^\n&]+)", dockerfile)
        required = {"libc6", "libc-bin", "libssl3t64", "libzstd1", "login.defs", "openssl",
                    "openssl-provider-legacy", "passwd", "zlib1g"}
        missing = required.difference(" ".join(upgrades).split())
        if missing:
            failures.append(f"backend/{name} lacks security upgrades for {', '.join(sorted(missing))}")
    ocr_dockerfile = (ROOT / "backend" / "Dockerfile.ocr").read_text(encoding="utf-8")
    for requirement in (
        "COPY backend/entrypoint.sh /app/entrypoint.sh",
        'CMD ["/bin/sh", "/app/entrypoint.sh"]',
    ):
        if requirement not in ocr_dockerfile:
            failures.append(f"OCR image lacks required release control: {requirement}")

    security_workflow = (ROOT / ".github" / "workflows" / "security-scan.yml").read_text(encoding="utf-8")
    for requirement in (
        "backend/Dockerfile.ocr",
        "target: backend-ocr",
        "SBOM_PATH: ${{ matrix.target }}-sbom.spdx.json",
        "needs: [python-audit, npm-audit, image-scan]",
        "fail-fast: false",
        "trivy-all-high-critical.json",
    ):
        if requirement not in security_workflow:
            failures.append(f"security workflow lacks OCR image control: {requirement}")
    release_workflow = (ROOT / ".github" / "workflows" / "release-gates.yml").read_text(encoding="utf-8")
    for requirement in ("OCR_RUNTIME_TESTS=1", "--network none", "test_real_ocr_mixed_exam_and_syllabus_worker"):
        if requirement not in release_workflow:
            failures.append(f"release workflow lacks OCR runtime control: {requirement}")
    return failures


def verify_compose_production_invariants() -> list[str]:
    """Require worker configuration, browser origin alignment, and the live smoke gate."""
    failures: list[str] = []
    compose_text = (ROOT / "docker-compose.yaml").read_text(encoding="utf-8")
    if "${DOCUMENT_PROCESSING_MODE:-worker}" not in compose_text:
        failures.append("Compose API does not default to standalone worker processing")
    for workflow in ("compose-smoke.yml", "release-gates.yml"):
        workflow_text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
        if "python scripts/smoke_stack.py" not in workflow_text or "METRICS_AUTH_TOKEN:" not in workflow_text:
            failures.append(f"{workflow} lacks the live stack and protected metrics check")
        if workflow == "release-gates.yml" and "--expect-status ready" not in workflow_text:
            failures.append("release load baseline does not require full readiness")
    worker_match = re.search(r"^  worker:\n(?P<body>.*?)(?=^  [A-Za-z][\w-]*:|\Z)", compose_text, re.MULTILINE | re.DOTALL)
    if worker_match is None:
        return ["Compose configuration does not define a document worker service"]

    worker_environment = worker_match.group("body")
    for setting in ("FRONTEND_ORIGIN", "METRICS_AUTH_TOKEN"):
        if re.search(rf"^\s+{setting}:\s*\$\{{{setting}:", worker_environment, re.MULTILINE) is None:
            failures.append(f"Compose worker does not receive {setting} for production configuration validation")

    frontend_match = re.search(r"^  frontend:\n(?P<body>.*?)(?=^  [A-Za-z][\w-]*:|\Z)", compose_text, re.MULTILINE | re.DOTALL)
    if frontend_match is None:
        failures.append("Compose configuration does not define a frontend service")
        return failures
    frontend_configuration = frontend_match.group("body")
    for setting in ("VITE_API_URL", "API_CONNECT_SRC"):
        if re.search(rf"^\s+{setting}:\s*\$\{{{setting}:", frontend_configuration, re.MULTILINE) is None:
            failures.append(f"Compose frontend does not declare {setting} for API/CSP alignment")
    return failures


def verify_review_packet_invariants() -> list[str]:
    """Require reviewer-packet exporters to refuse replacement of existing evidence artifacts."""
    failures: list[str] = []
    for relative in ("scripts/export_rvce_review_packet.py", "scripts/export_academic_review_packet.py"):
        exporter = (ROOT / relative).read_text(encoding="utf-8")
        for requirement in ('open("x"', "FileExistsError", "Refusing to overwrite", "directory that is not empty"):
            if requirement not in exporter:
                failures.append(f"review-packet exporter lacks no-overwrite control: {relative}:{requirement}")
    return failures


def verify_container_image_invariants() -> list[str]:
    """Require versioned, digest-pinned base, service, and DAST images in every controlled execution path."""
    failures: list[str] = []
    required_images = {
        "backend/Dockerfile": (
            "FROM python:3.12.16-slim-trixie@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5",
        ),
        "backend/Dockerfile.ocr": (
            "FROM python:3.12.16-slim-trixie@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5",
        ),
        "frontend/Dockerfile": (
            "FROM node:24.22.1-alpine3.24@sha256:06d7adf3e0ef61a13f1d28682726366f97a15aa1888c934d3ecec86c33918b53 AS build",
            "FROM nginx:1.30.8-alpine@sha256:8eb04fe3b385090e9aa02961f77398ad09b6bf33ab07f6669a5bb7acce22c0d3",
        ),
        "docker-compose.yaml": (
            "image: postgres:16.16-alpine3.24@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d",
            "image: redis:7.4.12-alpine3.22@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe",
        ),
        ".github/workflows/backend-tests.yml": (
            "image: postgres:16.16-alpine3.24@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d",
            "image: redis:7.4.12-alpine3.22@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe",
        ),
        ".github/workflows/backup-restore.yml": (
            "image: postgres:16.16-alpine3.24@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d",
        ),
        ".github/workflows/dast.yml": (
            "ghcr.io/zaproxy/zaproxy:2.17.0@sha256:781a2bdaea47324e7bab583e2263f21d257b0aee61ed51521a5be45f5f5081ef",
        ),
        "scripts/run_dast.ps1": (
            "ghcr.io/zaproxy/zaproxy:2.17.0@sha256:781a2bdaea47324e7bab583e2263f21d257b0aee61ed51521a5be45f5f5081ef",
        ),
    }
    for relative, images in required_images.items():
        content = (ROOT / relative).read_text(encoding="utf-8")
        for image in images:
            if image not in content:
                failures.append(f"controlled container image is not immutable: {relative}:{image}")
    return failures


def verify_document_identity_invariants() -> list[str]:
    """Require every controlled Markdown record to declare one unique formal document identifier."""
    failures: list[str] = []
    declared_by: dict[str, Path] = {}
    for document in sorted((ROOT / "docs").glob("*.md")):
        relative = document.relative_to(ROOT).as_posix()
        matches = list(DOCUMENT_ID_PATTERN.finditer(document.read_text(encoding="utf-8")))
        if len(matches) != 1:
            failures.append(f"controlled document must declare exactly one formal ID: {relative}")
            continue
        identifier = matches[0].group("identifier")
        prior = declared_by.get(identifier)
        if prior is not None:
            failures.append(
                f"duplicate controlled document ID {identifier}: {prior.relative_to(ROOT).as_posix()} and {relative}"
            )
            continue
        declared_by[identifier] = document
    return failures


def main() -> int:
    """Check release artifacts, configuration, workflow pins, and function comments across languages."""
    failures: list[str] = []
    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            failures.append(f"missing required release artifact: {relative}")

    env_text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key in REQUIRED_ENV:
        if key not in env_text:
            failures.append(f"missing configuration template entry: {key}")

    documented_function_count = 0
    documented_source_files = [ROOT / "conftest.py"]
    for relative_root in DOCUMENTED_PYTHON_ROOTS:
        documented_source_files.extend(
            source_file
            for source_file in (ROOT / relative_root).rglob("*.py")
            if not IGNORED_PYTHON_PARTS.intersection(source_file.relative_to(ROOT).parts)
        )
    for source_file in documented_source_files:
        relative = source_file.relative_to(ROOT).as_posix()
        module = ast.parse(source_file.read_text(encoding="utf-8"), filename=relative)
        for node in ast.walk(module):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                documented_function_count += 1
                if ast.get_docstring(node) is None:
                    failures.append(f"missing function docstring: {relative}:{node.lineno}:{node.name}")

    compose_text = (ROOT / "docker-compose.yaml").read_text(encoding="utf-8")
    if "alembic upgrade head" not in compose_text:
        failures.append("Compose backend does not apply migrations before startup")

    workflow_root = ROOT / ".github" / "workflows"
    action_pattern = re.compile(r"^\s*(?:-\s*)?uses:\s+[^\s@]+@([0-9a-f]{40})(?:\s+#.*)?$")
    for workflow in workflow_root.glob("*.yml"):
        for line_number, line in enumerate(workflow.read_text(encoding="utf-8").splitlines(), start=1):
            if "uses:" in line and not action_pattern.match(line):
                failures.append(f"un-pinned workflow action: {workflow.relative_to(ROOT)}:{line_number}")

    frontend_function_count, frontend_failures = verify_frontend_function_comments()
    cpp_method_count, cpp_failures = verify_cpp_api_comments()
    failures.extend(frontend_failures)
    failures.extend(cpp_failures)
    failures.extend(verify_ci_runtime_invariants())
    failures.extend(verify_backup_restore_invariants())
    failures.extend(verify_ocr_release_invariants())
    failures.extend(verify_compose_production_invariants())
    failures.extend(verify_review_packet_invariants())
    failures.extend(verify_container_image_invariants())
    failures.extend(verify_document_identity_invariants())

    if failures:
        print("Release verification failed:")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1
    print(
        f"Release verification passed: {len(REQUIRED_FILES)} controlled artifacts, "
        f"{documented_function_count} Python docstrings, {frontend_function_count} frontend function comments, "
        f"{cpp_method_count} C++ API comments, and workflow pins checked."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
