# Layers

`src/{{PACKAGE}}/` has four layers. Dependencies point inward only.

```text
entrypoints | adapters  ->  application  ->  domain
```

| Layer | Holds | May import |
|-------|-------|-----------|
| `domain` | Entities, value objects, rules | nothing |
| `application` | Use cases and the ports (`typing.Protocol`) they need | `domain` |
| `adapters` | Implementations of the ports (databases, queues, cloud SDKs) | `application`, `domain` |
| `entrypoints` | How the outside calls in (HTTP, jobs) | `application`, `domain` |

`entrypoints` and `adapters` do not import each other. Only `src/{{PACKAGE}}/main.py`, the composition root outside the layers, wires them together.

## External packages

| Package | May be imported by |
|---------|-------------------|
| Web framework (`fastapi`, `starlette`, `uvicorn`) | `entrypoints` |
| Cloud SDKs (`boto3`, `botocore`) | `adapters` |
| Validation library (`pydantic`) | `entrypoints`, `adapters` |

`domain` and `application` use the standard library only; use `dataclasses` for data types.

## Checks

`make lint` runs import-linter, which enforces both tables. The contracts are under `[tool.importlinter]` in `pyproject.toml`. When you add another cloud SDK or web framework, add it to the contracts' `forbidden_modules` too.

## Using a new external system

1. Define a port as a `Protocol` in `application`.
2. Implement the port in `adapters`.
3. Build the implementation in `main.py` and pass it to the use case.
4. Pass the use case to the class in `entrypoints/http/services/`.
