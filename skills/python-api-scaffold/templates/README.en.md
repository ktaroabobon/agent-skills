# {{PROJECT_NAME}}

A web API whose HTTP entrypoint is generated from `openapi.yaml`. It runs on FastAPI and ships as a container to {{TARGET}}.

## Usage

```bash
make setup        # install the tools and dependencies (needs mise and uv)
make run          # http://127.0.0.1:8080/healthz
make check        # generated-code check, lint, typecheck, tests
make image-check  # build the runtime image for amd64 and wait for /healthz
```

`make help` lists every target.

## Layout

```text
openapi.yaml                       the source of the API
src/{{PACKAGE}}/
  domain/                          entities and rules
  application/                     use cases and ports
  adapters/                        port implementations (databases, cloud SDKs)
  entrypoints/http/generated/      generated from openapi.yaml (do not edit)
  entrypoints/http/services/       implementations of the generated Protocols
  main.py                          composition root
Dockerfile                         two targets: dev and runtime
```

The layer rules are in [.agents/coding-rules/architecture.md](.agents/coding-rules/architecture.md), and how to add an operation is in [.agents/coding-rules/schema-first.md](.agents/coding-rules/schema-first.md). Instructions for agents are in [AGENTS.md](AGENTS.md).

## Deployment

The app listens on `PORT` (default 8080). Only the `runtime` stage of the `Dockerfile` and `.github/workflows/deploy.yml` depend on where it runs.
{{#if lambda}}

On Lambda, the `runtime` stage adds Lambda Web Adapter as an extension. It turns Lambda events into HTTP requests and waits for `/healthz` before the function takes traffic.
{{/if}}

`deploy.yml` runs only by hand.
{{#if aws}}

Set these repository variables first.

| Variable | Meaning |
|----------|---------|
| `AWS_ROLE_ARN` | IAM role assumed through GitHub OIDC |
| `AWS_REGION` | Region |
| `ECR_REPOSITORY_URI` | ECR repository for the image |
{{#if lambda}}
| `LAMBDA_FUNCTION_NAME` | Function to update |
{{/if}}
{{#if ecs}}
| `ECS_CLUSTER` / `ECS_SERVICE` | Cluster and service to update |
| `ECS_CONTAINER_NAME` | Container in the task definition whose image is replaced |
{{/if}}

The IAM role, the ECR repository and the {{#if lambda}}function{{/if}}{{#if ecs}}cluster and service{{/if}} are created outside this repository.
{{/if}}
{{#if container}}

The image goes to GitHub Container Registry (`ghcr.io/<owner>/<repo>`). Any container platform runs it as is, given `PORT`.
{{/if}}

## Versions

Tools and dependencies were pinned to their latest stable versions when this repository was created ({{RESOLVED_AT}}). Dependabot raises them from here; only the Python minor version is raised by plan. See [.agents/coding-rules/versions.md](.agents/coding-rules/versions.md).

## Rolled-back versions

{{#if downgrades}}
{{DOWNGRADE_NOTES}}
{{else}}
None yet.
{{/if}}
