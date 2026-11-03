# テスト

- テストは `tests/` に置き、`make test`(pytest)で実行する。
- HTTP の振る舞いは `fastapi.testclient.TestClient` で `{{PACKAGE}}.main.app` を呼んで確かめる。サーバーは起動しない。
- ユースケースのテストでは、ポートの実装に偽物(fake)を渡す。クラウドや DB に接続しない。
- API を足したら、成功の応答と、`openapi.yaml` に書いた失敗の応答をそれぞれ 1 つ以上テストする。
- イメージが起動するかは `make image-check` で確かめる。テストの中で Docker を使わない。
