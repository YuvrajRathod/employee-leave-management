
FROM python:3.12-slim

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

# Set working directory
WORKDIR /app

# Python environment configuration
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install locked dependencies
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source code
COPY src/ ./src/

# Create non-root user
RUN groupadd --system appuser && \
    useradd --system --gid appuser --create-home appuser && \
    chown -R appuser:appuser /app

USER appuser

# Remote MCP server configuration
ENV MCP_HOST=0.0.0.0 \
    MCP_PORT=8000

# Expose MCP server port
EXPOSE 8000

# Start remote MCP server
CMD ["/app/.venv/bin/python", "-m", "src.remote_server"]
