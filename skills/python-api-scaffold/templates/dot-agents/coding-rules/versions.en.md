# Versions of dependencies and tools

## Rules

- Pin exact versions. No `latest`, ranges or floating tags.
- Dependabot raises the pins for uv, pre-commit, GitHub Actions and Docker.
- GitHub Actions are pinned by commit SHA, with the version in a trailing comment.
- Dependabot does not update uv in `mise.toml` or the mise version in CI. When Dependabot raises the uv image in the `Dockerfile`, raise `mise.toml` to the same version.

## Python

`.python-version` holds the minor version (X.Y). The `Dockerfile` pins the patch release, and Dependabot only updates patches. Moving to a new minor version is planned work.

When you do, change all of the following in one change; `scripts/check_python_version.py` (run by `make lint`) reports any mismatch.

| File | What |
|------|------|
| `.python-version` | the minor version |
| `Dockerfile` | both `FROM python:...` lines (tag and digest) |
| `pyproject.toml` | `requires-python`, `tool.ruff.target-version`, `tool.mypy.python_version`, `tool.datamodel-codegen.preset` |

Then run `uv lock`, `make gen`, `make check` and `make image-check`.

## When a version is rolled back

When a tool does not work at a version and you go back to the previous one, add one line to "Rolled-back versions" in `README.md` with the tool, the versions and the reason.
