FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache && mkdir static && chown 10001:10001 static
COPY manage.py ./
COPY accounts accounts
COPY connections connections
COPY developers developers
COPY contacts contacts
COPY templates templates
COPY messaging messaging
COPY jobs jobs
COPY wadakiya wadakiya
USER 10001:10001
