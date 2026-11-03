# Tests

- Tests live in `tests/` and run with `make test` (pytest).
- Test HTTP behaviour by calling `{{PACKAGE}}.main.app` through `fastapi.testclient.TestClient`, without starting a server.
- Use-case tests pass fakes for the ports; they never reach a cloud service or a database.
- For a new operation, test the success response and each failure response declared in `openapi.yaml`.
- `make image-check` checks that the image starts. Tests do not use Docker.
