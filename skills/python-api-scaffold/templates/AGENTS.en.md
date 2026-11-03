# AGENTS.md

This file is the source of truth for agents working in this repository. `CLAUDE.md` only imports it.

{{PROJECT_NAME}} is a schema-first web API: `openapi.yaml` comes first and the HTTP entrypoint is generated from it. It is deployed to {{TARGET}}.

## Commands

Run everything through `make`; do not call the tools directly.

| Command | What it does |
|---------|--------------|
| `make setup` | Install the pinned tools and dependencies, and the pre-commit hooks |
| `make run` | Run locally with hot reload (`PORT`, default 8080) |
| `make gen` | Generate `entrypoints/http/generated/` from `openapi.yaml` |
| `make check` | gen-check, lint, typecheck and test; the same as the CI `check` job |
| `make image-check` | Build the `runtime` image for amd64, start it and wait for `/healthz`; the same as the CI `image` job |
| `make image-dev` | Run the `dev` image with the source mounted and hot reload |

## Definition of done

- After a code change, `make check` passes.
- After a change to the `Dockerfile`, the dependencies or how the app starts, `make image-check` passes too.
- A change of behaviour or commands updates this file and `.agents/coding-rules/` in the same change.

## What to read when

| Task | Read |
|------|------|
| Adding a module or class, or an import | [.agents/coding-rules/architecture.md](.agents/coding-rules/architecture.md) |
| Adding or changing the API | [.agents/coding-rules/schema-first.md](.agents/coding-rules/schema-first.md) |
| Writing Python | [.agents/coding-rules/python.md](.agents/coding-rules/python.md) |
| Writing tests | [.agents/coding-rules/testing.md](.agents/coding-rules/testing.md) |
| Upgrading dependencies, tools or Python | [.agents/coding-rules/versions.md](.agents/coding-rules/versions.md) |

## Do not

- Edit `src/{{PACKAGE}}/entrypoints/http/generated/` by hand. Change `openapi.yaml` and run `make gen`.
- Loosen the import-linter contracts (`[tool.importlinter]` in `pyproject.toml`) to let a violation through.
- Use `latest` or version ranges for tools. Pin exact versions.
