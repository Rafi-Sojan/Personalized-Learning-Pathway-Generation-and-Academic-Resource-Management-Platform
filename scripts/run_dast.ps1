param(
    [string]$BaseUrl = "http://host.docker.internal:8000"
)

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker is required for the OWASP ZAP baseline scan"
}

$workspace = (Get-Location).Path
docker run --rm -t --user 0 --mount "type=bind,source=$workspace,target=/zap/wrk" ghcr.io/zaproxy/zaproxy:2.17.0@sha256:781a2bdaea47324e7bab583e2263f21d257b0aee61ed51521a5be45f5f5081ef zap-baseline.py -t $BaseUrl -r /zap/wrk/zap-report.html -J /zap/wrk/zap-report.json
