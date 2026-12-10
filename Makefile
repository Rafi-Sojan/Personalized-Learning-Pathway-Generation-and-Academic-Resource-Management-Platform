PYTHON ?= python

.PHONY: environment release-environment install backend frontend test quality security cpp compose-up compose-down compose-smoke migrate evaluate validate-rvce extract-rvce release-verify load-test clean

environment:
	$(PYTHON) scripts/check_environment.py

release-environment:
	$(PYTHON) scripts/check_release_environment.py

install: environment
	$(PYTHON) -m pip install -r backend/requirements.txt -r ml/requirements.txt

backend:
	$(PYTHON) -m uvicorn app.main:app --reload --app-dir backend

frontend:
	cd frontend && npm ci && npm run dev

compose-up:
	docker compose up --build

compose-down:
	docker compose down

migrate:
	$(PYTHON) -m alembic -c backend/alembic.ini upgrade head

test: environment
	$(PYTHON) -m pytest backend/tests ml/tests tests

quality: environment
	$(PYTHON) -m compileall -q backend ml tests scripts
	$(PYTHON) -m ruff check backend ml tests
	$(PYTHON) -m mypy backend/app --ignore-missing-imports
	$(PYTHON) -m pytest backend/tests ml/tests tests
	cd frontend && npm ci && npm run build && npm audit --audit-level=high

security:
	pip-audit -r backend/requirements.txt -r backend/requirements-ocr.txt -r backend/requirements-storage.txt -r ml/requirements.txt
	cd frontend && npm audit --audit-level=high

evaluate:
	$(PYTHON) scripts/evaluate_learning.py ml/evaluation/benchmark.example.json --minimum mapping_f1=0.80 --minimum ranking_ndcg=0.80 --minimum historical_ranking_ndcg=0.80

validate-rvce:
	$(PYTHON) scripts/validate_rvce_courses.py database/rvce_courses.json

extract-rvce:
	$(PYTHON) scripts/extract_rvce_candidates.py --source-root "$(RVCE_SYLLABUS_DIR)"
	$(PYTHON) scripts/validate_rvce_courses.py database/rvce_course_candidates.json

release-verify:
	$(PYTHON) scripts/verify_release.py

load-test:
	$(PYTHON) scripts/load_test.py --url http://localhost:8000/health/ready --requests 100 --workers 10

compose-smoke:
	docker compose up --build --wait
	$(PYTHON) scripts/load_test.py --url http://localhost:8000/health/ready --requests 1 --workers 1 --expect-status ready
	curl --fail --retry 5 --retry-connrefused http://localhost:5173/health

cpp:
	cmake -S scoring-engine -B scoring-engine/build
	cmake --build scoring-engine/build --config Release

clean:
	cmake --build scoring-engine/build --target clean 2>NUL || exit 0
