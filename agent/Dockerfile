# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV HOME=/home/user
ENV PATH=/home/user/.local/bin:$PATH
ENV PYTHONPATH=$HOME/app/agent:$HOME/app
ENV HF_HUB_OFFLINE=1

# Install system dependencies
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user
RUN useradd -m -u 1000 user
USER user
WORKDIR $HOME/app

# Copy the entire context
COPY --chown=user . .

# Detect where requirements are and install
RUN if [ -f "agent/requirements.txt" ]; then \
        pip install --no-cache-dir --upgrade pip && \
        pip install --no-cache-dir -r agent/requirements.txt; \
    elif [ -f "requirements.txt" ]; then \
        pip install --no-cache-dir --upgrade pip && \
        pip install --no-cache-dir -r requirements.txt; \
    fi

# Pre-download models to the image-level cache
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
    SentenceTransformer('BAAI/bge-small-en-v1.5'); \
    CrossEncoder('BAAI/bge-reranker-base')"

# EXTREMELY IMPORTANT: Change into the agent directory if it exists
# This ensures uvicorn finds main.py and imports work locally
WORKDIR $HOME/app/agent

# Hugging Face Spaces expect the app on port 7860
EXPOSE 7860

# Run the application with DEBUG logging to catch silent crashes
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860", "--log-level", "debug"]
