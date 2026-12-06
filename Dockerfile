FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DL_CLOUD_MODE=1 \
    DL_DATA_DIR=/data

WORKDIR /app

# System libraries for matplotlib, Pillow, PyMuPDF, ezdxf & clean fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
        libfreetype6 \
        libpng16-16 \
        fonts-dejavu-core \
        fonts-liberation \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

# Copy ONLY clean application code & read-only bundled assets (NEVER secrets or local runs!)
COPY app /app/app
COPY backend /app/backend
COPY gfc_engine /app/gfc_engine
COPY frontend /app/frontend
COPY assets /app/assets
COPY skills/bridge-gfc-suite /app/skills/bridge-gfc-suite
COPY knowledge_base/seed_corpus /app/knowledge_base/seed_corpus

RUN mkdir -p /data /app/docs

EXPOSE 8769

HEALTHCHECK --interval=30s --timeout=8s --start-period=25s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8769/api/health || exit 1

CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8769", "--workers", "3", "--proxy-headers", "--forwarded-allow-ips=*"]
