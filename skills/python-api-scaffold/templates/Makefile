# The single entry point for development, CI and deployment.
.DEFAULT_GOAL := help
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c

PACKAGE := {{PACKAGE}}
IMAGE ?= {{PROJECT_NAME}}
TAG ?= $(shell git rev-parse --short HEAD 2>/dev/null || echo local)
PLATFORM ?= linux/amd64
PORT ?= 8080

# Every uv command runs against the committed lock file; run `uv lock` yourself to change it.
export UV_LOCKED := 1

.PHONY: help setup run gen gen-check lint typecheck test check image-dev image image-check

help: ## Show the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

setup: ## Install the pinned tools and dependencies, and the git hooks
	@if command -v mise >/dev/null; then mise install; else echo "mise not found: install uv {{UV_VERSION}} yourself"; fi
	uv sync
	uv run pre-commit install

run: ## Run the API locally with hot reload
	HOST=127.0.0.1 PORT=$(PORT) RELOAD=1 uv run python -m $(PACKAGE)

gen: ## Generate the HTTP entrypoint from openapi.yaml
	uv run datamodel-codegen

gen-check: ## Fail when the generated code is not up to date with openapi.yaml
	uv run datamodel-codegen --check

lint: ## ruff, import-linter, and the Python version check
	uv run ruff check .
	uv run ruff format --check .
	uv run lint-imports
	uv run python scripts/check_python_version.py

typecheck: ## mypy (strict)
	uv run mypy

test: ## pytest
	uv run pytest

check: gen-check lint typecheck test ## Everything CI runs on the code

image-dev: ## Build the dev image and run it with the source mounted (hot reload)
	docker build --target dev -t $(IMAGE):dev .
	docker run --rm -it -p $(PORT):8080 -v "$(CURDIR)/src:/app/src" $(IMAGE):dev

image: ## Build the runtime image for $(PLATFORM)
	docker build --platform $(PLATFORM) --target runtime -t $(IMAGE):$(TAG) .

image-check: image ## Start the runtime image and wait for GET /healthz
	bash scripts/image_check.sh $(IMAGE):$(TAG) $(PLATFORM)
