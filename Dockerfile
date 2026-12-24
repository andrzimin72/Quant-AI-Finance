# =============================================================================
# Dockerfile — Multi-stage production build for QuantAI-Finance-Engine
# =============================================================================

# =============================================================================
# Stage 1: Builder — install dependencies
# =============================================================================
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files first (for better layer caching)
COPY pyproject.toml requirements*.txt ./

# Install dependencies into a virtualenv
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -e ".[api,ml,cache,observability]"

# =============================================================================
# Stage 2: Runtime — minimal production image
# =============================================================================
FROM python:3.12-slim AS runtime

# Metadata (OCI labels)
LABEL org.opencontainers.image.title="QuantAI Finance Engine"
LABEL org.opencontainers.image.description="AI-native quantitative finance platform"
LABEL org.opencontainers.image.vendor="Sara"
LABEL org.opencontainers.image.licenses="MIT"

# Build arguments
ARG VERSION=dev
ARG BUILD_DATE=unknown
ARG VCS_REF=unknown

LABEL org.opencontainers.image.version="${VERSION}"
LABEL org.opencontainers.image.created="${BUILD_DATE}"
LABEL org.opencontainers.image.revision="${VCS_REF}"

# Create non-root user for security
RUN groupadd -r quantai && useradd -r -g quantai -m quantai

WORKDIR /app

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=quantai:quantai src/ ./src/
COPY --chown=quantai:quantai api/ ./api/
COPY --chown=quantai:quantai app/ ./app/
COPY --chown=quantai:quantai pyproject.toml ./
COPY --chown=quantai:quantai prometheus/ ./prometheus/

# Install the package (uses cached dependencies)
RUN pip install --no-cache-dir --no-deps -e .

# Create necessary directories
RUN mkdir -p /app/data/outputs /app/logs /app/demo_outputs && \
    chown -R quantai:quantai /app

# Switch to non-root user
USER quantai

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    QUANTAI_QUIET=1 \
    PORT=8000

# Expose ports
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/ || exit 1

# Default command: run the FastAPI backend
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]