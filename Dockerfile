# Stage 1: build the web app (Aadi UI kit is vendored in frontend/src/aadi-ui, so no private registry is needed)
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund --legacy-peer-deps
COPY frontend/ ./
RUN npm run build

# Stage 2: the API, serving the built web app
FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY aadi_platform ./aadi_platform
COPY aadi_org ./aadi_org
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .
COPY --from=web /web/dist ./frontend/dist
RUN useradd --system --no-create-home app && chown -R app /srv
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status==200 else 1)"
# First start creates what is missing (python -m app.schema); replace with Alembic revisions once your tables start to change.
CMD ["sh", "-c", "python -m app.schema && exec uvicorn app.main:factory --factory --host 0.0.0.0 --port 8000"]
#CMD ["uvicorn", "app.main:factory", "--factory", "--host", "0.0.0.0", "--port", "8000"]
