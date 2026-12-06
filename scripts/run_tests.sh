#!/usr/bin/env bash
set -euo pipefail
python scripts/check_environment.py
python -m pytest backend/tests ml/tests tests
