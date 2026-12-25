# GitArch FastAPI Backend — Hardened Non-Root Docker Image (Hugging Face Spaces / Cloud)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

# Create non-root user (uid 1000 required by Hugging Face Spaces security policy)
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

# Install Python dependencies first for optimal Docker layer caching
COPY --chown=user:user requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy only runtime backend code (never .env, .venv, or tests)
COPY --chown=user:user main.py ./
COPY --chown=user:user app ./app

USER user
EXPOSE 7860

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860} --proxy-headers --forwarded-allow-ips='*'"]
