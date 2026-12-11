# ONLINE DEMO image (for showing the client). The gym itself uses the offline
# Windows install (scripts/make-release.ps1), not Docker.
#   docker build -t leo-demo .
#   docker run -p 7860:7860 leo-demo

FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DEMO_MODE=true DATA_DIR=/app/data BACKUP_DIR=/app/backups PORT=7860
WORKDIR /app
COPY backend/pyproject.toml backend/pyproject.toml
COPY scripts/requirements_from_pyproject.py /tmp/req.py
RUN python /tmp/req.py backend/pyproject.toml > /tmp/requirements.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt
COPY backend/app backend/app
COPY --from=web /web/dist frontend/dist
RUN useradd --create-home --uid 1000 leo && mkdir -p /app/data /app/backups && chown -R leo /app
USER leo
EXPOSE 7860
# Each container start seeds fresh sample data relative to today (demo mode).
CMD ["sh", "-c", "python -c \"import secrets,os; open('/app/.env','w').write('SECRET_KEY='+secrets.token_urlsafe(48))\" && exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT}"]
