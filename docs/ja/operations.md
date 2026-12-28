# 日常サービス制御・ロギング・内蔵 SFTP・DB保守ガイド (`docs/ja/operations.md`)

> **Language / 言語**: [English](../en/operations.md) | **日本語**

本ガイドでは、SectorTail 本体の起動・安全な停止・再起動・サービス解除手順、責務別のログディレクトリ構造、管理者向けログ API 全 8 エンドポイント、内蔵 SFTP サーバー運用、SQLite WAL 保守、および `SECRET_KEY` ローテーション時の注意点を解説します。

---

## 1. 日常のサービス制御（起動・停止・再起動・サービス解除）

- **停止時の Minecraft サーバー自動保存停止**: FastAPI バックエンドが通常終了シグナル（`SIGINT` / `SIGTERM`）を受け取ると、[backend/main.py](../../backend/main.py) が `stop_managed_servers_on_shutdown()` を実行し、稼働中の管理下 Minecraft サーバーを並列で安全停止（ワールド保存・ソケット解放・DB 状態 `stopped` 更新）します。計画メンテナンス時は、事前に Web UI 上から各サーバーを停止しておくことを推奨します。
- **ヘルスチェック確認**: 稼働確認には `GET /api/system/health`（スーパーバイザー・運用確認用）または `GET /api/health`（Docker `HEALTHCHECK` 用）を使用します。

```bash
# Docker Compose
docker compose up -d                      # 起動
docker compose stop                       # 安全停止 (stop_grace_period: 90s 待機)
docker compose restart                    # 再起動
docker compose down                       # コンテナ停止・削除 (./data, ./servers, ./backups は保持)

# Ubuntu / Linux (単一ハードニング済み systemd サービス)
sudo systemctl start sectortail.service
sudo systemctl stop sectortail.service
sudo systemctl restart sectortail.service

# Ubuntu / Linux (スーパーバイザー / 開発 tmux 起動時)
# start-ubuntu-prod.sh 実行中はターミナルで Ctrl+C (終了時に sectortail.pid / sectortail-frontend.pid を削除)
# 開発 tmux セッション停止:
tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend
```

```bat
REM Windows 10 / 11: start-windows-prod.bat で起動し、同じコンソールで Ctrl+C により安全停止
REM 開発モード (start-windows-dev.bat): Backend / Frontend 両コンソールウィンドウで Ctrl+C
```

- **サービス登録解除と削除時のデータ保全**: `systemd` 常駐を解除する場合は `sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall`（システムアカウント `sectortail` も削除する場合は `--remove-user` を併用）を実行します。`/opt/sectortail` 自体を削除する前には、必ず `servers/`, `backups/`, `data/`（`data/sector_tail.db` を含む）, `.env` を必要に応じて退避してください。Ubuntu（`systemd`・手動）、Windows、Docker Compose、および Termux それぞれの詳しい削除手順は [アンインストール手順ガイド](uninstalling.md) を参照してください。

---

## 2. 責務別ロギング構成（7 サブディレクトリ）

大量のノイズ混入を避け障害調査を迅速化するため、[backend/core/logging.py](../../backend/core/logging.py) は `LOG_DIR`（既定: `logs/`）配下に関心事別サブディレクトリを自動生成します:

| パス / パターン | 出力元サービス / プロセス | 出力元ロガー | 主な記録対象 |
|---|---|---|---|
| `logs/app/api_YYYY-MM-DD.log` | `sectortail-backend` | `app.*`, `__name__`, 統合済 `uvicorn.*` / `fastapi` | Web API リクエスト（アップロードの一部を正常に受け取った記録を除く）、起動・停止ライフサイクル、認証認可処理 |
| `logs/client/frontend_YYYY-MM-DD.log` | ブラウザ（クライアント）→ `sectortail-backend` | `client.*` (`POST /api/system/client-logs`) | ブラウザ側 `@/lib/logger` の `ERROR` / `FATAL` および React クラッシュ情報 |
| `logs/tasks/automation_YYYY-MM-DD.log` | `sectortail-backend` | `tasks.automation`, `tasks.metrics` | オートメーションの実行、リソース指標収集、日次ロールアップ・整理 |
| `logs/tasks/backup_YYYY-MM-DD.log` | `sectortail-backend` | `tasks.backup` | バックアップ実行、クラウド／リモート転送、リストア、世代削除 |
| `logs/audit/operations_YYYY-MM-DD.log` | `sectortail-backend` | `audit.operations` (`audit_service.record`) | SQLite `audit_logs` 保存と同期して出力される 1 行操作証跡 (`[AUDIT] action=...`) |
| `logs/instances/<server_id>.log` | Minecraft サーバー | `MinecraftProcess._read_output` (`backend/services/minecraft.py`) | Minecraft サーバー子プロセスの標準出力／標準エラー出力（システムロガーへ混入させない） |
| `logs/server/nextjs.log` | `sectortail-frontend` | 起動スクリプト群 (`start-*`, `run-next.js`) | Next.js のビルド・SSR・サーバープロセス出力 |
| `logs/archive/YYYY-MM/<subdir>_YYYY-MM-DD.zip` | `sectortail-backend`（アーカイブ） | `archive_and_cleanup_logs` | 前日以前のログを自動圧縮した月次保管庫（`LOG_RETENTION_DAYS` 超過分を自動削除） |

- **`sectortail-backend` と `sectortail-frontend` の対応整理**: `/admin/logs` および `logs/` 配下において、**`sectortail-backend`** が出力する Web API・オートメーション・監査ログは `app/`、`tasks/`、`audit/` に記録され、**`sectortail-frontend`**（Next.js 本番サーバー）の出力は `server/nextjs.log`、ブラウザ側のエラーは `client/` に分離されています。単一ユニットの `systemd` 運用時（`sectortail.service`）は、スーパーバイザー・バックエンド・フロントエンド双方の標準出力／標準エラーをまとめて `sudo journalctl -u sectortail.service -f` で確認できます。

### ログレベル制御・動的更新・機密マスク
- **5 段階の大文字ログレベル**: `FATAL` (`CRITICAL`), `ERROR`, `WARN` (`WARNING`), `INFO` (既定値), `DEBUG`。
- **コンソールとファイルハンドラの挙動**: 起動時（`setup_logging`）は `StreamHandler` が `LOG_LEVEL`、`DailyCategoryFileHandler` が `DEBUG` で初期化され、`LOG_MAX_BYTES`（既定 `10485760` = 10 MiB）超過時に日内分割ローテーションします。管理画面から `PATCH /api/admin/logs/settings` を実行すると `AppSetting` へ永続化されると同時に `apply_runtime_log_settings`（保存値がある間は、以降の起動時にも実行）が即座に `StreamHandler` を指定レベルへ更新し、`DailyCategoryFileHandler` は `DEBUG`（`LOG_LEVEL=DEBUG` 時）または `INFO`（通常運用時に冗長なデバッグ記録を抑止しつつ `INFO` 以上を保持）へ切り替えられます。
- **機密情報の自動マスク**: `SensitiveDataFilter` および `MaskingFormatter` がパスワード、トークン、JWT、各種シークレット／秘密鍵、Cookie、`Authorization` ヘッダー、URL 内のユーザー情報（`scheme://user:pass@host`）・クエリ資格情報、Argon2 ハッシュをスタックトレース含めて `***MASKED***` へマスクします（実装上もログ引数への機密混入を禁止しています）。

---

## 3. 管理者限定ログ API リファレンス（全 8 エンドポイント）

[backend/routers/admin_logs.py](../../backend/routers/admin_logs.py) 配下の全ルートは管理者専用（`role == "admin"`）で、読取前にハンドラをフラッシュし、`slowapi` レート制限と `resolve_safe_log_path` による Symlink・パストラバーサル検証を実施します。

| エンドポイント | メソッド | レート制限 | 機能概要 |
|---|---|---|---|
| `/api/admin/logs` | `GET` | `30/minute` | 取得可能なアクティブログおよび月別アーカイブ一覧を返却（`?category=` で絞込可） |
| `/api/admin/logs/tail` | `GET` | `60/minute` | アクティブログファイルの末尾 `lines` 行（`1〜2000`、既定 `200`）を取得（`?filename=`） |
| `/api/admin/logs/archive/entries` | `GET` | `60/minute` | 圧縮済み月別 ZIP アーカイブ内の閲覧可能エントリ一覧を取得（`?filename=archive/YYYY-MM/...zip`） |
| `/api/admin/logs/archive/tail` | `GET` | `60/minute` | ディスク展開せず ZIP 内指定エントリの末尾行をストリーミング取得（`?filename=&entry=&lines=`） |
| `/api/admin/logs/archive/raw` | `GET` | `20/minute` | 過去アーカイブ ZIP 内の単一ログエントリを展開して `text/plain` でダウンロード（`?filename=&entry=`） |
| `/api/admin/logs/settings` | `GET` | `30/minute` | 有効な `log_level`、`log_retention_days`、`log_max_bytes` を返却 |
| `/api/admin/logs/settings` | `PATCH` | `20/minute` | ログ設定を `AppSetting` へ永続化・監査記録し、稼働中ハンドラへ即時反映 |
| `/api/admin/logs/download` | `GET` | `10/minute` | 直近ログ一式の ZIP バンドル（既定 `max_files=15`）または単一ログ（`?format=raw` / `?filename=`）を返却 |

### サーバー上での直接確認・テスト実行コマンド

```bash
# Ubuntu / Linux: カテゴリ別ログのリアルタイム追跡
tail -f logs/app/api_$(date +%F).log
tail -f logs/audit/operations_$(date +%F).log
tail -f logs/server/nextjs.log

# ロギング・アーカイブ機能の自動テスト実行（ルートディレクトリから）
.venv/bin/python -m pytest backend/tests/test_logging.py backend/tests/test_admin_log_archives.py -v
```

```powershell
# Windows PowerShell: UTF-8 エンコーディング指定でログ追跡
$today = Get-Date -Format "yyyy-MM-dd"
Get-Content ".\logs\app\api_$today.log" -Encoding UTF8 -Tail 50 -Wait
```

---

## 4. 内蔵 SFTP サーバーの運用 (`SFTP_ENABLED`)

SectorTail は AsyncSSH ベースの内蔵 SFTP デーモン（[backend/services/sftp_service.py](../../backend/services/sftp_service.py)）を備えています。「全体の設定」の「外部サービス」（管理者と再認証が必要）か `.env` で、有効化・ポート・接続できる場所を設定します:

- **安全な初期設定**: 既定では `SFTP_ENABLED=false`、`SFTP_HOST=127.0.0.1`、`SFTP_PORT=2222` で無効化・ローカル限定設定です。
- **ホスト鍵の永続保護**: Ed25519 ホスト鍵は `data/sftp_host_key` に自動生成され、システム更新時も保護対象として保持されます。
- **認証と MFA・スコープ強制**: Argon2id パスワード検証、`must_change_password` 状態ユーザーの遮断、DB ログインロックアウト（`LoginLockout`）、MFA 有効ユーザーの TOTP / リカバリーコード要求、およびサーバー別ファイルスコープ（`build_sftp_server_scopes`）が適用されます。
- **変更の反映**: 画面で値を変えて保存すると、SFTP サーバーだけが再起動し、接続中のセッションは切断されます。ポートを開けない場合は、画面に理由を表示します。Docker では、`docker-compose.yml` でも同じポートを公開してください。
- 外部ネットワークへ `SFTP_PORT`（`2222`）を公開する場合は、ホストファイアウォールでの接続元 IP 制限を強く推奨します。

---

## 5. SQLite WAL の保守と `SECRET_KEY` ローテーションの注意点

- **安全な DB ホットバックアップ**: SQLite は **WAL モード** で稼働するため、稼働中に単純な `cp` で `.db` 単体だけを複製すると（`-wal`/`-shm` との不整合により）破損する恐れがあります。更新時の自動退避スナップショット（`app_code.zip` ＋ `sectortail.db.bak`）と同様に SQLite オンライン `.backup` コマンドを用いて複製・検証してください:

```bash
sqlite3 data/sector_tail.db ".backup '/tmp/sectortail-manual-backup.db'"
sqlite3 /tmp/sectortail-manual-backup.db "PRAGMA integrity_check;"
```

- **`SECRET_KEY` 変更時の影響と手順**: `.env` の `SECRET_KEY` を変更すると、既存のすべてのブラウザ JWT セッション（`st_access_token` Cookie）が即時無効化されるほか、旧鍵で暗号化されていたデータベース内の資格情報（クラウドバックアップ用 `OAuthClientSecret`・ストレージ秘密値、`DiscordCredentialSet` トークン、`MinecraftServer.rcon_password`、`MinecraftServer.discord_bot_token`、`AppSetting` の `alert_smtp_password`・`alert_webhook_url`・`curseforge_api_key`・`github_token`、バックアップ暗号化設定パスワード、および各ユーザーの TOTP `mfa_secret`）が復号不能になります。鍵ローテーション時は事前に計画メンテナンスを告知し、更新後に外部連携資格情報と MFA の再登録を実施してください。
