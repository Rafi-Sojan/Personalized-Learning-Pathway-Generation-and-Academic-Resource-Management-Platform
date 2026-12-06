"""Small dependency-free HTTP smoke/load test for a running API."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
from urllib.request import Request, urlopen


def request_once(url: str, expected_status: str | None = None) -> tuple[bool, float]:
    """Measure a probe and optionally require the expected readiness state."""
    started = time.perf_counter()
    try:
        request = Request(url, headers={"Accept": "application/json"})
        with urlopen(request, timeout=10) as response:
            if expected_status is None:
                response.read(32)
                healthy = response.status == 200
            else:
                snapshot = json.loads(response.read(65536))
                healthy = response.status == 200 and snapshot.get("status") == expected_status
            return healthy, time.perf_counter() - started
    except Exception:
        return False, time.perf_counter() - started


def main() -> int:
    """Run bounded concurrent readiness requests and summarize latency and failures."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000/health")
    parser.add_argument("--requests", type=int, default=50)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--expect-status", help="Require this JSON status for every HTTP 200 probe")
    args = parser.parse_args()
    if args.requests < 1 or args.workers < 1:
        raise SystemExit("requests and workers must be positive")
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(lambda _: request_once(args.url, args.expect_status), range(args.requests)))
    successful = sum(1 for ok, _ in results if ok)
    latencies = sorted(duration for _, duration in results)
    percentile_index = min(len(latencies) - 1, int(len(latencies) * 0.95))
    print(f"successful={successful}/{args.requests} p95_ms={latencies[percentile_index] * 1000:.2f}")
    return 0 if successful == args.requests else 1


if __name__ == "__main__":
    raise SystemExit(main())
