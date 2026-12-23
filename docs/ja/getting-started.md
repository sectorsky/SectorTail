# 導入・初回セットアップガイド (`docs/ja/getting-started.md`)

> **Language / 言語**: [English](../en/getting-started.md) | **日本語**

本ガイドでは、システム要件の確認、Docker または各 OS ネイティブ環境でのインストール・起動手順、および初回管理者アカウントのセキュリティ初期設定フローを案内します。

---

## 1. システム要件と対応プラットフォーム

| 実行環境 | サポート水準 | Python | Node.js | Java / 圧縮ツール | 備考 |
|---|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | 完全対応 | `3.11+` | `20.9+` | 管理対象 OpenJDK (またはシステム JDK) + `p7zip-full` | `install-ubuntu-service.sh` による専用 `sectortail` ユーザー＋ハードニング済み `systemd` 常駐対応 |
| **Windows 10 / 11** | 完全対応 | `3.11+` | `20.9+` | 管理対象 OpenJDK (またはシステム JDK) | ネイティブ `.ps1` / `.bat` 対応。Win32 Job によるプロセス制御 |
| **Docker / Compose** | 完全対応 | 同梱 (`3.12`) | 同梱 (`22`) | Eclipse Temurin 21 + `p7zip-full` | 非 root コンテナ（既定 UID/GID `1000`、`PUID`/`PGID` 変更時は `user: "0:0"` で起動） |
| **Android Termux** | 実験的対応 | Termux `python` | `nodejs-lts` | `pkg` OpenJDK (`21`, `23`, `24`, `25`) + `7zip` | Bedrock Dedicated Server および Adoptium 自動取得は非対応 |

- **Node.js の対応基準**: `20.9+` は導入スクリプトが要求する下限（Next.js 16 の `engines`）です。CI で検証しているのは `20.18` と `22`、Docker 同梱版は `22` のため、Node.js `22` を推奨します。Ubuntu 用スクリプトは、Node.js がないか `20.9` 未満の場合に `22` を導入し、既存の `20.9+` は置き換えません。Node.js 20 の上流サポートは `2026-04-30` に終了しているため、使用中の環境は更新してください。
- **クライアントブラウザ**: Chromium、Firefox、Safari などの最新モダンブラウザ（localhost または HTTPS 環境では PWA インストール対応）。
- **Minecraft ランタイム**: Java Edition 系はバージョンに応じた Java（8 / 17 / 21+）を使用します（UI からの取得またはホスト環境を利用）。Bedrock Dedicated Server は x86_64 等対応の Ubuntu / Windows 環境で動作します。

---

## 2. 方法 A: Docker Compose によるクイックスタート

データ（`./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes`）を永続化しつつ最短で立ち上げる推奨構成です:

```bash
git clone https://github.com/sectorsky/SectorTail.git
cd SectorTail
# 推奨: .env 未作成のまま起動して deploy/docker-entrypoint.sh にランダム SECRET_KEY 付き data/.env を自動生成させる、
# または `python3 scripts/init_env.py`（あるいは .env.example コピー後に SECRET_KEY >=32文字 へ書換）を行ってから起動:
docker compose up -d
```

コンテナ起動状況とヘルスチェック状態を確認します:

```bash
docker compose logs -f sectortail
```

> [!IMPORTANT]
> `.env.example` を `.env` にコピーした場合は、`docker compose up -d` 実行前に**必ず**プレースホルダーの `SECRET_KEY`（`change-me-to-a-random-secret-key-at-least-32-chars`）を強固なランダム値へ書き換えてください。`docker-compose.yml` は `env_file` 経由で `.env` をプロセス環境変数として注入するため、初期値のまま残すと自動生成された `data/.env` より優先され本番モード（`APP_DEBUG=false`）が起動を拒否します。

ログに表示される初期管理者パスワードの出力ファイル（`data/initial_admin_password.txt`）を確認してください。既定では `http://localhost:3000`（Web UI ＋同一オリジン `/api/*` プロキシ／WS）および `11443`（FastAPI / WebSocket 直結ポート）で待ち受けます。

---

## 3. 方法 B: 各 OS ネイティブ導入と本番起動

プロジェクトルートから各セットアップスクリプトを実行してください:

### Ubuntu / POSIX Linux

```bash
# 本番環境向けの推奨 systemd 常駐導入（/opt/sectortail 配下に専用ユーザー sectortail で構築）:
sudo bash install-ubuntu-service.sh

# ローカル開発・フォアグラウンド起動向けのセットアップ＋起動:
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh
```

`install-ubuntu-service.sh` は `/opt/sectortail` へ専用非特権ユーザー `sectortail` および単一のハードニング済み [deploy/sectortail.service](../../deploy/sectortail.service) を構築します。開発やフォアグラウンド検証向けの `setup-ubuntu.sh` は `p7zip-full`・`tmux`・Pillow ビルドヘッダ等のシステムパッケージを導入し、Python `>= 3.11` と Node.js `>= 20.9` を確認した上でカレント配下に `.venv` と `frontend/node_modules` を構築し、`scripts/init_env.py` によってランダム `SECRET_KEY` 付きの `.env` を初回生成します。

### Windows 10 / 11

```powershell
# PowerShell 実行ポリシーでブロックされる場合は事前に一度実行:
# Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1
```

コマンドプロンプトまたは PowerShell から本番モードを起動します:

```bat
start-windows-prod.bat
```

### Android Termux（実験的対応）

```bash
bash setup-termux.sh
bash start-termux-prod.sh
```

Termux 環境では `backend/requirements-termux.txt` をシステム Python へ直接導入し、利用可能な `pkg` の OpenJDK と `7zip` をセットアップします（webpack のメモリキャッシュ設定は [next.config.js](../../frontend/next.config.js) により自動適用されます）。

> [!NOTE]
> すべての `start-*-prod` スクリプトは呼び出し元の明示的 `HOST`/`PORT` 指定が無い限り `.env` の `APP_HOST`/`APP_PORT`（未定義時は `0.0.0.0`/`11443`）を採用し、確定したポートを伝播させた状態で [scripts/startup_supervisor.py](../../scripts/startup_supervisor.py)（`--ensure-build`）を起動します。起動時は本番 `.next` をビルドして Uvicorn と Next.js を立ち上げ、`/api/system/health` 監視（`Dockerfile` の `HEALTHCHECK` は `/api/health`）およびシステム更新時の安全再起動（終了コード `42`）を制御します。

---

## 4. 初回管理者アカウント作成とパスワード変更強制フロー

新規セットアップ時に固定の脆弱なパスワード（`admin` / `admin`）のまま放置されることはありません:

1. **ランダム初期パスワード生成**: 初回 DB 初期化時（`backend/database.py` の `create_default_admin`）に高エントロピーなランダムパスワードを生成してユーザー名 `admin` を登録し、`DATA_DIR` 配下の `data/initial_admin_password.txt` にパーミッション `0600` で保存して起動出力へ通知します。
2. **`http://localhost:3000` へアクセス**: ユーザー名 `admin` と `data/initial_admin_password.txt` 内のパスワードでサインインします。
3. **`/security` 画面への自動誘導と変更強制**: `must_change_password` フラグが有効な間は自動的に `/security` 画面へリダイレクトされ、新しいパスワードへ変更するまで通常の管理 API 操作および内蔵 SFTP 認証が拒否されます。
4. **ワンタイムファイルの自動削除**: パスワード変更が完了すると `data/initial_admin_password.txt` はディスクから自動的に削除されます。
5. **推奨される次の設定**: `/security` 画面で **TOTP 多要素認証 (MFA)** を有効化（さらに管理者権限下 `/admin/security` で管理者 MFA 必須化を検討）し、表示されるワンタイムリカバリーコードを安全なオフライン環境へ保管してください。

---

## 5. ポート構成とリバースプロキシ概要

| ポート | 用途 | 公開推奨方針 |
|---|---|---|
| `3000` (`FRONTEND_PORT`) | Next.js Web UI ＋ 既定同一オリジン `/api/*`・WS プロキシ | LAN 公開またはリバースプロキシ（Nginx / Caddy）背後で公開 |
| `11443` (`APP_PORT` / `PORT`) | FastAPI バックエンド HTTP ＋ WebSocket (`/api/console/{id}/ws`) | Next.js (`3000`) 経由の同一オリジン転送や Nginx/Caddy 転送時はローカル限定可。`NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` で直結指定する場合のみ開放 |
| `2222` (`SFTP_PORT`) | 内蔵 SFTP サーバー（既定 `SFTP_ENABLED=false`） | 不要時は無効のまま、または `127.0.0.1` バインド維持 |
| `25565+` / `19132/udp` | 管理下の Minecraft Java / Bedrock サーバーポート | 稼働する各サーバーが使用するポートのみ開放 |

次のステップ: 最初のサーバーを作成する手順は [ユーザーガイド](user-guide.md)、HTTPS 本番運用の構成は [環境変数と設定リファレンス](configuration.md) と [デプロイガイド](deployment.md) に進みます。

---

## 6. 停止・再起動・アップデート方法

### 安全な停止と再起動の手順

SectorTail バックエンドは停止シグナル（`Ctrl+C` / `SIGTERM`）を受信すると `stop_managed_servers_on_shutdown` を実行し、稼働中の管理下 Minecraft サーバーを順次安全停止（ワールド保存・DB 状態 `stopped` 更新）してから終了します。計画メンテナンス時は、事前に管理画面から各サーバーを停止しておくことを推奨します。

```bash
# Docker Compose（コンテナ停止、またはホストデータを残したままコンテナ削除）
docker compose stop
docker compose down          # ボリューム消失を防ぐため `-v` は原則付けない
docker compose restart

# Ubuntu / Linux (start-ubuntu-prod.sh フォアグラウンド起動時)
# 実行中のターミナルで Ctrl+C を押す（または startup_supervisor.py へ SIGTERM 送信）

# Ubuntu / Linux (install-ubuntu-service.sh で導入した単一 systemd サービス)
sudo systemctl stop sectortail.service
sudo systemctl restart sectortail.service
sudo systemctl status sectortail.service
sudo journalctl -u sectortail.service -f

# Ubuntu / Linux (start-ubuntu-dev.sh 開発起動時)
tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend
# tmux 未導入時の nohup フォールバック起動の場合:
# kill "$(cat logs/server/backend.pid)" "$(cat logs/server/frontend.pid)"
```

```bat
REM Windows 10 / 11 (start-windows-prod.bat): 実行中のコンソールで Ctrl+C
REM Windows 開発起動 (start-windows-dev.bat): Backend / Frontend 両ウィンドウで Ctrl+C
```

**Android Termux**（`start-termux-prod.sh`, `start-termux.sh`, `start-termux-dev.sh`）では、稼働中の Termux セッションで `Ctrl+C` を押すとバックエンドとフロントエンドの双方が自動停止します。

### アップデートとロールバック

- **ネイティブ環境（オンライン / 手動 ZIP 更新）**: 管理者でログインし **`/admin/update`** から実行します（`.sha256` 検証、`data/update_backups/` への自動退避、ビルドを経て `start-*-prod` / `systemd` 下では終了コード `42` で自動再起動）。
- **Docker Compose**: `git pull && docker compose up -d --build`（独自レジストリ利用時は `docker compose pull && docker compose up -d`）を実行します（コンテナ内の自己 ZIP 更新は保護のため `HTTP 409` で拒否）。
- **緊急オフラインロールバック**: 起動不能時はリポジトリルートで `bash rollback.sh`（Linux / Termux）または `rollback.bat`（Windows）を実行します。

詳細な手順・サービス登録解除・スナップショット指定復旧・アンインストール手順は [更新とロールバック](updating-and-rollback.md)、[デプロイガイド](deployment.md)、[運用・保守ガイド](operations.md)、および [アンインストール手順ガイド](uninstalling.md) をご参照ください。
