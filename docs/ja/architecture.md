# システムアーキテクチャ (`docs/ja/architecture.md`)

> **Language / 言語**: [English](../en/architecture.md) | **日本語**

SectorTail は **Next.js 16 App Router + React 19 + TypeScript** 製フロントエンドと、**FastAPI + 非同期 SQLAlchemy 2.x + SQLite (WAL)** 製バックエンドを組み合わせ、Ubuntu・Windows・Docker・Android Termux で統一的に稼働する構成を採用しています。

---

## 1. システム全体トポロジー

```mermaid
flowchart LR
    Browser["ブラウザ / Serwist PWA"] -->|"同一オリジン HTTP + 既定 WS (/api/*)"| Frontend["Next.js 16 フロントエンド (ポート 3000)"]
    Frontend -->|"HTTP / WS リライトプロキシ"| Backend["FastAPI / Uvicorn (ポート 11443)"]
    Browser -.->|"任意の直結 WS (NEXT_PUBLIC_WS_URL)"| Backend
    Backend --> SQLite["SQLite WAL (47 モデル)"]
    Backend --> MC["管理対象 Minecraft プロセス群 (16 種別)"]
    Backend --> SFTP["任意の内蔵 SFTP (ポート 2222 / ループバック既定)"]
    Backend --> Net["UPnP / NAT-PMP / トンネル (playit, cloudflared, frpc)"]
    Backend --> Storage["10 種のバックアップストレージアダプタ"]
```

- **同一オリジンリクエスト境界**: ブラウザは既定でポート `3000`（`FRONTEND_PORT`）の同一オリジンへ HTTP、コンソール WebSocket、および共有イベント WebSocket（`/api/events/ws`）を接続し（`getWsBase()` は `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` 未指定時に `window.location.host` を返す）、[next.config.js](../../frontend/next.config.js) が `NEXT_PUBLIC_API_URL` ＞ `APP_PORT` ＞ `11443` の優先順で `/api/*` を `http://localhost:<port>` へ転送することで（起動スクリプト群が確定 `PORT` を `APP_PORT` へ伝播）複数インスタンスの分離と Cookie 認証を両立しています。
- **プロセス監視スーパーバイザー**: 本番起動スクリプト群（`start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`, `deploy/docker-entrypoint.sh`）および専用ユーザー `sectortail` 向け単一 `systemd` ユニット（[install-ubuntu-service.sh](../../install-ubuntu-service.sh) で導入する [deploy/sectortail.service](../../deploy/sectortail.service)）は [scripts/startup_supervisor.py](../../scripts/startup_supervisor.py) 経由で `/api/system/health` 到達確認（なお `Dockerfile` の `HEALTHCHECK` は `/api/health` を監視）とアップデート後再起動（バックエンド終了コード `42`）を自動制御します。

---

## 2. リポジトリディレクトリ構成

```text
SectorTail/
├── backend/
│   ├── core/          # 設定 SSOT、Argon2/joserfc 認証、CSRF ミドルウェア、レート制限、ロギング
│   ├── routers/       # 51 個の HTTP/WS ルーター (+ sftp_router = 52 ルーター / 60 マウント)
│   ├── services/      # 業務ロジック（MC 制御、Passkeys/SSO、UPnP/トンネル、イベントバス、SFTP、更新等）
│   ├── tests/         # pytest 単体・統合テストスイート
│   ├── main.py        # FastAPI エントリーポイント、ミドルウェア層、lifespan タスク管理
│   ├── models.py      # 47 個の SQLAlchemy ORM モデル定義
│   ├── database.py    # 非同期 SQLite エンジン、WAL Pragma、冪等な起動時マイグレーション
│   └── requirements*.txt
├── frontend/
│   ├── public/images/ # 一次創作 SVG 26 種 + PWA PNG アイコン 15 種
│   ├── scripts/       # app-info SSOT 同期、Next.js 起動制御、ライセンス抽出／検証スクリプト
│   ├── src/
│   │   ├── app/       # 43 画面の App Router ページ + @serwist/next Service Worker ソース
│   │   ├── components/# UI コンポーネント群
│   │   ├── contexts/  # AuthContext、I18nContext、SettingsContext、RealtimeContext
│   │   ├── hooks/     # 状態管理・API 連携用の 75 フック／ヘルパーモジュール
│   │   └── lib/       # CSRF/再認証対応 Axios クライアント、WebAuthn 補助、logger、デザイン定義
│   ├── e2e/           # Playwright E2E スモークテスト
│   └── next.config.js # セキュリティヘッダー/CSP、/api リライト、Serwist PWA、Termux キャッシュ切替
├── data/              # app-info.json 正本、en_US/ja_JP 言語パック、ライセンス JSON、許可リスト既定
├── deploy/            # Docker エントリーポイントおよび単一ハードニング済み systemd ユニット雛形 (sectortail.service)
├── docs/              # 日英対訳ガイド群、design-tokens.json、版ごとのリリース記録 (release/vX.Y.Z/)
├── scripts/           # .env 初期化、スーパーバイザー、CLI ロールバック、7 種の静的監査スクリプト
└── install-ubuntu-service.sh  # 専用ユーザー sectortail + systemd 常駐用の冪等インストーラ
```

---

## 3. バックエンド実行モデルと Lifespan タスク群

[backend/main.py](../../backend/main.py) は内側から外側の順で以下の ASGI ミドルウェアスタックを構成します:
1. `CSRFMiddleware`（Cookie 認証による状態変更リクエストに対し `X-CSRF-Token` と `st_csrf_token` Cookie を検証）
2. `CORSMiddleware`（ワイルドカードなしの明示的 `CORS_ORIGINS`）
3. セキュリティヘッダーミドルウェア（`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, CSP, 条件付き `HSTS`）
4. `ProxyHeadersMiddleware`（`PROXY_TRUSTED_HOSTS` に基づき `X-Forwarded-For` / `X-Forwarded-Proto` を事前解決）

`lifespan` 起動時には DB 初期化・権限／初期管理者シード投入・孤立プロセス状態整合・自動起動対象サーバー起動（`auto_start_servers_on_boot`）を行い、以下のバックグラウンドタスクを起動して終了時に安全停止します:
- リソース指標収集コレクター、`metrics_downsample.rollup_loop`、および日次 `metrics_retention.retention_cleanup_loop`
- オートメーション（`AutomationService`: 時間トリガーは `APScheduler`、イベントトリガーは `EventDispatcher`）
- 異常検知アラート評価ループ（`alert_service`）
- 期限付き権限の自動失効ウォッチャー（`grant_expiry_loop`）
- ダウンロード／WebSocket ワンタイムチケットのクリーンアップループ（`download_ticket_service`, `ws_ticket_service`）
- インポートセッション起動時復旧と GC ループ（`import_session_service.gc_loop`）。取り込みとファイルマネージャーのアップロードは同じ転送処理（`import_batch_service`、画面側は `frontend/src/lib/upload/`）を使い、一覧と受信状態はセッションごとの SQLite（`import_state_store`）に保存。ファイルマネージャーの分は、すべて届いてから `file_placement` がまとめて配置
- `DiscordService` 自動起動および任意の AsyncSSH `SFTPService` デーモン
- 3D アイテムアイコンキュー処理ワーカー（`ItemIconQueue`）
- `PortMappingManager`（UPnP/NAT-PMP/PCP リース自動更新・パネル公開同期）、`TunnelManager`（`playit.gg`・`cloudflared`・`frpc` サブプロセス管理）、および `event_bus` 安全停止処理

---

## 4. フロントエンド実行基盤と状態管理

- **ルーティング**: `frontend/src/app/` 配下に全 `43` 画面の App Router ページを配置（サーバー個別コンソール／ファイル／プレイヤー／Mod・データパック／バックアップ／オートメーション、SSO コールバック `/auth/sso/callback`、管理者 `/admin/*`（`/admin/network` 含む）、アラート・分析、`/security`、`~offline` 画面を含む）。
- **コンテキストと外観テーマ管理**: `AuthContext` はログインセッション（`user.must_change_password` 状態）を保持し、`/security` 強制リダイレクトは `AppLayout.tsx`・`useLoginAuth.ts`・`api.ts` が連携実施します。`RealtimeContext` は単一の `WS /api/events/ws` 共有イベント接続と自動 HTTP ポーリングフォールバックを制御します。`I18nContext` は辞書ロードと `i18nFallbacks.ts` フォールバック、`SettingsContext` は全体設定とタイムゾーン書式（`formatDateTZ`）を管理し、ライト／ダーク外観テーマ状態は `layout.tsx`・`ThemeToggle.tsx`・`Header.tsx` 内の `localStorage('theme')` と `theme-change` イベントで制御します。
- **HTTP クライアント ([frontend/src/lib/api.ts](../../frontend/src/lib/api.ts))**: `withCredentials: true` を既定とし、状態変更メソッドへの `X-CSRF-Token` 自動付与、再認証モーダル連携用 `X-Reauth-Token` リトライ（`withReauth()`）、および `@/lib/logger` 経由の `POST /api/system/client-logs` 集約を担います。
- **キャッシュと PWA**: HTML／API レスポンスに `no-store, must-revalidate` を徹底し、本番ビルド時は `@serwist/next` が Service Worker を自動生成します。
