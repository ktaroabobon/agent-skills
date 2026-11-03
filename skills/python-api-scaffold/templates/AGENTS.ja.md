# AGENTS.md

この文書は、このリポジトリで作業するエージェントへの指示の正本である。`CLAUDE.md` はこの文書を取り込むだけにする。

{{PROJECT_NAME}} は、`openapi.yaml` を先に書き、そこから HTTP の入口を生成する Web API である。動かす先は {{TARGET}} とする。

## コマンド

すべて `make` から実行する。ツールを直接呼ばない。

| コマンド | 内容 |
|---------|------|
| `make setup` | 固定した版のツールと依存を入れ、pre-commit を設定する |
| `make run` | 手元でホットリロードつきで起動する(`PORT`、既定 8080) |
| `make gen` | `openapi.yaml` から `entrypoints/http/generated/` を生成する |
| `make check` | gen-check、lint、typecheck、test をまとめて実行する。CI の `check` ジョブと同じ |
| `make image-check` | `runtime` のイメージを amd64 でビルドして起動し、`/healthz` の応答を確かめる。CI の `image` ジョブと同じ |
| `make image-dev` | `dev` のイメージを、ソースをマウントしてホットリロードつきで起動する |

## 完了の条件

- コードを変えたら `make check` を通す。
- `Dockerfile`、依存、起動の仕方を変えたら `make image-check` も通す。
- 挙動やコマンドを変えたら、この文書と `.agents/coding-rules/` を同じ変更で直す。

## いつ何を読むか

| 作業 | 読むもの |
|------|---------|
| 新しいモジュールやクラスを置く。import を足す | [.agents/coding-rules/architecture.md](.agents/coding-rules/architecture.md) |
| API を足す・変える | [.agents/coding-rules/schema-first.md](.agents/coding-rules/schema-first.md) |
| Python のコードを書く | [.agents/coding-rules/python.md](.agents/coding-rules/python.md) |
| テストを書く | [.agents/coding-rules/testing.md](.agents/coding-rules/testing.md) |
| 依存やツール、Python の版を上げる | [.agents/coding-rules/versions.md](.agents/coding-rules/versions.md) |

## してはいけないこと

- `src/{{PACKAGE}}/entrypoints/http/generated/` を手で編集しない。`openapi.yaml` を直して `make gen` を実行する。
- import-linter の契約(`pyproject.toml` の `[tool.importlinter]`)を、違反を通すために緩めない。
- ツールの版に `latest` や範囲指定を使わない。正確な版で固定する。
