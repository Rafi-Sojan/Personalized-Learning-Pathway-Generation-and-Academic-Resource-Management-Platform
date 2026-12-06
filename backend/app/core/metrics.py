from collections import Counter
from datetime import datetime, timezone
import re
from threading import Lock


_DYNAMIC_PATH = re.compile(r"/[0-9a-fA-F]{8,}(?=/|$)|/[0-9a-fA-F-]{32,}(?=/|$)")
_PROCESSING_STATES = ("uploaded", "queued", "processing", "retryable", "processed", "failed", "ready")


def normalize_path(path: str) -> str:
    """Prevent unbounded metric cardinality from resource and UUID paths."""
    return _DYNAMIC_PATH.sub("/:id", path)


def render_document_metrics(counts: dict[str, int], oldest: datetime | None, timeout: int) -> str:
    """Render durable queue and lease gauges, including zero-valued states."""
    started = oldest.replace(tzinfo=timezone.utc) if oldest and oldest.tzinfo is None else oldest
    lines = [
        "# HELP roadmap_document_resources Documents by durable processing state.",
        "# TYPE roadmap_document_resources gauge",
    ]
    lines.extend(f'roadmap_document_resources{{state="{state}"}} {counts.get(state, 0)}' for state in _PROCESSING_STATES)
    lines.extend([
        "# HELP roadmap_document_oldest_active_start_seconds Unix start time of the oldest active lease, or zero.",
        "# TYPE roadmap_document_oldest_active_start_seconds gauge",
        f"roadmap_document_oldest_active_start_seconds {started.timestamp() if started else 0}",
        "# HELP roadmap_document_worker_lease_seconds Configured deadline for an active worker lease.",
        "# TYPE roadmap_document_worker_lease_seconds gauge",
        f"roadmap_document_worker_lease_seconds {timeout}",
    ])
    return "\n".join(lines) + "\n"


class Metrics:
    def __init__(self) -> None:
        """Create synchronized counters for requests, response codes, and worker outcomes."""
        self._lock = Lock()
        self.requests: Counter[tuple[str, str]] = Counter()
        self.statuses: Counter[str] = Counter()
        self.worker: Counter[str] = Counter()

    def observe_request(self, method: str, path: str, status_code: int) -> None:
        """Record a request using a normalized path to bound metric-label cardinality."""
        with self._lock:
            self.requests[(method, normalize_path(path))] += 1
            self.statuses[str(status_code)] += 1

    def observe_worker(self, outcome: str) -> None:
        """Increment the counter for one document-worker outcome."""
        with self._lock:
            self.worker[outcome] += 1

    def render_prometheus(self) -> str:
        """Render a consistent Prometheus text snapshot of all process-local counters."""
        with self._lock:
            lines = ["# HELP roadmap_http_requests_total Total HTTP requests.", "# TYPE roadmap_http_requests_total counter"]
            lines.extend(f'roadmap_http_requests_total{{method="{method}",path="{path}"}} {count}' for (method, path), count in self.requests.items())
            lines.extend(["# HELP roadmap_http_responses_total Total HTTP responses by status code.", "# TYPE roadmap_http_responses_total counter"])
            lines.extend(f'roadmap_http_responses_total{{status="{status}"}} {count}' for status, count in self.statuses.items())
            lines.extend(["# HELP roadmap_document_worker_total Document worker outcomes.", "# TYPE roadmap_document_worker_total counter"])
            lines.extend(f'roadmap_document_worker_total{{outcome="{outcome}"}} {count}' for outcome, count in self.worker.items())
            return "\n".join(lines) + "\n"


metrics = Metrics()
