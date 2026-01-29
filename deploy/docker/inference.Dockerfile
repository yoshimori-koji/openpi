# Dockerfile for openpi inference server
# Note: Checkpoint should be mounted as a volume or GCS bucket

FROM nvidia/cuda:12.2.2-cudnn8-runtime-ubuntu22.04@sha256:2d913b09e6be8387e1a10976933642c73c840c0b735f0bf3c28d97fc9bc422e0
COPY --from=ghcr.io/astral-sh/uv:0.5.1 /uv /uvx /bin/

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    git-lfs \
    linux-headers-generic \
    build-essential \
    clang \
    curl \
    iproute2 \
    && rm -rf /var/lib/apt/lists/*

# Copy from the cache instead of linking since it's a mounted volume
ENV UV_LINK_MODE=copy

# Write the virtual environment outside of the project directory
ENV UV_PROJECT_ENVIRONMENT=/.venv
ENV PATH="$UV_PROJECT_ENVIRONMENT/bin:$PATH"

# Copy project files
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY packages/openpi-client/pyproject.toml packages/openpi-client/pyproject.toml
COPY packages/openpi-client/src packages/openpi-client/src

# Install Python dependencies
RUN uv venv --python 3.11.9 $UV_PROJECT_ENVIRONMENT && \
    GIT_LFS_SKIP_SMUDGE=1 uv sync --frozen --no-install-project --no-dev

# Copy application code
COPY src ./src
COPY scripts ./scripts
COPY third_party ./third_party
# NOTE: Checkpoints are NOT included in the image - they must be mounted as volumes

# Install the project
RUN uv pip install .

# Set default environment variables
ENV OPENPI_DATA_HOME=/openpi_assets
ENV IS_DOCKER=true
ENV SERVER_ARGS="policy:checkpoint --policy.config=piper_1016_pi0 --policy.dir=/app/checkpoints/piper_1016_pi0/99999"

# Expose the WebSocket port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/healthz || exit 1

# Run the inference server
# Note: Using shell wrapper to properly expand environment variables
CMD /bin/bash -c 'uv run scripts/serve_policy.py $SERVER_ARGS'
