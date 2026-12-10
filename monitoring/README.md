# Monitoring configuration

This directory contains the repository-owned Prometheus scrape and alert baseline. It is a configuration artifact, not a complete production monitoring deployment.

## Use

Mount `prometheus.yml` and `alert-rules.yml` into Prometheus, keep the API and Prometheus on a private network, and configure bearer authentication through the deployment secret manager when `METRICS_AUTH_TOKEN` is enabled. Do not commit a token or embed a production secret in this directory.

The API exposes route-level HTTP counters and gauges sourced from PostgreSQL. `roadmap_document_resources` includes zero values for empty workflow states, and `roadmap_document_oldest_active_start_seconds` is zero when no lease is active. A nonzero lease age is compared with `roadmap_document_worker_lease_seconds`. The failure rule stays active while terminal failures remain in the database. Authorized administrators can inspect the same state at `/api/v1/admin/processing`.

Run `promtool test rules monitoring/alert-rules.test.yml` to check worker alert timing, empty queues and the API error ratio. A sustained 5xx fraction above 5% triggers the alert even when fewer than one request per second reaches the API. The regression includes an idle API and traffic from a different scrape job.

## Alert ownership

The release owner must assign notification destinations and escalation times for API availability, elevated 5xx responses, terminal document failures, and lease expirations. Alert rules do not define an on-call rotation or an incident SLA by themselves.
