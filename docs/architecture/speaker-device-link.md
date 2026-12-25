# P!CON 話者識別と装着者デバイスの連携

## 調査対象

- 開始時の `origin/main` は `7c9ef72947b6fc3aa9bf51b54ff509b60752b51a`。pre-05 リポジトリに提出時点を示すタグがなかったため、比較には [v1.0 の調査記録](v1.0-as-is.md#2-調査対象リビジョン) が示す `51721f8536ea6fec28a6171719a67d4595a4af61` を採用した。
- 両リビジョンを比較すると、辞書ベースのターン判定、既存制御 WebSocket の通知音、セットアップ、ファームウェアなどが更新されていた。現在の既定 TOML では Audio と話者識別が有効で、Fusion・Decision・Control は無効。比較基準のコミットでは Audio も無効だった。
- v1.0 の記録の L271・L279・L438 と同様に、現在の Audio には WeSpeaker 埋め込みと F0 を使うオンライン識別がある。スペクトル重心は計測・蓄積され、表示ラベルの並び順にも使われる。変更前は `AudioEvent` の話者情報が Fusion で途切れ、装着者情報を持つデバイス管理もなかった。[v1.0 の記録](v1.0-as-is.md#9-audio内部の処理構造)

## イベントと照合

`OnlineSpeakerTracker` が割り当てた `cluster_key` を ASR 待ち中に保持し、ASR 結果の回収時にその時点の `speaker_id` を取得する。AudioService は話者識別付きで起動するたびに新しい `speaker_session_id` を発行する。`AudioEvent` → Audio bridge → Dispatcher の `SensorEvent` → `FusionResult` → Decision の経路でこれら3項目を渡す。HTTP・WebSocket の音声イベントにもセッション ID が付く。

`speaker_id` は `person1` のような表示ラベルで、F0 順の再割り当てで同じ発話者のラベルが変わり得る。装着者の登録には、運用者が本人の発話と確認したサンプルの `utterance_id` を使う。サーバーは指定された発話を最新イベントと照合し、自身が発行した `(speaker_session_id, cluster_key)` を接続中の `hat_id` の `HatStateStore` に保存する。

Decision は対象の帽子ごとに既存の有効性、相づち、フィラー、ターン候補、スコア、重複・クールダウンを評価する。ほかの条件を満たし、イベントと登録が現在の音声セッションに属し、クラスタが一致した場合にその帽子のコマンド生成を抑制する。抑制では重複履歴やクールダウンを進めない。他者、話者不明、未登録、失効済み登録の発話には既存の判定を適用する。帽子ごとに独立した判定状態を持つ。

登録はメモリ内に保持する。音声停止中と音声セッション更新後は前セッションの登録が失効する。新しいセッションで同じ `c1` が採番されても、そのセッションの発話で再登録が必要。切断で帽子の状態は削除され、同じ `hat_id` での接続置換でも登録を消去する。プロセス再起動後も再登録が必要。

## 設定と登録

1. `[audio]`、`[audio.diarization]`、`[audio.turn_taking]`、`[fusion]`、`[decision]`、`[control]` の `enabled` をオンにする。ハードウェアの `hat_id` は既存の `/ws/control/{hat_id}` で識別する。
2. 駆動対象は `[control].target_hat_id` で指定する。複数の場合は同じセクションに `additional_target_hat_ids = ["hat-02", "hat-03"]` を設定する。重複 ID は一度だけ評価する。
3. バックエンドのプロセス環境に運用者用の秘密値 `PICON_WEARER_ADMIN_TOKEN` を設定して起動する。登録 API はこの変数が空なら無効。ループバック経由で実行するか、遠隔から操作する場合は HTTPS を使う。
4. 帽子を接続し、運用者が `hat_id` と装着者を確認したうえで、装着者だけに発話してもらう。`GET /audio/latest` でその発話の内容・`speaker_id`・`utterance_id` を確認する。登録前の発話にも通常の駆動条件が適用される。
5. 確認した `utterance_id` を指定して登録する。HTTP 200 はセッション ID とクラスタキーを返す。未接続の帽子は 404、最新でない発話・識別不能な発話・失効セッションは 409。認証情報が未指定または不一致なら 401。

```bash
curl -fsS -X PUT http://127.0.0.1:8000/control/hats/hat-01/wearer \
  -H "Authorization: Bearer ${PICON_WEARER_ADMIN_TOKEN}" \
  -H 'Content-Type: application/json' \
  -d '{"utterance_id":"確認した発話ID"}'
```

登録の解除は同じ URL に Bearer トークン付きの `DELETE` を送り、HTTP 204 を確認する。装着者を変更した場合は新しいサンプルで再登録する。

Decision の既存 INFO ログに `speaker_id`、`hat_id`、`wearer_match`、`wearer_suppressed` が入る。装着者の発話を理由に抑制した場合は `reason=wearer_speech` と記録する。照合の候補は `match`、`other`、`unknown_speaker`、`unbound`、`inactive_session`、`expired_binding`。登録・解除は制御ログに記録する。音声フレームごとのログは増えない。

## 検証と制約

| 検証 | 結果 |
| --- | --- |
| 変更前の回帰基準 | `origin/main` で pytest 212 件成功 |
| 変更後の全自動テスト | pytest 222 件成功、失敗・スキップ 0 件 |
| 単体テスト | 本人・他者・不明・未登録、古いイベントと古い登録、抑制時のクールダウン、Fusion の項目伝達を検証 |
| モックを使ったソフトウェア統合 | AudioService のパイプラインとセッション再発行をマイク・VAD・話者識別・ASR の代替で検証。制御側は模擬 AudioEvent と WebSocket クライアントを使い、登録・解除・接続置換、複数台でのコマンド配送、再ラベルとセッション更新を検証。既存の Uvicorn 統合テストもループバック TCP で成功 |
| 静的検査 | `uv pip check`、`ruff check`、`ruff format --check` 成功 |
| Docker スモークテスト | 未実施。初回ビルドは Cloud プロキシの証明書検証で停止し、CA を渡した再試行では依存関係解決後に Docker のストレージ容量が不足した |
| 実機・性能検証 | 物理マイクと実モデルによる識別精度、ESP32・サーボ動作、リアルタイム性能の計測は未実施 |

登録は運用者の確認に依存し、その後の照合精度は既存のオンライン話者識別に依存する。短い発話、重なった発話、設定話者数を超える場合などに、別の人が既存クラスタへ割り当てられることがある。登録は発話終了時刻が最新のイベント1件を対象とするため、確認中に別の発話で更新された場合は装着者のサンプルを取り直す。
