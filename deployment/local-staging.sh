#!/usr/bin/env bash
# Launch an independent, loopback-only staging workspace from locally built images.
# Run from the repository root with rootless Podman and the OCR-enabled backend.
set -euo pipefail

pod=ilr-local-staging
volume="$pod-files"
backend=${STAGING_BACKEND_IMAGE:?Set STAGING_BACKEND_IMAGE to the local OCR image ID}
frontend=${STAGING_FRONTEND_IMAGE:?Set STAGING_FRONTEND_IMAGE to the local frontend image ID}
postgres=$(awk '/image: postgres:/{print "docker.io/library/" $2}' docker-compose.yaml)
redis=$(awk '/image: redis:/{print "docker.io/library/" $2}' docker-compose.yaml)
pause=$(podman images --format '{{.Repository}}:{{.Tag}}' | awk '/^localhost\/podman-pause:/ && !seen++')
if [[ -z "$pause" || "$postgres" != *@sha256:* || "$redis" != *@sha256:* ]]; then
    echo "A local Podman pause image and the pinned Compose database images are required." >&2
    exit 1
fi
postgres="docker.io/library/postgres@${postgres##*@}"
redis="docker.io/library/redis@${redis##*@}"
for image in "$backend" "$frontend" "$postgres" "$redis"; do
    podman image exists "$image" || { echo "Missing local image $image" >&2; exit 1; }
done
if podman pod exists "$pod" || podman volume exists "$volume"; then
    echo "An existing staging pod or upload volume was found. Inspect it before starting a new workspace." >&2
    exit 1
fi

# Keep all credentials independent of existing application and learner databases.
POSTGRES_PASSWORD=$(openssl rand -hex 32)
SECRET_KEY=$(openssl rand -hex 48)
METRICS_AUTH_TOKEN=$(openssl rand -hex 32)
export POSTGRES_PASSWORD SECRET_KEY METRICS_AUTH_TOKEN
export DATABASE_URL="postgresql+psycopg://rvce:$POSTGRES_PASSWORD@127.0.0.1:5432/rvce"
podman pod create --name "$pod" --infra-image "$pause" --network slirp4netns:allow_host_loopback=false \
    -p 127.0.0.1:5173:5173 -p 127.0.0.1:8000:8000 >/dev/null
trap 'podman pod stop "$pod" >/dev/null' ERR
podman volume create "$volume" >/dev/null
run=(--pull=never --pod "$pod")
podman run -d "${run[@]}" --name "$pod-db" -e POSTGRES_PASSWORD -e POSTGRES_USER=rvce -e POSTGRES_DB=rvce "$postgres" >/dev/null
podman run -d "${run[@]}" --name "$pod-cache" "$redis" redis-server --bind 127.0.0.1 >/dev/null
for attempt in {1..40}; do
    if podman exec "$pod-db" pg_isready -h 127.0.0.1 -U rvce -d rvce >/dev/null; then break; fi
    sleep 1
done
app=("${run[@]}" -e ENVIRONMENT=staging -e PORT=8000 -e SECRET_KEY -e METRICS_AUTH_TOKEN -e DATABASE_URL
    -e REDIS_URL=redis://127.0.0.1:6379/0 -e DOCUMENT_PROCESSING_MODE=worker -e OCR_ENABLED=true
    -e UPLOAD_DIR=/app/storage/uploads -e PROCESSED_DIR=/app/storage/processed -v "$volume:/app/storage")
podman run --rm "${app[@]}" "$backend" python -m alembic -c alembic.ini upgrade head
podman run -d "${app[@]}" --name "$pod-api" "$backend" uvicorn app.main:app --host 0.0.0.0 --port 8000 >/dev/null
podman run -d "${app[@]}" --name "$pod-worker" "$backend" python scripts/process_documents.py --loop >/dev/null
podman run -d "${run[@]}" --name "$pod-ui" "$frontend" >/dev/null
curl --retry 20 --retry-delay 1 --retry-all-errors -fsS http://127.0.0.1:8000/health/ready
curl --retry 10 --retry-delay 1 --retry-all-errors -fsS http://127.0.0.1:5173/login >/dev/null
echo "Local staging is ready at http://localhost:5173. Stop it with podman pod stop $pod."
