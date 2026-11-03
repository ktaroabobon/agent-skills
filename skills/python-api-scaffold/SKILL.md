---
name: python-api-scaffold
description: 空のリポジトリに、スキーマを先に書き、層を検査し、コンテナで動かす Python(FastAPI)の Web API の土台を一度に作る。Makefile を唯一の入口にし、4 層の構成を import-linter で検査し、openapi.yaml から datamodel-code-generator で HTTP の入口を生成し、dev と runtime の 2 段の Dockerfile、GitHub Actions、Dependabot、AGENTS.md を正本にしたエージェントの設定まで置く。動かす先は Lambda(Lambda Web Adapter)・ECS・ただのコンテナから選ぶ。ツールの版は生成のたびに最新の安定版を調べて固定する。「Python の API の土台を作って」「FastAPI の新規リポジトリを立ち上げて」「スキーマ先行の Web API を作りたい」「Lambda で動く Python の API を作って」「API のリポジトリをゼロから組んで」時に使用。既存のリポジトリへの追加、Python 以外の言語、OpenAPI の監査(openapi-rfc-compliance)には使わない。
argument-hint: "[dest] [--package name] [--target lambda|ecs|container] [--python X.Y] [--lang ja|en] [--coderabbit]"
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/resolve_versions.py *), Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/render.py *)
hooks:
  PreToolUse:
    - matcher: "Write|Edit|MultiEdit"
      hooks:
        - type: command
          command: "bash ${CLAUDE_SKILL_DIR}/hooks/protect-generated.sh"
          timeout: 10
license: MIT
---

# python-api-scaffold

空のリポジトリに、Python の Web API の土台を一式作る。**核となる原則: 生成した直後に `make check` と `make image-check` が通る状態で渡す。** 通らない土台は、使い始めた人が最初に直す羽目になる。版を最新にすることも、通る状態を保つ範囲で行う。

設計上の判断:

- **版の数字をスキルに書かない。** 生成のたびに `scripts/resolve_versions.py` が最新の安定版を調べ、テンプレートのプレースホルダーを埋める。スキルに書いた数字は、書いた翌月から古くなる。生成した後の更新は Dependabot に任せる。
- **テンプレートは `templates/` に置き、`scripts/render.py` だけが展開する。** モデルがファイルを 1 つずつ書くと、版や名前の書き間違いが混ざる。ドットファイルは `dot-` で始まる名前で置き、このリポジトリ自身に効かないようにしている。
- **動かす先ごとの差分は、`Dockerfile` の `runtime` の段と `.github/workflows/deploy.yml` に閉じ込める。** アプリは `PORT`(既定 8080)で待ち受ける。「ただのコンテナ」のイメージは、そのまま Cloud Run でも動く。
- **生成物の手編集を hook で止める。** `make check` が生成物で失敗したとき、生成物を直して通すのが最も起きやすい誤りである。`hooks/protect-generated.sh` が `entrypoints/http/generated/` への Write / Edit を `exit 2` で止める。Claude Code でだけ効き、Codex では本文の指示として守る。
- **クラウドのリソースは作らない。** ECR、IAM ロール、関数、サービスは土台の外で用意する。`deploy.yml` は手動実行だけにし、必要な変数を README に書く。

## 前提

`git`、`python3`、`uv`(`uvx` を含む)、`docker`(buildx が使え、amd64 のイメージを動かせること)、`curl` が要る。`gh` があれば GitHub API を認証付きで呼ぶ。無ければ 1 時間に 60 回までになる。`mise` は無くても動く。

## Step 1: 選択肢を決める

引数と会話から拾い、足りないものだけを 1 回でまとめて聞く。

| 項目 | 既定 | 備考 |
|------|------|------|
| 書き出し先 | cwd | `.git` と `LICENSE` 以外のファイルがあれば止める(Step 2) |
| パッケージ名 | 聞く | 小文字で始まり、小文字・数字・`_` だけ |
| 動かす先 | 聞く | `lambda` / `ecs` / `container`。Cloud Run は `container` を使う |
| Python | 最新の安定版 | `--python X.Y` か `X.Y.Z` |
| 文書の言語 | `ja` | `ja` / `en`。README、AGENTS.md、`.agents/coding-rules/` に適用する。コードとコメントは英語 |
| CodeRabbit | 置かない | 置くと `base_branches: [".*"]` で main 以外に向けた PR もレビューする |

## Step 2: 書き出し先が空か確かめる

`.git` と `LICENSE` 以外のファイルが 1 つでもあれば、**何も書かずに止める**。既存のリポジトリに重ねると、利用者のファイルを上書きする。止めたときは、見つかったファイルと「空のディレクトリか新しいリポジトリで実行する」ことを伝える。`render.py` も同じ検査をする。

## Step 3: 最新版を調べる

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/resolve_versions.py --output <scratch>/versions.json [--python X.Y]
```

`<scratch>` は書き出し先の外の一時ディレクトリにする。JSON は生成物に含めない。調べる先は次のとおり。プレリリースは除く。

| 対象 | 調べる先 |
|------|---------|
| Python | endoflife.date と Docker Hub(`X.Y.Z-slim-<codename>` のダイジェスト) |
| Python のパッケージ | PyPI の JSON API |
| uv、mise、Lambda Web Adapter、各 action、pre-commit-hooks | GitHub の releases API。action と pre-commit-hooks はタグからコミットの SHA を引く |
| uv と Lambda Web Adapter のイメージ | GHCR と ECR Public の manifest(ダイジェスト) |
| runner | actions/runner-images の README(`ubuntu-latest` が指す版) |
| datamodel-codegen の preset | `uvx` で `--help` を読み、Python の系列に合う最新の `standard-pyXY-<日付>` |

`--list-tools` で、下げられるツールの名前が出る。

## Step 4: 展開して検証する

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/render.py --versions <scratch>/versions.json --dest <dest> \
  --package <name> --target <target> [--lang ja|en] [--coderabbit]
cd <dest>
git init            # まだリポジトリでなければ
uv lock
make setup
make gen
make check
make image-check
```

`make gen` が `entrypoints/http/generated/` と、`entrypoints/http/services/__init__.py` を書く。`services/health.py` はテンプレートにあるので、生成は雛形を書かない。

## Step 5: 失敗したら、原因のツールだけを 1 つ前の版に下げる

出力から原因のツールを 1 つに絞る。推測で複数を同時に下げない。どれを下げたかが分からなくなる。

| 失敗した場所 | 原因として見るツール |
|-------------|-------------------|
| `uv lock` / `uv sync` が解決できない | 名前が出たパッケージ |
| `make gen` / `make gen-check` | `datamodel-code-generator` |
| `ruff` / `mypy` / `lint-imports` / `pytest` が内部エラーで止まる | そのツール |
| 生成したコードに mypy が型の誤りを出す | `datamodel-code-generator`(生成物は直さない) |
| `docker build` が `FROM` や `COPY --from` で失敗する | そのイメージの元(`python` / `uv` / `lambda-web-adapter`) |
| `/healthz` が応答しない | ログを読む。アプリの起動で落ちていれば `uvicorn` か `fastapi` |

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/resolve_versions.py --input <scratch>/versions.json \
  --output <scratch>/versions.json --downgrade <tool> --reason "<何が起きたかを 1 文で>"
python3 ${CLAUDE_SKILL_DIR}/scripts/render.py ... --force   # Step 4 と同じ引数に --force を足す
```

続けて Step 4 の `uv lock` から再実行する。`--reason` は生成したリポジトリの README の「版を下げたツール」に 1 行で残る。

- 下げるのは合わせて 3 回までにする。それでも通らなければ止めて、失敗の出力と下げた履歴を報告する。
- パッケージが新しい Python に未対応で wheel が無いときは、パッケージを下げても直らない。`--python` で 1 つ前の系列を指定して Step 3 からやり直し、理由を報告に書く。
- 生成物(`entrypoints/http/generated/`)は手で直さない。hook が止める。

## Step 6: 報告する

成果物の説明を先に書き、作業の経緯は後に回す。

- 書き出し先と選んだ選択肢
- 使った主な版(Python、FastAPI、pydantic、datamodel-code-generator、uv、Lambda Web Adapter)と、調べた日時(JSON の `resolved_at`)
- 下げたツールと理由。無ければ「無し」
- 実行した検証と結果(`make check`、`make image-check`)
- やらなかったこと: commit と push、`deploy.yml` の実行、クラウドのリソースの作成

生成したファイルは commit しない。commit するかは利用者が決める。

## 生成物の構成

```text
Makefile                    唯一の入口(setup / run / gen / gen-check / lint / typecheck / test / check / image-dev / image / image-check)
mise.toml, .python-version  uv の版と Python の系列
pyproject.toml              依存(== で固定)、ruff、mypy、pytest、import-linter の契約、datamodel-codegen の設定
openapi.yaml                GET /healthz だけ
src/<package>/
  domain/ application/ adapters/ entrypoints/   4 層
  entrypoints/http/generated/                   生成物
  entrypoints/http/services/health.py           生成された Protocol の実装
  main.py                                       組み立ての場所(層の外)
  __main__.py                                   PORT を読んで uvicorn を起動する
tests/test_healthz.py
scripts/check_python_version.py                 Python の系列のずれを検出する
scripts/image_check.sh                          runtime を起動して /healthz を待つ
Dockerfile                  dev と runtime。runtime は amd64
.github/workflows/ci.yml    check と image の 2 ジョブ
.github/workflows/deploy.yml  動かす先ごとの手動デプロイ
.github/dependabot.yml      uv / pre-commit / github-actions / docker(python はパッチだけ)
.pre-commit-config.yaml     ruff と mypy は uv の環境から実行する
AGENTS.md, CLAUDE.md        AGENTS.md が正本。CLAUDE.md は @AGENTS.md だけ
.agents/coding-rules/       規約。.claude/rules はここへのシンボリックリンク
.coderabbit.yaml            選んだときだけ
```

テンプレートを直すときや、動かす先を足すときは [references/templates.md](references/templates.md) を読む。
