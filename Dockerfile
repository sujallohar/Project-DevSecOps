# ==============================================================================
# Multi-stage Dockerfile for TaskBoard Flask App
# Stage 1: Build dependencies in a full Python image
# Stage 2: Copy into a slim image for minimal attack surface & size
# ==============================================================================

# ── Stage 1: Builder ─────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# Install only build-time system deps (gcc for psycopg2 if needed)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: Production ─────────────────────────────────────────────────────
FROM python:3.12-slim AS production

# Security: run as non-root user
RUN groupadd -r appgroup && \
    useradd -r -g appgroup -d /app -s /sbin/nologin appuser

WORKDIR /app

# Bring in only the installed Python packages from the builder
COPY --from=builder /install /usr/local

# Install minimal runtime deps (libpq for psycopg2)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq5 && \
    rm -rf /var/lib/apt/lists/*

# Copy application source
COPY app.py wsgi.py config.py db.py ./
COPY static/ ./static/

# Switch to non-root user
USER appuser

EXPOSE 5000

# Health-check for orchestrators (Docker, ECS, K8s)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')" || exit 1

# Production-grade WSGI server
CMD ["gunicorn", "wsgi:app", "--bind", "0.0.0.0:5000", "--workers", "4", "--access-logfile", "-"]
