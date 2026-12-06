# 本番デプロイ・リバースプロキシ構築ガイド (`docs/ja/deployment.md`)

> **Language / 言語**: [English](../en/deployment.md) | **日本語**

本ガイドでは、**Ubuntu (`systemd`)**・**Windows**・**Docker / Docker Compose**・**Android Termux（実験的対応）** での本番展開手順、ならびに **Nginx** および **Caddy** を用いた HTTPS ＋ WebSocket 対応リバースプロキシ構成例を解説します。

---

## 1. Ubuntu / Linux（`systemd` とヘルスチェック監視）

用途に応じて 2 通りの本番起動方式を選択できます:

### 方式 1A: スーパーバイザー常駐起動（アプリ内自己更新と完全連携）

```bash
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh
```

`start-ubuntu-prod.sh` は `scripts/init_env.py` で `.env` 初期化を確認した上で既定の `HOST=0.0.0.0` / `PORT=11443`（`.env` の `APP_HOST`/`APP_PORT` より優先）を設定し、`scripts/startup_supervisor.py --ensure-build` を起動して起動時 `.next` ビルド、Uvicorn（`11443`）＋ Next.js（`FRONTEND_PORT=3000`）の起動、`/api/system/health` 監視、およびシステム更新時（終了コード `42`）の両サービス再起動を一括制御します。

### 方式 1B: ネイティブ `systemd` サービス化 (`deploy/`)

```bash
bash setup-ubuntu.sh
bash start-ubuntu-prod.sh --install-systemd
```

`--install-systemd` を指定するとフロントエンドの本番ビルド実行後、[sectortail-backend.service](../../deploy/sectortail-backend.service)（`RestartForceExitStatus=42`）と [sectortail-frontend.service](../../deploy/sectortail-frontend.service)（`PartOf=sectortail-backend.service`）を `/etc/systemd/system/` へ配置し、`systemctl enable --now` で永続常駐させます。

### Ubuntu 環境での停止・再起動・`systemd` サービス解除

- **フォアグラウンドスーパーバイザー (`start-ubuntu-prod.sh`)**: ターミナル上で `Ctrl+C`（または `startup_supervisor.py` へ `SIGTERM` 送信）を実行すると、最大 `25s` 待機してバックエンドと稼働中 Minecraft サーバー・Next.js を順次停止し、`sectortail.pid` / `sectortail-frontend.pid` を削除します。
- **`systemd` サービスの操作と解除**:

```bash
# 状態確認・ログ追跡・停止・再起動
sudo systemctl status sectortail-backend.service sectortail-frontend.service
sudo journalctl -u sectortail-backend.service -f
sudo systemctl stop sectortail-backend.service sectortail-frontend.service
sudo systemctl restart sectortail-backend.service

# 自動起動の無効化およびユニットファイル削除
sudo systemctl disable --now sectortail-backend.service sectortail-frontend.service
sudo rm -f /etc/systemd/system/sectortail-backend.service /etc/systemd/system/sectortail-frontend.service
sudo systemctl daemon-reload
```

---

## 2. Windows 10 / 11

```powershell
PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1
```

コマンドプロンプトまたは PowerShell から本番モードを起動します:

```bat
start-windows-prod.bat
```

- ルート `.venv\Scripts\python.exe` を使用し、既定の `HOST=0.0.0.0` / `PORT=11443`・`APP_DEBUG=false` で `scripts\startup_supervisor.py --ensure-build` を実行します（起動時 `.next` ビルド＋`/api/system/health` 監視）。
- ファイアウォールで TCP ポート `3000`（ブラウザは既定でポート `3000` 同一オリジン接続。`NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` で直結指定する場合のみ `11443`、`SFTP_ENABLED=true` 有効時は `2222`）を開放してください:

```powershell
New-NetFirewallRule -DisplayName "SectorTail Web" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow
```

- **Windows での停止・再起動**: `start-windows-prod.bat` 実行中のコンソールウィンドウで `Ctrl+C` を押すと、`startup_supervisor.py` が `taskkill /T` で子プロセスツリーと稼働中 Minecraft サーバーを安全停止し PID ファイルを削除します（`start-windows-dev.bat` 起動時は開かれた Backend / Frontend 両ウィンドウで `Ctrl+C` を実行してください）。

---

## 3. Docker & Docker Compose (`Dockerfile` / `docker-compose.yml`)

[Dockerfile](../../Dockerfile) は `node:20-bookworm-slim`、`python:3.12-slim-bookworm`、`eclipse-temurin:21-jre-jammy`、`tini` PID 1 上の非 root ユーザー `sectortail` による 4 段階マルチステージイメージを構築します。

```bash
# 推奨: ルート .env 未作成のまま起動して docker-entrypoint.sh にランダム SECRET_KEY 付き data/.env を生成させる
# (あるいは `python3 scripts/init_env.py` / `.env.example` コピー後に必ず SECRET_KEY >=32文字 を書き換えてから起動):
docker compose up -d
```

- **永続ボリュームマウント**: `./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes` をホストにマウントして DB、ワールドデータ、Java ランタイム、マネージドトンネル資材（`data/tunnels/`）、自動生成 `data/.env` を保持します（Docker `HEALTHCHECK` は `/api/health` を監視。UPnP/NAT-PMP 自動検出を使う場合は Docker で `--network host` が必要ですが、`playit.gg`・`cloudflared`・`frpc` トンネルは通常のブリッジネットワーク上で動作します）。
- **コンテナ更新保護**: コンテナ内では `SECTOR_TAIL_CONTAINER=1` が設定され、アプリ内の ZIP 自己更新エンドポイントは安全のため `HTTP 409` で拒否されます。同梱 `docker-compose.yml`（ローカルビルド構成）の更新は `git pull && docker compose up -d --build`（自前レジストリ利用時は `docker compose pull && docker compose up -d`）で行います（`stop_grace_period: 90s` により Minecraft ワールド保存を待機して停止します）。
- **ボリューム権限同期**: イメージ既定では `USER sectortail`（`1000:1000`）で起動します。Compose で `user: "0:0"` を指定しつつ環境変数 `PUID` / `PGID` を与えると、`deploy/docker-entrypoint.sh` が所有権を整えた上で `gosu` により即座に非特権ユーザー `sectortail` へ降格します。
- **Docker 停止・再起動・ビルド更新コマンド**:

```bash
docker compose stop                       # stop_grace_period: 90s の猶予で安全停止（コンテナ保持）
docker compose restart                    # 稼働中コンテナを再起動
docker compose down                       # ./data・./servers・./backups を保持したまま停止・コンテナ削除
git pull && docker compose up -d --build  # ローカルビルド構成のアップデート適用
```

---

## 4. Android Termux（実験的対応）

```bash
bash setup-termux.sh
bash start-termux-prod.sh
```

- `backend/requirements-termux.txt` を Termux システム Python に導入し、`pkg` から利用可能な OpenJDK（`openjdk-21`, `23`, `24`, `25`）と `7zip` をインストールします（webpack メモリキャッシュは [next.config.js](../../frontend/next.config.js) の `IS_TERMUX` で自動適用）。
- **Termux 環境での停止方法**: `start-termux-prod.sh`、`start-termux.sh`、`start-termux-dev.sh` を実行中の Termux セッションで `Ctrl+C` を押すと、バックエンド・フロントエンド双方が自動停止します。
- **Termux 環境の制約**: Android Termux では Bedrock Dedicated Server および Adoptium からの Java 自動取得は非対応であり、Java は `pkg install openjdk-*` を利用します。また Android SELinux の制限によりプロセス単位 CPU 使用率の一部取得が制約される場合があります。

---

## 5. 本番 HTTPS + WebSocket リバースプロキシ構成例

インターネット公開時は平文 HTTP やバックエンド直ポートを直接公開せず、TLS 終端＋WebSocket Upgrade（`/api/console/.../ws` および `/api/events/ws`）対応のリバースプロキシを前面に配置してください。同時に `.env` の `PROXY_TRUSTED_HOSTS=127.0.0.1,::1`（プロキシの実 IP）、`COOKIE_SECURE_MODE=auto`（または `true`）、および正確な `CORS_ORIGINS=https://panel.example.com` を設定します（Passkeys 利用時は `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGINS` も公開ドメインに合わせてください）。

### Nginx 設定例

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl http2;
    server_name panel.example.com;

    ssl_certificate     /etc/letsencrypt/live/panel.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/panel.example.com/privkey.pem;

    client_max_body_size 1024M;

    # コンソールおよび共有イベントバス WebSocket 通信を FastAPI バックエンドへ直接転送
    location ~ ^/api/(console/[^/]+|events)/ws$ {
        proxy_pass http://127.0.0.1:11443;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
    }

    # Web UI と REST API を Next.js 同一オリジンサーバーへ転送
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_request_buffering off;
    }
}
```

### Caddy 設定例

```caddyfile
panel.example.com {
    @sectortail_ws {
        path_regexp ^/api/(console/[^/]+|events)/ws$
    }
    reverse_proxy @sectortail_ws 127.0.0.1:11443
    reverse_proxy 127.0.0.1:3000
}
```

Caddy は TLS 証明書の自動管理、`X-Forwarded-Proto` / `X-Forwarded-For` ヘッダー付与、および `@sectortail_ws` に対する WebSocket Upgrade を標準で処理します。
