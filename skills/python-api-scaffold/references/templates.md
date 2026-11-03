# テンプレートを直す・動かす先を足す

- [書式](#書式)
- [ツールを足す](#ツールを足す)
- [動かす先を足す(例: Cloud Run)](#動かす先を足す例-cloud-run)
- [直したあとの検証](#直したあとの検証)

## 書式

プレースホルダー、条件ブロック、パスの書き換え(`dot-`、`__package__`、`.ja.md` / `.en.md`、`.tmpl`)の決まりは `scripts/render.py` の冒頭にある。正本はそこだけにする。

守ること:

- **テンプレートに版の数字を書かない。** ツールの版は必ずプレースホルダーにする。例外は、ツールの版ではない数字(`dependabot.yml` の `version: 2`、生成するプロジェクト自身の最初の版)だけ。
- GitHub Actions の式は `${{ expr }}` のように空白を入れて書く。空白の無い `{{NAME}}` はプレースホルダーとして扱われる。
- 埋まらないプレースホルダーや閉じていない条件ブロックがあると、`render.py` は何も書かずに失敗する。

## ツールを足す

1. `scripts/resolve_versions.py` の該当する表に足す。
   - PyPI のパッケージ: `PYPI_PACKAGES`。値に `PYPI_<名前を大文字にして記号を _ にしたもの>` が自動で作られる
   - GitHub のリリースから版を取るツール: `GITHUB_TOOLS`。イメージがあれば `image` にレジストリのパスを書く
   - コミットの SHA で固定する action や pre-commit のリポジトリ: `PINNED_REPOS`
2. PyPI 以外は `scripts/render.py` の `build_values` に値を足す。action は `uses(...)` で `<repo>@<sha> # <tag>` の形にする。
3. テンプレートでプレースホルダーを使う。
4. Dependabot が更新できない場所(`mise.toml` など)に置いたなら、生成物の `.agents/coding-rules/versions.*.md` に手で上げる旨を書く。

## 動かす先を足す(例: Cloud Run)

「ただのコンテナ」(`container`)のイメージは、`PORT` を読むので Cloud Run でもそのまま動く。Cloud Run 専用の値を足すのは、デプロイの手順だけになる。

1. `scripts/render.py` の `TARGETS` に `cloudrun` を足す。GCP の資格情報を使うなら、`aws` と同じように `gcp` の flag を足す。
2. `templates/Dockerfile` の `runtime` の段に、違いがあるときだけ `{{#if cloudrun}}` のブロックを足す。
3. `templates/dot-github/workflows/deploy.yml` に、認証、イメージの push、デプロイの手順を `{{#if cloudrun}}` で足す。使う action は「ツールを足す」の手順で SHA 固定にする。
4. `templates/README.ja.md` と `README.en.md` の「動かす先」に、必要なリポジトリの変数を足す。
5. `pyproject.toml` の import-linter の契約(クラウドの SDK は `adapters` だけ)に、その SDK のトップレベルのパッケージ名を足す。名前空間パッケージ(`google`)は他のライブラリも使うので、足すかどうかを利用者に確かめる。
6. SKILL.md の Step 1 の表と `argument-hint` に `cloudrun` を足す。

## 直したあとの検証

テンプレートやスクリプトを直したら、少なくとも 2 つの動かす先で生成して通す。

```bash
python3 scripts/resolve_versions.py --output /tmp/v.json
for t in lambda container; do
  d=$(mktemp -d)
  python3 scripts/render.py --versions /tmp/v.json --dest "$d" --package demo_api --target "$t"
  (cd "$d" && git init -q && uv lock && make setup && make gen && make check && make image-check)
done
```

`ecs` だけに関わる変更なら、`ecs` でも生成する。生成物に `{{` が残っていないこと、`deploy.yml` が YAML として読めることも確かめる。
