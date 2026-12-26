# Build from the repository root:  docker build -f backend/Dockerfile -t hairfit-api .
FROM python:3.12-slim
# MediaPipe and OpenCV need these shared libraries even without a display
RUN apt-get update && apt-get install -y --no-install-recommends libegl1 libgles2 libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app app
COPY backend/assets assets
COPY backend/data data
COPY backend/models models
COPY supabase/migrations migrations
RUN useradd -r -u 10001 hairfit && mkdir .storage && chown hairfit .storage
USER hairfit
ENV ENVIRONMENT=production PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
