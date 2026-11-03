# 依存とツールの版

## 決まり

- 版は正確に固定する。`latest`、範囲指定、浮動するタグを使わない。
- 固定した版は Dependabot が上げる。対象は uv、pre-commit、GitHub Actions、Docker の 4 つである。
- GitHub Actions はコミットの SHA で固定し、末尾のコメントに版を書く。
- `mise.toml` の uv と CI の mise 本体の版は Dependabot の対象外である。`Dockerfile` の uv のイメージが上がったら、`mise.toml` も同じ版に上げる。

## Python の版

`.python-version` は系列(X.Y)を持つ。`Dockerfile` はパッチまで固定し、パッチの更新だけを Dependabot に任せる。系列を上げるのは計画した作業にする。

系列を上げるときは、次をまとめて同じ変更で直す。`scripts/check_python_version.py`(`make lint` から実行)が、系列のずれを検出する。

| ファイル | 直すところ |
|---------|-----------|
| `.python-version` | 系列 |
| `Dockerfile` | `FROM python:...` の 2 か所(タグとダイジェスト) |
| `pyproject.toml` | `requires-python`、`tool.ruff.target-version`、`tool.mypy.python_version`、`tool.datamodel-codegen.preset` |

直したら `uv lock`、`make gen`、`make check`、`make image-check` を実行する。

## 版を下げたとき

ある版で動かず 1 つ前の版に下げたときは、`README.md` の「版を下げたツール」に、ツール、版、理由を 1 行で書く。
