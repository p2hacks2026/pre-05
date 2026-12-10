# バックエンドの音声処理

FastAPI の起動時に、マイクから日本語の発話を取得する。Silero VAD で区間を確定し、WeSpeaker で話者を割り当て、Faster Whisper で文字起こしする。SudachiPy で発話末尾を解析し、ターン終了候補を `AudioEvent` として公開する。

## 起動

ホストOSに PortAudio と、16 kHz・モノラル入力を開けるマイクが必要。Debian/Ubuntu では PortAudio の実行時パッケージは `libportaudio2`。既定ではOSの入力デバイスを開く。入力デバイスは `uv run --locked python -m sounddevice` で確認でき、`[audio.microphone]` の `device` で番号を指定できる。

```bash
cd backend
uv sync --locked
```

`backend/config.toml` の `[audio]` で `enabled = true` に設定し、単一ワーカーで起動する。

```bash
OPENBLAS_NUM_THREADS=1 uv run --locked uvicorn app.main:app \
    --host 0.0.0.0 --port 8000 --workers 1
```

`OPENBLAS_NUM_THREADS=1` は NumPy の暗黙的な並列化を抑えたい場合の起動例。モデルの既定の推論並列度は ASR 6、Silero 1、WeSpeaker 2。本番の総スレッド数やCPU負荷は画像処理を含めた運転条件で確認する。実マイクでの確認には `--reload` を付けない。

```bash
curl http://localhost:8000/health
```

`/health` は従来どおり `{"status":"ok"}` を返す。音声の稼働状況は `GET /audio/status` とログで確認する。既定の `enabled = false` ではマイクと推論ワーカーは起動しない。標準の Docker 構成もこの設定で稼働する。

## モデルとキャッシュ

- Faster Whisper Small は `Systran/faster-whisper-small` を CPU INT8 で実行する。起動時に専用プロセスがモデルをロードし、1秒の無音波形でウォームアップする。
- Silero はインストール済み `silero-vad` パッケージに同梱の ONNX モデルを使用する。
- WeSpeaker は `onnx-community/wespeaker-voxceleb-resnet34-LM` の `onnx/model.onnx` を使用する。
- SudachiPy の辞書は `sudachidict-core` として依存関係の同期時にインストールされる。

ASR と WeSpeaker は音声有効時の初回起動で Hugging Face Hub から不足するモデルを取得する。キャッシュの既定値は `~/.cache/huggingface/hub` で、`HF_HOME` または `HF_HUB_CACHE` で変更できる。キャッシュ取得済みのホストでは `HF_HUB_OFFLINE=1` でネットワークアクセスを省略できる。

## 設定と移植元

[移植元 audio-poc の master](https://github.com/sugimoto-blyukher/audio-poc/tree/677d97a04546431b720be760d69cdce2144aa56b) のコミット `677d97a04546431b720be760d69cdce2144aa56b` を使用した。

| 設定 | 移植元・用途 |
| --- | --- |
| `audio.microphone` | `realtime_benchmark.py` の RawInputStream。VADのフレーム長は固定の512サンプル。 |
| `audio.vad` | `VadConfig` と `configs/vad.toml` のパラメータ。hangover は統合仕様の150 ms。最大長と無音確定には統合ベンチマークの厳格な区間確定を使用。 |
| `audio.asr` | `configs/asr.toml` の Faster Whisper Small INT8 と `asr_core.py` のデコード・ウォームアップ。 |
| `audio.diarization` | `diarizer.py` のオンライン設定。初期値は最大2話者、類似度しきい値0.45、F0昇順。 |
| `audio.turn_taking`・`weights` | `turn_config.toml` の `detector`、`linguistics`、`weights`。 |
| `audio.events`・`audio.debug` | イベントキュー容量とログ設定。 |

設定の変更は再起動時に反映する。`microphone.py`、`vad.py`、`diarizer.py`、`asr.py`、`turn_taking/` は各処理を担当し、`service.py` が処理スレッド・ワーカー・イベントを管理する。ベンチマーク、評価・レポート、WAV保存、話者プロファイルの永続化は移植対象外。

## イベント利用と異常時の挙動

FastAPI 上では音声ブリッジが `AudioService.poll_event()` を呼び、Dispatcher へイベントを発行する。アプリ内の処理では専用キューを購読し、外部クライアントでは `GET /audio/latest` や `WS /ws/audio` を利用する。設定と利用方法は [バックエンド README](../README.md#音声イベント-api) を参照。

- `utterance_id` は発話区間を識別する。`speaker_id` は公開時点の表示ラベルで、F0順の再割り当てで変わる。`cluster_key` は稼働セッション内のクラスタを識別する。
- `timestamp`、`speech_start_t`、`speech_end_t`、`detected_at` は同一ホストの単調時計（秒）。`timestamp` は `speech_end_t` と同値。`endpoint_delay_ms` は発話終了から区間確定まで、`queue_wait_ms` はASR投入から推論開始まで、`asr_latency_ms` は推論時間、`latency_ms` は発話終了から判定完了まで。
- `text`、`features`、`is_backchannel`、`is_filler` に解析結果を保持する。`turn_score` は0〜1のヒューリスティックスコア。`max_duration` で分割した区間と、`is_valid = false` のイベントはターン終了候補から除外される。
- フレーム欠落時は進行中の区間を無効化し、無音を確認してから再開する。ASRキュー満杯時は新着の要求を破棄し、イベントキュー満杯時は最古のイベントを破棄する。サービス停止時は未処理の要求を打ち切る。

モデルロードエラー時はネットワークまたはキャッシュを確認する。マイク接続エラー時は PortAudio、既定デバイス、入力権限、サンプリング周波数を確認する。キューの件数・破棄数・滞留を確認するには `[logging]` を `DEBUG` にする。文字起こしログは明示的に `audio.debug.log_transcription = true` にした場合に出力される。音声、埋め込み、文字起こし結果はメモリ上で処理する。

## 語彙辞書（v1.01）

`backend/audio/turn_taking/vocabulary.toml` の `[vocabulary]` に、分類器が参照する8カテゴリを定義します。各キーの値は空白だけの要素や重複のない文字列配列です。同じ語を複数カテゴリに登録できます。

- `final_particle_surfaces`・`question_particles`・`clause_conjunction_surfaces` は終助詞、疑問の終助詞、継続表現を定義します。
- `interrogative_words` は疑問詞を定義します。既存の規則はトークンの表層形・辞書形・正規化形を照合し、発話末の終助詞「の」と組み合わせます。
- `backchannel_surfaces`・`backchannel_normalized`・`filler_surfaces`・`filler_normalized` は相づちとフィラーの表層形・正規化形を定義します。

語彙の追加・削除は該当する配列を編集し、バックエンドを再起動して反映します。Docker では辞書を音声モジュールと一緒に同梱するため、編集後にイメージを再ビルドします。分類器を読み込む起動時にプロセスごとに一度検証し、原因とパスをログに出すとともに、不在・読み取り失敗・構文エラー・必須キー欠落・型不正・空白だけの語・カテゴリ内重複があれば起動を中断します。

| 追加語彙 | 分類と理由 | 想定される誤検知 |
| --- | --- | --- |
| どなた、何方 | 疑問詞。担当者などを尋ねる丁寧な表現とその漢字表記を拾う | 引用や不定表現でも、既存の疑問判定条件を満たすと疑問扱いになる。漢字表記は別の読みを含む |
| ふうん、へえ | 相づち。「ふーん」「へー」の長音の表記揺れを拾う | 驚きや聞き返しの単独発話も相づち扱いになる場合がある |

### 比較結果

疑問・相づちの陽性6件と陰性6件を手作業で用意し、同じ Sudachi 解析結果を各分類器に渡しました。検知件数は疑問または発話全体が相づちに分類された件数です。

| 条件 | 検知件数 | TP / FP / FN | Precision | Recall | F1 | 分類時間（µs/発話） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A v1.0 | 2 | 2 / 0 / 4 | 1.00 | 0.33 | 0.50 | 2.48 |
| B 辞書外部化のみ | 2 | 2 / 0 / 4 | 1.00 | 0.33 | 0.50 | 2.32 |
| C 辞書外部化と語彙拡充 | 6 | 6 / 0 / 0 | 1.00 | 1.00 | 1.00 | 1.99 |

分類時間は形態素解析後の12件を3,000回ずつ3試行した最短の平均です。テキスト例の小規模な回帰確認であり、実会話での精度や速度差は評価できません。共通のラベル付き音声がなく、実音声の E2E 応答時間とクールダウン適用後の制御コマンド件数の比較は未実施です。

リポジトリ標準設定を使用した一時コピーで全テストを実行し、A は171件、B は181件、C は189件が成功しました。音声イベントの配信はマイク・ASR の代替実装を使う統合テストで、ESP32 向けのコマンド送信とクールダウンは WebSocket の統合テストで確認しました。
