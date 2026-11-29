# One image for both services. The default command runs the voice agent (so LiveKit Cloud can
# host it as is); the web app runs the same image with the command `arzi-web` (see
# docker-compose.yml).
FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.10 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    ARZI_DATA_DIR=/data

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

# Run as an unprivileged user; /data (cached guide audio) must be writable by it.
RUN useradd --uid 10001 --home-dir /app --shell /usr/sbin/nologin appuser \
    && mkdir -p /data && chown -R appuser:appuser /data
USER appuser

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["arzi-agent", "start"]
