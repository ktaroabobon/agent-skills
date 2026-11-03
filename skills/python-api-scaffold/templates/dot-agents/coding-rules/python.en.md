# Python code

- Annotate everything. `make typecheck` runs mypy in strict mode.
- Avoid `Any` and `# type: ignore`; when you need one, say why in a comment.
- Leave formatting and linting to ruff. `make lint` and pre-commit run it with the same settings.
- Read settings from environment variables, in `main.py` and `__main__.py` only; keep `os.environ` out of the layers.
- The listening port comes from `PORT` (default 8080). Do not hard-code a port.
- Translate exceptions at layer boundaries. SDK exceptions from `adapters` do not reach `application`.
