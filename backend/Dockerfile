FROM python:3.15.0-slim-trixie@sha256:f5b92f2a669a4c347044f29367f31983280b648250ca94dea66f98c53bc87e58

# Apply Debian security updates to the installed TLS and compression libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade libssl3t64 libzstd1 openssl openssl-provider-legacy zlib1g \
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

