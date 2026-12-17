# Lightweight API image: FastAPI + ffmpeg + edge-tts + Korean/Thai/Japanese fonts
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fonts-noto-cjk fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY app ./app

ENV MEDIA_DIR=/data/media \
    PORT=8080 \
    RENDER_PRESET=veryfast \
    RENDER_FPS=24 \
    JOB_WORKERS=1

RUN mkdir -p /data/media
EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
