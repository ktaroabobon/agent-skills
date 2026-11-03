# 層の構成

`src/{{PACKAGE}}/` は 4 つの層に分ける。依存は外側から内側へだけ向ける。

```text
entrypoints | adapters  ->  application  ->  domain
```

| 層 | 置くもの | import してよい層 |
|----|---------|------------------|
| `domain` | エンティティ、値オブジェクト、規則 | なし |
| `application` | ユースケースと、ユースケースが使うポート(`typing.Protocol`) | `domain` |
| `adapters` | ポートの実装(DB、キュー、クラウドの SDK) | `application`、`domain` |
| `entrypoints` | 外からの呼び出し口(HTTP、ジョブ) | `application`、`domain` |

`entrypoints` と `adapters` は互いに import しない。両方をつなぐのは、層の外にある `src/{{PACKAGE}}/main.py`(組み立ての場所)だけにする。

## 外部パッケージ

| パッケージ | import してよい層 |
|-----------|------------------|
| Web フレームワーク(`fastapi`、`starlette`、`uvicorn`) | `entrypoints` |
| クラウドの SDK(`boto3`、`botocore`) | `adapters` |
| 検証ライブラリ(`pydantic`) | `entrypoints`、`adapters` |

`domain` と `application` は標準ライブラリだけで書く。データの型には `dataclasses` を使う。

## 検査

`make lint` が import-linter で上の 2 つの表を検査する。契約は `pyproject.toml` の `[tool.importlinter]` にある。新しいクラウドの SDK や Web フレームワークを足したら、契約の `forbidden_modules` にも足す。

## 新しい外部の仕組みを使うとき

1. `application` にポートを `Protocol` で定義する。
2. `adapters` にポートの実装を置く。
3. `main.py` で実装を作り、ユースケースに渡す。
4. ユースケースを `entrypoints/http/services/` のクラスに渡す。
