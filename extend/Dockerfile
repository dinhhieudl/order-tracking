FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY .env* ./

RUN mkdir -p /app/db

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "from app.models import init_db; init_db()" || exit 1

CMD ["python", "-m", "app.main"]
