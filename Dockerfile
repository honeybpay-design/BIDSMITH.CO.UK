FROM node:22-bookworm-slim AS web-build
WORKDIR /src
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
# Same origin; no API secrets or external backend URL in browser bundle.
ENV VITE_API_URL=""
RUN npm run build
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BIDSMITH_MODE=closed WEB_DIST=/app/web/dist
WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && useradd --create-home --uid 10001 bidsmith
COPY backend/ ./backend/
COPY --from=web-build /src/dist ./web/dist
COPY pipelines/ ./pipelines/
# Runtime source must be readable by the unprivileged user even when build context uses umask 077.
RUN chmod -R a+rX /app/backend /app/pipelines /app/web/dist
USER 10001
RUN python -c "from pipelines.sync import sync; from backend.app import app"
EXPOSE 8000
CMD ["uvicorn","backend.app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
