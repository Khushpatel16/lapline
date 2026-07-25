# Lapline backend — FastAPI + FastF1
FROM python:3.11-slim

# FastF1/pandas/scipy ship manylinux wheels, so no compiler toolchain is needed.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    # Cache lives on the mounted persistent volume in production.
    LAPLINE_CACHE_DIR=/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh \
    && mkdir -p /data /app/.data

# Stay as root: Railway/Render persistent volumes are typically root-owned, and
# the FastF1 cache + SQLite DB must be writable under /data at runtime.

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT','8000') + '/api/health', timeout=3)"

ENTRYPOINT ["/docker-entrypoint.sh"]
# Railway/Render/Fly inject $PORT; default to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
