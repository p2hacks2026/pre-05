# ESP32制御の接続手順

## 接続する

1. バックエンドPCとESP32を同じLANにつなぎます。
2. `backend/config.toml` の `[audio]`、`[fusion]`、`[decision]`、`[control]` をすべて `enabled = true` にします。`[control].target_hat_id` はESP32の固定IDに合わせます。バックエンドは判定条件を満たしたとき、このIDの接続へ指令を送ります。
3. バックエンドPCでマイクと音声認識モデルを準備し、リポジトリのルートから起動します。

   ```bash
   cd backend
   uv run --locked python -m app.main
   ```

4. ESP32をWebSocketクライアントとして `ws://<バックエンドPCのIP>:8000/ws/control/hat-01` に接続します。`hat-01` はESP32に設定したIDに置き換えます。

## 指令を受け取る

バックエンドは1指令につき1件のJSONテキストメッセージを送ります。

```json
{"command_id":"cmd-001","hat_id":"hat-01","action":"activate"}
```

ESP32は `hat_id` が自身のIDと一致し、`action` が `activate` なら、帽子の起動処理を行います。登録メッセージやACKは不要です。切断したら同じURLへ再接続し、新しい指令を待ちます。

## 送受信を確認する

接続後、バックエンドPCのマイクに向かって発話し、文末で少し間を空けます。バックエンドの `Control sent to WebSocket` と、ESP32が受信時にシリアルログへ出力した `command_id` を照合します。同じIDが出れば、送信と受信を確認できます。

[詳しい通信仕様とトラブルシューティング](../esp32-downlink.md)
