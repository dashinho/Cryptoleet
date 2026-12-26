# The Django backend, one image for every process: docker build backend
FROM python:3.13-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH=/app/.venv/bin:$PATH
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
# The generator writes the problem bank. A new Docker volume takes over this folder's owner; 1000 is
# also the owner in volumes made by earlier versions.
RUN useradd --system --uid 1000 app && mkdir /bank && chown app /bank
USER app
CMD ["sh", "start-api.sh"]
