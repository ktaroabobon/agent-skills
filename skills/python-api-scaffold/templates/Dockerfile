# Targets:
#   dev      the source is mounted at /app/src and reloaded on change (make image-dev)
#   runtime  the image that runs in production (make image, linux/amd64)
# Only the runtime stage differs between deployment targets ({{TARGET}} here).

FROM {{UV_IMAGE}} AS uv
{{#if lambda}}
FROM {{LWA_IMAGE}} AS lwa
{{/if}}

FROM {{PYTHON_IMAGE}} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
COPY --from=uv /uv /uvx /bin/
WORKDIR /app

FROM base AS dev
COPY pyproject.toml uv.lock .python-version README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app/src \
    PORT=8080 \
    RELOAD=1
EXPOSE 8080
CMD ["python", "-m", "{{PACKAGE}}"]

FROM base AS build
ENV UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock .python-version README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

FROM {{PYTHON_IMAGE}} AS runtime
{{#if lambda}}
# Lambda Web Adapter runs as an extension and forwards Lambda events to the HTTP server on $PORT.
COPY --from=lwa /lambda-adapter /opt/extensions/lambda-adapter
ENV AWS_LWA_READINESS_CHECK_PATH=/healthz
{{/if}}
RUN useradd --system --no-create-home --uid 10001 app
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "{{PACKAGE}}"]
