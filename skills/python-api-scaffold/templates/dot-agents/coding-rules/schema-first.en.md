# Schema first

`openapi.yaml` is the source of the API. The code does not define the API.

## What is generated and what you write

| Path | Written by |
|------|-----------|
| `openapi.yaml` | you |
| `src/{{PACKAGE}}/entrypoints/http/generated/` | `make gen`, which overwrites all of it every time. Do not edit |
| `src/{{PACKAGE}}/entrypoints/http/services/` | you. Generation writes a missing module once, with stubs |
| `src/{{PACKAGE}}/main.py` | you. It passes the service implementations to `create_app` |

Generation uses the FastAPI server generation of datamodel-code-generator (`--generate-server fastapi`), configured under `[tool.datamodel-codegen]` in `pyproject.toml`.

## Adding or changing the API

1. Change `openapi.yaml`. Give every operation an `operationId` and `tags`; the first tag decides the router and service group.
2. Run `make gen`.
3. Update the classes in `services/` to satisfy the Protocols in `generated/services.py`. A new tag gets a module with stubs.
4. Pass a new service to `create_app` in `main.py`.
5. Run `make check`. mypy reports an implementation that does not match its Protocol.

## Notes

- Commit the generated code. `make gen-check` fails in CI when it is not up to date with `openapi.yaml`.
- Removing a tag leaves its router module in `generated/`. `make gen-check` reports it as an extra file; delete it by hand.
- A service method returns the model of the success response, or an `HTTPResult` for another status code.
