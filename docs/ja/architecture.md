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
    Backend --> SQLite["SQLite WAL (38 モデル)"]
    Backend --> MC["管理対象 Minecraft プロセス群 (16 種別)"]
    Backend --> SFTP["任意の内蔵 SFTP (ポート 2222 / ループバック既定)"]
    Backend --> Storage["10 種のバックアップストレージアダプタ"]
```

- **同一オリジンリクエスト境界**: ブラウザは既定でポート `3000`（`FRONTEND_PORT`）の同一オリジンへ HTTP および WebSocket の双方を接続し（`getWsBase()` は `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` 未指定時に `window.location.host` を返す）、[next.config.js](../../frontend/next.config.js) が `/api/*` を `http://localhost:11443`（`APP_PORT`）へ転送することで Cookie 認証と LAN／プロキシ運用を簡素化しています。
- **プロセス監視スーパーバイザー**: 本番起動スクリプト群（`start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`, `deploy/docker-entrypoint.sh`）は [scripts/startup_supervisor.py](../../scripts/startup_supervisor.py) 経由で `/api/system/health` 到達確認（なお `Dockerfile` の `HEALTHCHECK` は `/api/health` を監視）とアップデート後再起動（バックエンド終了コード `42`）を自動制御します。

---

## 2. リポジトリディレクトリ構成

```text
SectorTail/
├── backend/
│   ├── core/          # 設定 SSOT、Argon2/joserfc 認証、CSRF ミドルウェア、レート制限、ロギング
│   ├── routers/       # 41 個の HTTP/WS ルーター (+ sftp_router = 42 ルーター / 44 マウント)
│   ├── services/      # 業務ロジック（MC 制御、バックアップ、インポート、スケジューラ、SFTP、更新等）
│   ├── tests/         # pytest 単体・統合テストスイート
│   ├── main.py        # FastAPI エントリーポイント、ミドルウェア層、lifespan タスク管理
│   ├── models.py      # 38 個の SQLAlchemy ORM モデル定義
│   ├── database.py    # 非同期 SQLite エンジン、WAL Pragma、冪等な起動時マイグレーション
│   └── requirements*.txt
├── frontend/
│   ├── public/images/ # 一次創作 SVG 26 種 + PWA PNG アイコン 15 種
│   ├── scripts/       # app-info SSOT 同期、Next.js 起動制御、ライセンス抽出／検証スクリプト
│   ├── src/
│   │   ├── app/       # 35 画面の App Router ページ + @serwist/next Service Worker ソース
│   │   ├── components/# Yumekawa UI コンポーネント群
│   │   ├── contexts/  # AuthContext、I18nContext、SettingsContext
│   │   ├── hooks/     # 状態管理・API 連携用の 46 フック／ヘルパーモジュール
│   │   └── lib/       # CSRF/再認証対応 Axios クライアント、logger、デザイン／種別定義
│   ├── e2e/           # Playwright E2E スモークテスト
│   └── next.config.js # セキュリティヘッダー/CSP、/api リライト、Serwist PWA、Termux キャッシュ切替
├── data/              # app-info.json 正本、en_US/ja_JP 言語パック、ライセンス JSON、許可リスト既定
├── deploy/            # Docker エントリーポイントおよび systemd ユニット雛形
├── docs/              # 日英対訳ガイド群、design-tokens.json、v0.0.1 リリースエンジニアリング文書
└── scripts/           # .env 初期化、スーパーバイザー、CLI ロールバック、7 種の静的監査スクリプト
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
- `APScheduler` ジョブスケジューラ（`SchedulerService`）
- 異常検知アラート評価ループ（`alert_service`）
- 期限付き権限の自動失効ウォッチャー（`grant_expiry_loop`）
- ダウンロード／WebSocket ワンタイムチケットのクリーンアップループ（`download_ticket_service`, `ws_ticket_service`）
- インポートセッション起動時復旧と GC ループ（`import_session_service.gc_loop`）
- `DiscordService` 自動起動および任意の AsyncSSH `SFTPService` デーモン
- 3D アイテムアイコンキュー処理ワーカー（`ItemIconQueue`）

---

## 4. フロントエンド実行基盤と状態管理

- **ルーティング**: `frontend/src/app/` 配下に全 `35` 画面の App Router ページを配置（サーバー個別コンソール／ファイル／プレイヤー／Mod／バックアップ／スケジューラ、管理者 `/admin/*`、アラート・分析、`/security`、`~offline` 画面を含む）。
- **コンテキストと外観テーマ管理**: `AuthContext` はログインセッション（`user.must_change_password` 状態）を保持し、`/security` 強制リダイレクトは `AppLayout.tsx`・`useLoginAuth.ts`・`api.ts` が連携実施します。`I18nContext` は辞書ロードと `i18nFallbacks.ts` フォールバック、`SettingsContext` は全体設定とタイムゾーン書式（`formatDateTZ`）を管理し、Yumekawa ライト／ダーク外観状態は `layout.tsx`・`ThemeToggle.tsx`・`Header.tsx` 内の `localStorage('theme')` と `theme-change` イベントで制御します。
- **HTTP クライアント ([frontend/src/lib/api.ts](../../frontend/src/lib/api.ts))**: `withCredentials: true` を既定とし、状態変更メソッドへの `X-CSRF-Token` 自動付与、再認証モーダル連携用 `X-Reauth-Token` リトライ（`withReauth()`）、および `@/lib/logger` 経由の `POST /api/system/client-logs` 集約を担います。
- **キャッシュと PWA**: HTML／API レスポンスに `no-store, must-revalidate` を徹底し、本番ビルド時は `@serwist/next` が Service Worker を自動生成します。
