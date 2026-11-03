"""Fail when the Python minor version differs between the files that pin it.

`.python-version` holds the minor version, the unit of a planned upgrade. The Dockerfile pins the
exact patch release, which Dependabot updates; every other place must agree on the minor version.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    expected = (ROOT / ".python-version").read_text().strip()
    if not re.fullmatch(r"\d+\.\d+", expected):
        print(f".python-version must hold a minor version such as X.Y, got {expected!r}")
        return 1

    found: dict[str, str] = {}
    dockerfile = (ROOT / "Dockerfile").read_text()
    images = re.findall(r"^FROM\s+python:(\d+\.\d+)\.\d+\S*", dockerfile, re.M)
    if not images:
        print("Dockerfile: no `FROM python:X.Y.Z-...` line")
        return 1
    for i, minor in enumerate(images):
        found[f"Dockerfile FROM python #{i + 1}"] = minor

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    requires = pyproject["project"]["requires-python"]
    m = re.fullmatch(r"==(\d+\.\d+)\.\*", requires)
    found["pyproject requires-python"] = m.group(1) if m else requires
    target = pyproject["tool"]["ruff"]["target-version"]
    found["pyproject tool.ruff.target-version"] = f"{target[2]}.{target[3:]}"
    found["pyproject tool.mypy.python_version"] = pyproject["tool"]["mypy"]["python_version"]
    preset = pyproject["tool"]["datamodel-codegen"]["preset"]
    m = re.search(r"-py(\d)(\d+)-", preset)
    found["pyproject tool.datamodel-codegen.preset"] = f"{m.group(1)}.{m.group(2)}" if m else preset

    mismatched = {k: v for k, v in found.items() if v != expected}
    for where, value in mismatched.items():
        print(f"{where}: {value} (expected {expected} from .python-version)")
    return 1 if mismatched else 0


if __name__ == "__main__":
    sys.exit(main())
