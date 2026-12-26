# The judge worker: docker build judge
# The worker runs on Debian's own Python, the one players' programs get too. Its code and packages
# are in /app, which the sandbox doesn't mount: only /usr is visible in there.
FROM debian:bookworm-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.13 /uv /usr/local/bin/uv
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 g++ bubblewrap util-linux \
 && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --python /usr/bin/python3
COPY worker worker
# Not root: the limit on processes (RLIMIT_NPROC) doesn't apply to root.
RUN useradd --system --uid 1000 judge
USER judge
CMD ["/app/.venv/bin/python", "-m", "worker"]
