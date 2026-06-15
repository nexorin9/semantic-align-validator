# semantic-align-validator - Docker image (API + Frontend build)
FROM python:3.11-slim

# Install system dependencies: tesseract-ocr for PDF OCR, git for version info, nodejs for frontend build
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-chi-sim \
    tesseract-ocr-chi-tra \
    libtesseract-dev \
    poppler-utils \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 18.x for frontend build
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project source
COPY . .

# Build frontend
WORKDIR /app/frontend
RUN npm ci && npm run build

# Return to app directory
WORKDIR /app

# Create necessary directories
RUN mkdir -p /app/logs /app/data /app/output

# Expose FastAPI port
EXPOSE 8000

# Default: run API service
CMD ["python", "-m", "src.api.main"]
