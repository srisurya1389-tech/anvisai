# Multi-stage build: compile the React app, then run the API that also serves it.
FROM node:22-alpine AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund || npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/backend \
    FRONTEND_DIST=/app/frontend/dist \
    UPLOAD_DIR=/app/data/uploads \
    CHECKPOINTS_DIR=/app/data/checkpoints
WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
COPY backend/requirements-ml.txt /app/backend/requirements-ml.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt \
    && pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r /app/backend/requirements-ml.txt

COPY alembic.ini /app/alembic.ini
COPY alembic /app/alembic
COPY intelligence /app/intelligence
COPY agents /app/agents
COPY backend/app /app/backend/app
COPY --from=frontend /src/frontend/dist /app/frontend/dist

RUN useradd --create-home --uid 10001 anvis \
    && mkdir -p /app/data/uploads /app/data/checkpoints \
    && chown -R anvis /app/data
USER anvis

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT','8080') + '/api/health', timeout=3)"

# Cloud Run injects PORT (default 8080). Run Alembic migrations then launch Uvicorn.
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers"]
