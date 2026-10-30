# C-Cube TravelOS API image
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# deps first for layer caching
COPY pyproject.toml README.md ./
RUN pip install --upgrade pip && pip install .

COPY . .

EXPOSE 8000

# migrations then server — override in compose/k8s as needed
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
