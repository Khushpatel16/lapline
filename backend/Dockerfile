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

# Create runtime directories and drop root privileges. Railway can mount its
# persistent volume at /data for both FastF1 cache and the SQLite product DB.
RUN mkdir -p /data /app/.data \
    && useradd --create-home --uid 10001 lapline \
    && chown -R lapline:lapline /app /data

# Optional: bake a warm cache into the image at build time by uncommenting.
# Needs network during build and makes the image larger, but startup is instant.
# RUN python -m scripts.warm_cache --year 2024 --races 2 || true

EXPOSE 8000

USER lapline

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT','8000') + '/api/health', timeout=3)"

# Railway/Render/Fly inject $PORT; default to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
