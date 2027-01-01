FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app HOME=/data MPLCONFIGDIR=/tmp NUMBA_CACHE_DIR=/tmp
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
# Uploaded files live in the /data volume, never in the image
RUN useradd --system --uid 10001 mindpulse && mkdir /data && chown mindpulse /data
USER mindpulse
WORKDIR /data
# One worker: each holds the signal libraries in memory, and startup upgrades the database
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
