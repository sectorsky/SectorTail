# 環境変数・設定リファレンス (`docs/ja/configuration.md`)

> **Language / 言語**: [English](../en/configuration.md) | **日本語**

本書は、SectorTail の設定管理体系、Single Source of Truth（`data/app-info.json`）、`.env` および `Settings` 全項目、フロントエンド環境変数、ならびに自動整合性検証を解説します。

---

## 1. 設定管理の原則と評価優先順位

1. **アプリケーション情報の正本 ([data/app-info.json](../../data/app-info.json))**: 製品名（`SectorTail`）、バージョン（`0.0.13`）、著作権、ライセンスの唯一の正本であり、`node frontend/scripts/sync-app-info.js` によりフロントエンド生成物へ同期します。`.env.example` に `APP_NAME` や `APP_VERSION` を定義することは禁止されています。
2. **テンプレートと実行時設定の分離**: リポジトリには [`.env.example`](../../.env.example) のみを追跡し、初回セットアップ／起動時に `scripts/init_env.py` が 64 文字の安全な `SECRET_KEY` を生成した `.env` を作成します（既存 `.env` は保護）。
3. **評価優先順位（上から優先）**:
   1. OS / コンテナ / シェルのプロセス環境変数
   2. プロジェクトルート直下の `.env` ファイル（カレントディレクトリ非依存の `_PROJECT_ROOT / ".env"`）
   3. `Settings` モデル既定値（[backend/core/config.py](../../backend/core/config.py)）
   4. `data/app-info.json` 由来の製品識別情報
   *(管理画面ログ設定など一部の項目は `AppSetting` DB テーブルへの保存値が動的優先されます。)*

---

## 2. バックエンドおよびシステム環境変数一覧 (`backend/core/config.py` / `.env.example`)

| 変数名 | 既定値 | 説明・制約 |
|---|---|---|
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `11443` | FastAPI バインドアドレスとポート（`1〜65535`。開発・本番起動スクリプト、`systemd`、および Next.js `/api/*` リライト先が参照。明示的環境変数 `HOST`/`PORT` 指定時のみ上書き可） |
| `APP_DEBUG` | `false` | `false` 時は `/api/docs`・`/api/redoc`・`/openapi.json` を閉鎖し、弱い `SECRET_KEY` での起動を拒否 |
| `SECRET_KEY` | `.env.example` 初期値 / *(初回自動生成)* | JWT・OAuth/Discord/SMTP/RCON/バックアップ暗号化・TOTP 鍵（本番は 32 文字以上かつ 8 文字種以上必須。`init_env.py` / `docker-entrypoint.sh` が 64 桁ランダム値を自動生成、`config.py` 既定値は本番拒否） |
| `PROXY_TRUSTED_HOSTS` | `127.0.0.1,::1` | `X-Forwarded-For` / `X-Forwarded-Proto` を信頼するプロキシ IP（カンマ区切り） |
| `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES` | `HS256` / `1440` | JWT 署名方式（`HS256`/`HS384`/`HS512`）および有効分数（`> 0`） |
| `COOKIE_SECURE_MODE` | `auto` | セッション Cookie の `Secure` 属性方針（`auto` / `true` / `false`） |
| `HSTS_ENABLED` / `HSTS_MAX_AGE` | `true` / `31536000` | HTTPS 接続時への `Strict-Transport-Security` ヘッダー付与（`HSTS_MAX_AGE >= 0`） |
| `MFA_ISSUER_NAME` / `MFA_PENDING_TOKEN_TTL_MINUTES` / `REAUTH_TOKEN_TTL_MINUTES` | `SectorTail` / `5` / `5` | TOTP 発行者名および一時トークン／再認証トークン有効分数（`> 0`） |
| `WEBAUTHN_RP_ID` / `WEBAUTHN_RP_NAME` / `WEBAUTHN_ORIGINS` | `""` / `SectorTail` / `""` | 任意の Passkeys/WebAuthn RP ID、表示名、カンマ区切り許可オリジン一覧（空時は `AppSetting` またはリクエストホストから安全に自動解決） |
| `ADMIN_RECOVERY_TRIGGER_ENABLED` / `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES` | `true` / `30` | `<DATA_DIR>/RESET_ADMIN_REQUEST` による起動時ワンショット管理者回復の有効化および一時回復パスワードの有効分数（`> 0`） |
| `GRANT_EXPIRY_CHECK_INTERVAL_SECONDS` / `GRANT_EXPIRY_NOTIFY_MINUTES` | `60` / `60` | 期限付き権限の失効チェック間隔（秒）と事前通知閾値（分、いずれも `> 0`） |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/sector_tail.db` | DB 接続先 URI（`sqlite:///` および `sqlite+pysqlite:///` は自動正規化、`.env.example` は `sqlite:///./data/sector_tail.db`） |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000,http://localhost:11443` | 明示的カンマ区切り許可オリジン（ワイルドカード `*` はエラー、`127.0.0.1:11443` は既定値に含まれない） |
| `SFTP_ENABLED` / `SFTP_HOST` / `SFTP_PORT` | `false` / `127.0.0.1` / `2222` | 内蔵 SFTP サーバーの有効化、バインドホスト、待受ポート（`1〜65535`） |
| `SERVERS_DIR` / `BACKUP_DIR` / `JAVA_DIR` / `DATA_DIR` | `./servers`, `./backups`, `./java_runtimes`, `./data` | 各データ保存先ルートディレクトリ |
| `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS` / `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS` / `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS` | `30` / `60` / `900` | サーバー JAR・Bedrock・インストーラ取得の接続タイムアウト、無通信ストールタイムアウト、全体許容時間上限（いずれも `> 0` 秒） |
| `BACKUP_MAX_COUNT` / `BACKUP_ALLOWED_LOCAL_ROOTS` / `BACKUP_ALLOW_PRIVATE_NETWORK` / `BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS` | `10` / `""` / `false` / `300` | 保持世代数（`> 0`）、`BACKUP_DIR` 外の許可ローカル保存先、RFC1918/ULA LAN 接続可否（ループバック/メタデータは常時遮断）、フック上限秒（`1〜3600`） |
| `METRICS_INTERVAL_SECONDS` / `METRICS_RETENTION_DAYS` | `10` / `30` | 指標収集間隔（`> 0`）と設定上の既定保持日数（`> 0`、生 DB 削除は `AppSetting["metrics_retention_days_default"]` 既定 `30` を参照） |
| `metrics_player_probe_mode` *(`AppSetting`)* | `auto` | 管理画面で変更可能なプレイヤー監視方式: `auto`（SLP/RakNet＋ログ追跡・乖離時 5 分間隔補正）、`log_only`（Ping/list 不使用）、`console_list`（対応ゲームサーバーのみ従来互換 `list` 併用） |
| `metrics_console_probe_interval_seconds` *(`AppSetting`)* | `60` | 管理画面で変更可能な RCON 無効時 stdin TPS/MSPT 監視コマンドの最短送信間隔（`10〜3600` 秒） |
| `LOG_LEVEL` / `LOG_DIR` / `LOG_RETENTION_DAYS` / `LOG_MAX_BYTES` | `INFO` / `logs` / `14` / `10485760` | ログレベル名／数値（`DEBUG`〜`CRITICAL`, `FATAL`→`CRITICAL`, `WARN`→`WARNING`, `10〜50`）、出力先ルート、アーカイブ保持日数（`>= 0`）、ローテーション上限（`>= 0`） |
| `IMPORT_CHUNK_SIZE_BYTES` / `IMPORT_FOLDER_PARALLEL` / `IMPORT_MAX_SESSIONS` | `8388608` / `3` / `3` | 1 回に送る最大バイト数（`> 0`）、フォルダ送信の同時リクエスト数（`> 0`、ブラウザは最大 4 まで使用）、同時セッション数目標（`> 0`、※`IMPORT_MAX_SESSIONS` の強制上限は未適用） |
| `IMPORT_MAX_EXTRACT_BYTES` / `IMPORT_MAX_COMPRESSION_RATIO` / `IMPORT_MAX_ENTRIES` | `214748364800` / `100` / `200000` | 展開上限バイト（`> 0`, 200 GiB）、圧縮率上限（`> 0`）、展開ファイル数上限（`> 0`） |
| `IMPORT_DECLARE_TOLERANCE_PERCENT` / `IMPORT_INTERRUPT_MINUTES` / `IMPORT_COMPLETED_RETENTION_DAYS` | `110` / `30` / `7` | 申告サイズ許容率（`> 0`）、中断判定分数（`> 0`）、完了セッション保持日数（`> 0`） |
| `IMPORT_GC_INTERVAL_SECONDS` / `IMPORT_PORT_SCAN_LIMIT` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` | `60` / `200` / `0` | GC 間隔（`> 0`）、ポート走査上限（`> 0`）、アップロード帯域設定値（`>= 0`、※実通信帯域制限は未適用） |
| `GITHUB_REPO` / `GITHUB_API_BASE_URL` / `GITHUB_TOKEN` / `UPDATE_CHECK_CACHE_TTL` / `UPDATE_MAX_ZIP_SIZE_MB` | `sectorsky/SectorTail`, `https://api.github.com`, `""`, `7200`, `250` | 更新確認リポジトリ、API ベース URL、任意トークン、キャッシュ秒数（`>= 0`）、手動 ZIP 上限 MB（`>= 1`） |
| `SECTOR_TAIL_CONTAINER` | `false` (Docker 内 `1`) | コンテナ内自己更新を HTTP `409` で抑止するフラグ（`/.dockerenv` も自動判定） |
| `DISCORD_BOT_TOKEN` / `DISCORD_GUILD_ID` / `CURSEFORGE_API_KEY` | `""` | 任意の Discord フォールバック設定および CurseForge API キー |
| `SSL_CERTFILE` / `SSL_KEYFILE` | `""` | バックエンド直接 TLS 終端時の証明書・秘密鍵パス |

---

## 3. フロントエンド・起動スクリプト・コンテナ環境変数

| 変数名 | 参照元 | 既定値 | 用途 |
|---|---|---|---|
| `FRONTEND_HOST` / `FRONTEND_PORT` | `run-next.js` / 起動スクリプト | `0.0.0.0` / `3000` | Next.js Web サーバーのホストとポート |
| `NEXT_ALLOWED_ORIGINS` | `next.config.js` | `localhost,127.0.0.1` | 許可開発オリジン（実行時に RFC1918 LAN ワイルドカードおよび `CORS_ORIGINS` ホスト名を暗黙許可） |
| `NEXT_PUBLIC_LOG_LEVEL` | `@/lib/logger` | `INFO` | クライアント出力閾値（`ERROR`/`FATAL` は `/api/system/client-logs` へ集約送信） |
| `NEXT_PUBLIC_API_URL` | `next.config.js` / `api.ts` | `""` (プロキシ `/api` -> `http://localhost:<APP_PORT\|11443>`) | 分離ホスト構成時の明示的 API オリジン（末尾に `/api` を付けない） |
| `NEXT_PUBLIC_WS_URL` | `api.ts` / コンソール / `RealtimeContext` | `""` (同一オリジン WS) | コンソールおよび `/api/events/ws` の同一オリジン既定を上書きする明示的 WebSocket オリジン |

### コンテナおよび起動スクリプト運用変数

| 変数名 | 参照元 | 既定値 | 用途 |
|---|---|---|---|
| `PUID` / `PGID` | `docker-compose.yml` / `docker-entrypoint.sh` | `1000` / `1000` | コンテナを `root`（`user: "0:0"`）で起動した際に `gosu sectortail` 降格前に適用するホスト側 UID/GID |
| `TZ` | `docker-compose.yml` | `UTC` | コンテナのタイムゾーン設定 |
| `SECTOR_TAIL_HOME` | `backend/core/config.py` | `""` | ランタイムデータ基準パスの明示的ルート上書き |
| `HOST` / `PORT` | `startup_supervisor.py` / 起動スクリプト | *(未設定)*（`.env` 参照） | 呼び出し元が明示指定したときのみ `.env` の `APP_HOST`/`APP_PORT` より優先して適用されるプロセス環境変数 |
| `SECTOR_TAIL_NEXT_LOG_FILE` / `SECTOR_TAIL_NEXT_LOG_REDIRECTED` | `frontend/scripts/run-next.js` | 内部用 | Next.js ラッパーがログファイル出力連携に用いる内部変数 |

> [!CAUTION]
> `NEXT_PUBLIC_` プレフィックス付きの変数はクライアント側 JavaScript バンドルへ平文埋め込みされます。`SECRET_KEY` やパスワード、API トークン等の機密値を決して含めないでください。

---

## 4. 設定整合性チェッカー (`scripts/check_config.py`)

[scripts/check_config.py](../../scripts/check_config.py) を実行すると、`Settings` と `.env.example` の全項目一致、`NEXT_PUBLIC_*` への機密語彙混入防止、および SSOT ルール遵守を自動検査します:

```bash
python3 scripts/check_config.py
```

---

## 5. 外出しメタデータ・寄付・貢献者 JSON ファイル

`data/` 配下の以下 3 つの UTF-8 JSON ファイルは、バックエンドの `mtime` キャッシュ付き読み取り専用 API 経由で配信されるため、編集後にフロントエンドを再ビルドせず即時反映できます:

| ファイル | API / 画面 | 用途 |
|---|---|---|
| [`data/app-info.json`](../../data/app-info.json) | `/api/licenses/summary`（`AboutAppModal`） | アプリ基本情報・バージョン・著作権・ライセンスに加え、日英の `legal`（`disclaimer` 免責事項 / `trademarks` 商標表示）を定義。ビルド時マニフェストとの同期には `node frontend/scripts/sync-app-info.js` を実行。 |
| [`data/support.json`](../../data/support.json) | `/api/community/support`（`/support`） | 寄付・支援ページの文言、支援チャネル配列 `channels`（`name`, `description`, `url`, `badge`, `primary`）、使い道 `usage_items`、謝辞案内 `recognition_note`。 |
| [`data/contributors.json`](../../data/contributors.json) | `/api/community/contributors`（`/contributors`） | 貢献者ページ見出し・`privacy_note` および編集可能な `contributors` 配列（`name`、任意の `avatar`、`url`、`categories`: `["sponsor"]` / `["issue"]`、任意の `note`）。 |

`data/contributors.json` のエントリ記載例:

```json
{
  "name": "ExampleHandle",
  "avatar": "https://github.com/example.png",
  "url": "https://github.com/example",
  "categories": ["sponsor", "issue"],
  "note": {
    "ja": "スポンサー支援・機能提案",
    "en": "Sponsor and feature suggestion"
  }
}
```

`avatar` を省略した場合（または画像読み込み失敗時）は、パステル調のイニシャルアイコンへ自動フォールバックするためレイアウトが崩れません。画像ソースは `http://`・`https://`・ローカル `/images/...` のみを安全に描画します。
