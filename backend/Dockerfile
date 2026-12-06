# Build context = repository root (so that data/ and the trained models can be copied):
#   docker build -f backend/Dockerfile -t assetpulse-backend .
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend/app backend/app
COPY data/raw data/raw
COPY data/sample data/sample
# ML artifacts are part of backend/app/ml_models/artifacts. If they are missing the app trains on first start.

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /srv/backend/storage /srv/docs/figures \
    && chown -R appuser /srv
USER appuser

WORKDIR /srv/backend
ENV DATA_DIR=/srv/data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health',timeout=4).status==200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
