# 11 · Testing Report

## 1. Automated backend tests (pytest)
Command: `cd backend && pip install -r requirements-dev.txt && pytest --cov=app`
Result: **56 passed, 0 failed, ~5.8 s**; line coverage **77 %** (1,814 statements). Raw output: `test_results/pytest_verbose.txt`, `test_results/coverage.txt`.
Tests run against in-memory `mongomock` with a throw-away storage folder; they never touch a real database or the LLM API.

| Test file | Tests |
|-----------|-------|
| test_ai.py | 9 |
| test_assets_crud.py | 5 |
| test_auth.py | 9 |
| test_etl.py | 10 |
| test_lambda.py | 3 |
| test_maintenance.py | 4 |
| test_ml.py | 8 |
| test_reports_analytics.py | 5 |
| test_upload.py | 3 |

Areas covered: login/lockout/JWT, role enforcement per endpoint, asset and maintenance CRUD and validation, technician visibility,
ETL transforms and counters, CSV upload (good and bad input), ML prediction API and metadata, AI routing/allow-list/fallback,
report generation and month validation, analytics endpoints, Lambda validator logic.

## 2. Coverage gaps (honest list)
| Module | Coverage | Why |
|--------|----------|-----|
| `ml_models/train_model.py` | 0 % | training is run manually (7.5 s); artifacts are tested through the prediction API |
| `ml_models/eda.py` | 0 % | figure generation script |
| `ai/llm.py` | 55 % | real HTTP call to the Anthropic API is not exercised (no key in CI) |
| `routers/users.py` | 62 % | some admin edge cases untested |
| `database/__init__.py` | 61 % | real-MongoDB branch untested |

## 3. UI / end-to-end checks
Playwright scripts in `e2e/` log in with each role, visit every page, submit forms (asset create, upload CSV, prediction,
AI question, report), capture the 15 screenshots in `docs/screenshots/`, and collect browser console errors, failed requests
(HTTP ≥400) and horizontal overflow at phone width. They were run against the app served by FastAPI with the production build.
These scripts are **screenshot/smoke checks, not an assertion-based test suite**.
Run: start the backend with `FRONTEND_DIST=../frontend/dist`, then `NODE_PATH=$(npm root -g) node e2e/shots.js`.

## 4. Static checks
`cfn-lint` on the CloudFormation template: clean. Shell scripts syntax-checked (`bash -n`); IAM JSON validated; `docker compose config` validates.
Frontend production build succeeds.

## 5. NOT tested
- Docker images were **not built or run** (no Docker daemon in the build environment).
- **AWS deployment, S3, Lambda trigger, CloudWatch alarms** were not run against a real account.
- Live LLM responses (only offline mode and stubs).
- Real MongoDB (tests use mongomock; compose file is configured for it).
- Load/performance and formal security testing; accessibility audit beyond basic labels; cross-browser (Chromium only).
- Real-world accuracy of ML models (synthetic data).

## 6. Manual test checklist for the team
Use `13_demo_script.md`; tick each item on the deployed system and attach screenshots.
