FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv
WORKDIR /app

# The libraries, at the versions in uv.lock.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"

# The code, then the embedding model, downloaded once, here, at build time.
COPY fetch_model.py ingest.py app.py ./
RUN python fetch_model.py

# The six documents.
COPY docs docs

ARG VERSION=0.1
ENV VERSION=$VERSION

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
