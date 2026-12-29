# AssetPulse AI – Intelligent Predictive Maintenance & Asset Management

Full-stack capstone: **React + FastAPI + MongoDB**, Pandas/PySpark ETL, 3 scikit-learn models, 3 GenAI features, Docker and AWS assets.
Data are **synthetic**. All predictions and AI text are advisory. Documentation index: `docs/`.

## Layout
```
backend/   FastAPI app (app/), ETL, ML (artifacts included), AI, tests, scripts (dataset, PySpark)
frontend/  React 18 + Vite SPA
data/      raw, sample and processed data + DATA_DICTIONARY.md
deploy/aws CloudFormation, IAM policies, Lambda, scripts, CloudWatch notes
docs/      01-13 documents, diagrams, figures, screenshots, test results
e2e/       Playwright screenshot/smoke scripts
AssetPulse_AI_Final_Presentation.pptx
```

## Quick start (no database needed – in-memory demo DB)
```bash
cd frontend && npm install && npm run build && cd ..
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
FRONTEND_DIST=../frontend/dist uvicorn app.main:app --port 8000     # http://localhost:8000
```
API docs: http://localhost:8000/docs. Demo logins: `admin@assetpulse.local / Admin@123`,
`manager@assetpulse.local / Manager@123`, `tech1@assetpulse.local / Tech@1234`. Change them for any real use.
Dev mode: `uvicorn app.main:app --reload` and `cd frontend && npm run dev` (proxy to :8000).

## Tests
`cd backend && pip install -r requirements-dev.txt && pytest --cov=app` → 56 passed, 77 % coverage.

## ML / ETL / Spark
```bash
cd backend
python scripts/generate_dataset.py          # regenerate data (seed 42)
python -m app.ml_models.train_model         # retrain, writes artifacts + docs/figures
python scripts/pyspark_demo.py --rows 500000  # needs Java + pip install pyspark
```

## Docker
```bash
cp .env.example .env     # set JWT_SECRET (openssl rand -hex 32) and MONGO_PASSWORD; optional ANTHROPIC_API_KEY
docker compose up --build   # http://localhost
```
MongoDB sits on an internal network and is not published. (Compose is validated with `docker compose config`; images were not built by the author.)

## AWS
See `docs/09_aws_documentation.md`. Never commit `.env`, keys or credentials. Deployment has not been performed by the author.

## Azure
One Ubuntu VM running Docker Compose, with automatic HTTPS (Caddy). In Azure Cloud Shell (Bash):
```bash
git clone -b divya https://github.com/divyamuniraj2605/AssetPulse-AI-.git && cd AssetPulse-AI-
bash deploy/azure/deploy.sh
```
It finds a region and VM size the subscription allows, creates resource group `rg-assetpulse`, deploys the committed code and prints
the URL with newly generated passwords. Run it again to publish new commits; data and passwords are kept.
Files: `deploy/azure/` and `docker-compose.azure.yml`. Delete everything with `az group delete -n rg-assetpulse`.

## Generative AI
Set `GEMINI_API_KEY` (Google AI Studio) or `ANTHROPIC_API_KEY` for live LLM answers; without a key, or if a call fails, the app uses
an offline, data-grounded mode. On the Azure VM run `bash deploy/azure/set-gemini-key.sh`: it asks for the key without showing it.
