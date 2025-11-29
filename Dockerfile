### Builder Stage

FROM python:3.11-slim AS builder

ENV POETRY_VERSION=2.2.1
ENV PYTHONUNBUFFERED=1

# Install build deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libssl-dev \
    libffi-dev \
    libpython3-dev \
    curl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN curl -sSL https://install.python-poetry.org | python3 -
ENV PATH="/root/.local/bin:$PATH"

WORKDIR /app

# Copy dependency files
COPY pyproject.toml poetry.lock* ./

# Install deps WITHOUT virtualenv (system site-packages)
RUN poetry config virtualenvs.create false \
    && poetry install --no-interaction --no-ansi --no-root

# Copy application source
COPY . .

### Prod Stage

FROM gcr.io/distroless/python3-debian12

WORKDIR /app

# Copy python libs + app from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /app /app

# Env variables
ENV PYTHONUNBUFFERED=1
ENV PORT=8000

EXPOSE 8000

# Start the FastAPI app (point out to the interpreter in the container)
ENV PYTHONPATH=/usr/local/lib/python3.11/site-packages
CMD ["-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
