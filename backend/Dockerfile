# Use official Python slim image for a smaller, reproducible footprint
FROM python:3.11-slim-bookworm

# Set environment variables for non-interactive behavior and reproducible pyc
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies (required for some ML/Vision packages)
RUN apt-get update && apt-get install -y \
    build-essential \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Layer Optimization: Copy dependencies file first
COPY requirements.txt /app/

# Install Python dependencies with increased timeout
RUN pip install --no-cache-dir --default-timeout=100 -r requirements.txt

# Install specific agent dependencies
RUN pip install --no-cache-dir --default-timeout=100 langgraph-checkpoint-sqlite aiosqlite

# Copy the rest of the backend codebase
COPY . /app/

# Note: NO .env files or secrets are copied due to .dockerignore
# Secrets will be passed at runtime.

EXPOSE 8000

# Start the FastAPI agent server
WORKDIR /app/agent
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
