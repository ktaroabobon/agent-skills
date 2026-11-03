# {{PROJECT_NAME}}

`openapi.yaml` から HTTP の入口を生成する Web API である。FastAPI で動き、コンテナとして {{TARGET}} に置く。

## 使い方

```bash
make setup        # ツールと依存を入れる(mise と uv が要る)
make run          # http://127.0.0.1:8080/healthz
make check        # 生成物の検査、lint、型検査、テスト
make image-check  # runtime のイメージを amd64 でビルドし、/healthz の応答を確かめる
```

ターゲットの一覧は `make help` で表示される。

## 構成

```text
openapi.yaml                       API の正本
src/{{PACKAGE}}/
  domain/                          エンティティと規則
  application/                     ユースケースとポート
  adapters/                        ポートの実装(DB、クラウドの SDK)
  entrypoints/http/generated/      openapi.yaml から生成する(編集しない)
  entrypoints/http/services/       生成された Protocol の実装
  main.py                          全体を組み立てる
Dockerfile                         dev と runtime の 2 つのターゲット
```

層の決まりは [.agents/coding-rules/architecture.md](.agents/coding-rules/architecture.md) にある。API の足し方は [.agents/coding-rules/schema-first.md](.agents/coding-rules/schema-first.md) にある。エージェント向けの指示は [AGENTS.md](AGENTS.md) にある。

## 動かす先

アプリは環境変数 `PORT`(既定 8080)で待ち受ける。動かす先による違いは、`Dockerfile` の `runtime` の段と `.github/workflows/deploy.yml` だけにある。
{{#if lambda}}

Lambda では、`runtime` の段に Lambda Web Adapter を拡張機能として入れる。Lambda Web Adapter が Lambda のイベントを HTTP に変換し、`/healthz` で起動の完了を確かめる。
{{/if}}

`deploy.yml` は手動でだけ実行される。
{{#if aws}}

実行の前に、リポジトリの変数を設定する。

| 変数 | 内容 |
|------|------|
| `AWS_ROLE_ARN` | GitHub の OIDC で引き受ける IAM ロール |
| `AWS_REGION` | リージョン |
| `ECR_REPOSITORY_URI` | イメージを置く ECR のリポジトリ |
{{#if lambda}}
| `LAMBDA_FUNCTION_NAME` | 更新する関数 |
{{/if}}
{{#if ecs}}
| `ECS_CLUSTER` / `ECS_SERVICE` | 更新するクラスターとサービス |
| `ECS_CONTAINER_NAME` | タスク定義の中で、イメージを差し替えるコンテナ |
{{/if}}

IAM ロール、ECR のリポジトリ、{{#if lambda}}関数{{/if}}{{#if ecs}}クラスターとサービス{{/if}}は、このリポジトリの外で作る。
{{/if}}
{{#if container}}

イメージは GitHub Container Registry(`ghcr.io/<owner>/<repo>`)に置く。どのコンテナの実行環境でも、`PORT` を渡せばそのまま動く。
{{/if}}

## 版の方針

ツールと依存は、このリポジトリを作った時点({{RESOLVED_AT}})の最新の安定版で固定した。以後は Dependabot が上げる。Python の系列だけは計画して上げる。手順は [.agents/coding-rules/versions.md](.agents/coding-rules/versions.md) にある。

## 版を下げたツール

{{#if downgrades}}
{{DOWNGRADE_NOTES}}
{{else}}
まだ無い。
{{/if}}
