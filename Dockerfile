# ============================================================
# Stage 1 — Dependency builder
# Installs packages into an isolated venv; keeps build tools
# out of the final image.
# ============================================================
FROM python:3.11-slim AS builder

WORKDIR /install

COPY requirements.txt .

RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
    /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# ============================================================
# Stage 2 — Production image
# Minimal runtime: only the venv and the application script.
# ============================================================
FROM python:3.11-slim AS final

# Non-root user for runtime security
RUN groupadd --gid 1001 appgroup && \
    useradd --uid 1001 --gid appgroup --no-create-home --shell /bin/false appuser

WORKDIR /app

# Bring in pre-built dependencies (no pip, no build tools in this layer)
COPY --from=builder /opt/venv /opt/venv

# Copy only the application — .env is excluded by .dockerignore
COPY pbi_mapping.py .

RUN chown -R appuser:appgroup /app

USER appuser

ENV PATH="/opt/venv/bin:$PATH" \
    # Prevents .pyc files being written to disk
    PYTHONDONTWRITEBYTECODE=1 \
    # Forces stdout/stderr to be unbuffered (important for container log drivers)
    PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "pbi_mapping.py"]
