# ──────────────────────────────────────────────────────────────────────────────
# CareBuddy — Cloud Run Dockerfile
# ──────────────────────────────────────────────────────────────────────────────
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system deps needed by cryptography / anyio
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the full application
COPY . .

# Cloud Run sets PORT env var; default 8080
ENV PORT=8080

# Expose port (documentation only; Cloud Run uses $PORT)
EXPOSE 8080

# Start the FastAPI server
CMD ["python", "app.py"]
