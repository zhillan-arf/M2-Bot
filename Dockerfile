# Multi-Platform Assistant Bot (Discord + Telegram)
# Optimized for deployment on Zeabur and other container platforms

FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast package management
RUN pip install uv

# Set working directory
WORKDIR /app

# Copy dependency files first (for better layer caching)
COPY pyproject.toml uv.lock README.md ./

# Install dependencies only (without building the project itself)
RUN uv sync --frozen --no-dev --no-install-project

# Copy the rest of the application
COPY . .

# Now install the project itself
RUN uv sync --frozen --no-dev

# Create a non-root user for security
RUN useradd --create-home --shell /bin/bash botuser && \
    chown -R botuser:botuser /app
USER botuser

# Run the bot
CMD ["uv", "run", "python", "main.py"]

