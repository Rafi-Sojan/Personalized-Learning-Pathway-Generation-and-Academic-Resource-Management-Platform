FROM python:3.12.16-slim-trixie@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5

# Update glibc, account tools, TLS and compression libraries from Debian security.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libc6 libc-bin libssl3t64 libzstd1 login.defs openssl openssl-provider-legacy passwd zlib1g \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
COPY backend/requirements-storage.txt ./requirements-storage.txt
RUN pip install --no-cache-dir -r requirements.txt -r requirements-storage.txt
COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations ./migrations
COPY database/rvce_catalog.json database/rvce_source_documents.json database/rvce-course-record.schema.json database/rvce_course_candidates.json database/rvce_course_conflicts.json ./database/
COPY ml ./ml
COPY scripts ./scripts
RUN useradd --create-home --uid 10001 appuser && mkdir -p /app/storage/uploads /app/storage/processed && chown -R appuser:appuser /app

# Add the startup script.
COPY backend/entrypoint.sh /app/entrypoint.sh

# Normalize Windows CRLF line endings.
RUN sed -i 's/\r$//' /app/entrypoint.sh

USER appuser

EXPOSE 10000

CMD ["/bin/sh", "/app/entrypoint.sh"]

