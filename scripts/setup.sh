#!/usr/bin/env bash
set -euo pipefail
python scripts/check_environment.py
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt -r ml/requirements.txt
cd frontend
npm ci
cd ..
echo "Backend dependencies installed. Run: uvicorn app.main:app --reload --app-dir backend"
