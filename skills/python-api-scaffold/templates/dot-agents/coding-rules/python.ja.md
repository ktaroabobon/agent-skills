# Python のコード

- 型注釈をすべてに付ける。`make typecheck` は mypy の strict モードで実行される。
- `Any` と `# type: ignore` を使わない。使うときは理由をコメントに書く。
- 整形と lint は ruff に任せる。`make lint` と pre-commit が同じ設定で実行する。
- 設定値は環境変数から読む。読むのは `main.py` と `__main__.py` にまとめ、層の内側に `os.environ` を持ち込まない。
- 待ち受けるポートは環境変数 `PORT`(既定 8080)で決まる。ポートを固定で書かない。
- 例外は、層の境界で意味のある型に変える。`adapters` の SDK の例外を `application` に漏らさない。
