# バックエンド

Python 3.13 と uv を使用します。以下のコマンドは `backend/` で実行します。

## 起動

```bash
uv sync --locked
uv run --locked python -m app.main
```

`config.toml` で待受ホスト、ポート、ログレベル、協調動作フラグを設定します。
既定の待受先は `0.0.0.0:8000` です。状態はプロセス内で保持するため、Uvicorn は単一ワーカーで起動します。

開発時は Uvicorn のファクトリと CLI オプションで待受先を指定できます。

```bash
uv run --locked uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --workers 1
```

既存の Docker イメージでは `app.main:app` を使います。現行のイメージには TOML が含まれないため、互換エントリーポイントは既定値で起動します。設定を渡す場合は、コンテナの `/app/config.toml` にマウントします。待受先は Docker の Uvicorn コマンドで指定します。

## 起動確認

- `curl http://localhost:8000/health` は `{"status":"ok"}` を返します。
- Swagger UI は `http://localhost:8000/docs`、ReDoc は `http://localhost:8000/redoc`、OpenAPI 定義は `http://localhost:8000/openapi.json` にあります。

## 検証

```bash
uv pip check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```
