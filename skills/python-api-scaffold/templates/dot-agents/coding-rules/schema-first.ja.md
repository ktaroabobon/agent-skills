# スキーマ先行

API の正本は `openapi.yaml` である。コードから API を決めない。

## 生成されるものと書くもの

| パス | 誰が書くか |
|------|-----------|
| `openapi.yaml` | 人が書く。 |
| `src/{{PACKAGE}}/entrypoints/http/generated/` | `make gen` が毎回すべて上書きする。<br>手で編集しない。 |
| `src/{{PACKAGE}}/entrypoints/http/services/` | 人が書く。<br>生成は、無いモジュールだけを雛形つきで 1 回書く。 |
| `src/{{PACKAGE}}/main.py` | 人が書く。<br>サービスの実装を `create_app` に渡す。 |

生成には datamodel-code-generator の FastAPI サーバー生成(`--generate-server fastapi`)を使う。設定は `pyproject.toml` の `[tool.datamodel-codegen]` にある。

## API を足す・変える手順

1. `openapi.yaml` を直す。操作には `operationId` と `tags` を付ける。最初のタグが、ルーターとサービスのまとまりを決める。
2. `make gen` を実行する。
3. `generated/services.py` の Protocol を満たすように、`services/` のクラスを直す。新しいタグには、雛形のモジュールが作られる。
4. 新しいサービスは `main.py` で `create_app` に渡す。
5. `make check` を実行する。Protocol と実装がずれていれば mypy が報告する。

## 注意

- 生成物はコミットする。`make gen-check` が、生成物が `openapi.yaml` と一致するかを CI で検査する。
- タグを消すと、そのルーターのモジュールが `generated/` に残る。`make gen-check` が余分なファイルとして報告するので、手で消す。
- サービスのメソッドは、成功の応答のモデルか、別の状態コードを返す `HTTPResult` を返す。
