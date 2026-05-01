FROM python:3.11-slim

WORKDIR /app

# Install system deps for browser_cookie3 (needs keyring access)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app code
COPY app/ ./app/
COPY .env* ./

# Create db directory
RUN mkdir -p /app/db

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "from app.models import init_db; init_db()" || exit 1

# Default: run scheduler
CMD ["python", "-m", "app.scheduler"]
