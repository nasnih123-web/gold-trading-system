# Production image (Increment 9): FastAPI backend + the built web panel, served by uvicorn behind a TLS reverse proxy.
# NOT deployed anywhere by this repository: hosting is an owner decision (docs/DEPLOYMENT.md). Build context = repo root.
#   docker build -f infrastructure/docker/Dockerfile -t gts-backend .

FROM node:22-bookworm-slim AS web
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY shared/ /src/shared/
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN groupadd --system --gid 10001 gts && useradd --system --uid 10001 --gid gts --home-dir /app --shell /usr/sbin/nologin gts
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=web /src/frontend/dist /app/web
RUN chown -R gts:gts /app
USER gts
ENV GTS_ENV=production GTS_DEPLOYMENT_MODE=cloud GTS_API_HOST=0.0.0.0 GTS_API_PORT=8765 GTS_AUTH_MODE=users \
    GTS_SERVE_UI=true GTS_UI_DIST=/app/web GTS_TRUST_PROXY_HEADERS=true GTS_RATE_LIMIT_BACKEND=database \
    GTS_SECRET_BACKEND=database
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/api/v1/health/ready', timeout=4).status == 200 else 1)"
# exec form: uvicorn is PID 1 and receives SIGTERM directly -> graceful shutdown (in-flight requests finish, the
# lifespan stops background loops and releases connectors) within --timeout-graceful-shutdown.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765", "--proxy-headers", "--forwarded-allow-ips", "*", \
     "--workers", "2", "--timeout-graceful-shutdown", "20", "--no-server-header"]
