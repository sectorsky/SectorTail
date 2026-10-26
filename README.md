# SectorTail

SectorTail は、Minecraft Java Edition および Bedrock Edition サーバーを複数まとめて管理するためのセルフホスト型 Web 管理パネルです。サーバーのライフサイクル操作、リアルタイムコンソール、ファイル管理、プレイヤー管理、バックアップ、スケジューラ、メトリクス、通知、監査ログを一つの画面に集約します。Windows、Ubuntu、Android の Termux を対象に、同じデータモデルと API を使って運用できます。

本プロジェクトは **Next.js App Router + React + TypeScript** のフロントエンドと、**FastAPI + SQLAlchemy async + SQLite** のバックエンドで構成されています。UI は日本語と英語に対応し、表示言語はアプリケーション設定から切り替えられます。

> **重要:** 本番公開前に、初期管理者のパスワード、`SECRET_KEY`、CORS 許可オリジン、リバースプロキシの HTTPS 設定を必ず見直してください。

## 主な機能

| 領域 | 内容 |
|---|---|
| サーバー管理 | Vanilla、Paper、Forge、Fabric、NeoForge、Bedrock の作成・起動・停止・再起動・削除、EULA 管理、サーバー別設定 |
| コンソール | WebSocket によるリアルタイムログ表示とコマンド送信。停止中の Java サーバーでは `latest.log` の末尾を表示し、Bedrock ではファイルログ非対応を明示 |
| ファイル | 一覧、閲覧、編集、アップロード、削除、移動、コピー、圧縮、展開、複数選択ダウンロード。単体ダウンロードは短命ワンタイムチケットで認証 |
| プレイヤー | オンライン一覧、BAN、BAN 解除、OP、OP 解除、ホワイトリスト／allowlist 操作。停止中の変更はサーバー JSON に原子的に保存 |
| バックアップ | ローカル、S3、Google Drive、OneDrive、Dropbox、FTP、FTPS、SFTP、SMB/CIFS の保存先、プロファイル、手動実行、復元、プレビュー |
| 自動化 | Cron と条件に基づくバックアップ、再起動、コマンド、通知などのスケジュール実行 |
| 通知 | Discord Bot／Webhook 資格情報、メール、HTTP などの通知連携。Discord の資格情報は暗号化して保存 |
| Java 管理 | インストール済み Java の確認、Minecraft バージョンに必要な Java major の照会、対応 OS でのランタイム取得 |
| メトリクス | CPU、メモリ、ディスク、プレイヤー数などの収集と可視化。保持日数はシステム既定またはサーバー単位で設定 |
| 権限と監査 | RBAC、サーバースコープ、委任、再認証、MFA、セッション失効、操作監査ログ、アクション別フィルタ |
| 運用 | 内蔵 SFTP、PWA、ダークモード、Windows／Ubuntu／Termux のセットアップ・開発・本番起動スクリプト |

## システム要件

| 対象 | 要件 |
|---|---|
| Windows | Windows 10/11、PowerShell、Python 3.11 以上、Node.js 20 以上、npm |
| Ubuntu | Ubuntu 22.04 または 24.04、Python 3.11 以上、Node.js 20 以上、npm、`p7zip-full` |
| Termux | Python、Node.js、`7zip`、必要な OpenJDK、Termux のストレージ権限 |
| ブラウザ | Chromium、Firefox、Safari などのモダンブラウザ |

Minecraft サーバーを実行するには、対象バージョンに対応した Java または Bedrock の実行環境が別途必要です。Termux では Bedrock Dedicated Server と Adoptium からの Java 自動ダウンロードをサポートしないため、Java を `pkg install openjdk-XX` で導入してください。

## クイックスタート

### 1. リポジトリ取得と環境変数

```bash
git clone https://github.com/yourname/sector-tail.git
cd sector-tail
cp .env.example .env
```

`.env` の `SECRET_KEY` は、開発時以外は必ず十分に長いランダム値へ変更します。`APP_PORT`、`FRONTEND_PORT`、`HOST`、`CORS_ORIGINS`、データディレクトリなどを必要に応じて設定してください。`CORS_ORIGINS` はカンマ区切りの完全なオリジンを指定し、`*` は使用しません。

### 2. OS 別セットアップと起動

| OS | セットアップ | 開発起動 | 本番起動 |
|---|---|---|---|
| Windows | `PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1` | `start-windows-dev.bat` | `start-windows-prod.bat` |
| Ubuntu | `bash setup-ubuntu.sh` | `bash start-ubuntu-dev.sh` | `bash start-ubuntu-prod.sh` |
| Termux | `bash setup-termux.sh` | `bash start-termux-dev.sh` | `bash start-termux-prod.sh` |

Windows で PowerShell の実行ポリシーにより停止する場合は、ユーザー権限で `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` を実行してください。Ubuntu 本番起動スクリプトは同梱の systemd ユニットを配置して有効化します。Termux 本番起動は `nohup` と PID ファイルを利用します。

手動で起動する場合は、バックエンド用仮想環境を有効にしてから `backend` で Uvicorn を起動し、別のターミナルで `frontend` の `npm run dev` または `npm run build && npm run start` を実行します。既定の URL はフロントエンドが `http://localhost:3000`、バックエンド API が `http://localhost:11443` です。

初回起動時には管理者ユーザーが作成されます。初期ログイン情報はユーザー名 `admin` / パスワード `admin` です (データベースを新規作成した初回起動時のみ有効で、ログイン画面には表示されません)。セキュリティのため、初回ログイン直後に必ずユーザー設定からパスワードを変更してください。既存のデータベースがある場合は、起動時に必要な軽量マイグレーションと権限シードが冪等に実行されます。

## 環境変数

`.env.example` が利用可能な設定項目の基準です。特に次の設定は運用環境で確認してください。

| 変数 | 役割 | 既定値・注意 |
|---|---|---|
| `APP_DEBUG` | 開発モード判定 | 本番では `false` |
| `SECRET_KEY` | JWT、暗号化、再認証などの基盤鍵 | 本番では既定値のまま起動不可 |
| `APP_PORT` | FastAPI ポート | `11443` |
| `FRONTEND_PORT` | Next.js ポート | `3000` |
| `CORS_ORIGINS` | API を許可するオリジン | 明示的なカンマ区切り |
| `DATABASE_URL` | SQLite 接続先 | `sqlite+aiosqlite:///./data/sector_tail.db` |
| `SERVERS_DIR` | Minecraft サーバーディレクトリ | `./servers` |
| `BACKUP_DIR` | バックアップ作業ディレクトリ | `./backups` |
| `SFTP_HOST` / `SFTP_PORT` | 内蔵 SFTP の接続先 | `0.0.0.0:2222` |
| `METRICS_INTERVAL_SECONDS` | メトリクス収集間隔 | `10` 秒 |
| `METRICS_RETENTION_DAYS` | メトリクス既定保持日数 | `30` 日 |
| `LOG_LEVEL` / `NEXT_PUBLIC_LOG_LEVEL` | バックエンド／フロントエンド出力ログレベル | `INFO` (`DEBUG \| INFO \| WARN \| ERROR \| FATAL`) |
| `LOG_DIR` / `LOG_RETENTION_DAYS` | 責務別ログ保存先と過去 zip アーカイブ保持日数 | `logs` / `14` 日 |

全体設定画面では、保存済み OAuth クライアントの Client ID と Client Secret を登録できます。Client Secret はバックエンドで暗号化保存され、OAuth コールバックやトークン更新時にブラウザから送信されません。`SECRET_KEY` を変更する場合は、既存の暗号化データへの影響を確認し、必要に応じて `scripts/reencrypt_oauth_secrets.py` を利用してください。

## セキュリティモデル

認証にはパスワード、任意または必須設定可能な TOTP MFA、短命の再認証トークン、JWT セッション失効を使用します。ログイン、MFA 検証、ダウンロードチケット発行にはレート制限が適用されます。管理操作とサーバー操作は権限キーおよびサーバースコープで認可され、コンソール書き込み、ファイル書き込み、Discord 管理などは独立した権限として扱われます。

ファイル操作では、ユーザー入力を `pathlib.Path.resolve()` と `relative_to()` で検証し、サーバーディレクトリ外への逸脱を拒否します。ZIP、TAR、7z の展開ではアーカイブ内パスを検証し、TAR のシンボリックリンクおよびハードリンクを拒否します。単体ファイルのダウンロードは Bearer トークンを URL に埋め込まず、認可済みリクエストから発行した 60 秒有効・ワンタイムのチケットを使用します。

インターネットへ公開する場合は、アプリケーションを直接公開せず、HTTPS を終端するリバースプロキシ、ファイアウォール、強固な管理者パスワード、限定した CORS オリジンを併用してください。内蔵 SFTP を外部公開する場合も、ポート制限と OS 側のアクセス制御を設定します。

## 多言語対応

辞書は `data/lang/ja_JP.json` と `data/lang/en_US.json` に配置されています。新しい画面や API メッセージを追加する場合は、表示文言をソースへ直接記述せず、両方の辞書へ同じキーを追加して `useI18n()` または既存の通知翻訳機構から参照してください。バックエンドの通知・エラーは `i18n:` キー形式で返すことで、フロントエンド側の言語設定に応じて表示されます。

## 開発者向けコマンド

```bash
# バックエンド構文確認
python3 -m compileall -q backend

# フロントエンド依存関係、lint、production build
cd frontend
npm ci
npm run lint
npm run build
```

バックエンドはプロジェクトルートを作業ディレクトリとして実行します。Python の依存関係は通常 `backend/requirements.txt`、Termux では `backend/requirements-termux.txt` を使用します。CI の静的解析設定は `pyproject.toml` と `.github/workflows/lint.yml` にあります。

## ドキュメント

- [Logging & Audit Architecture](docs/logging.md): 責務別ログディレクトリ構成（`app` / `client` / `tasks` / `audit` / `instances` / `server` / `archive`）、5段階ログレベル設定、過去ログ自動 zip 圧縮、および監査ログの仕様。
- [OSS Licensing Guide](docs/licensing.md) ([English](docs/licensing.en.md)): 第三者 OSS ライセンス情報の自動抽出・バリデーション手順。
- [Yumekawa Design System](DESIGN.md) / [AI Agent Guidelines](AGENTS.md): UI デザインシステム規約および AI コーディングエージェント向け遵守事項。

## ライセンス / OSS Attribution

本ソフトウェアは `data/license/` に同梱されるライセンス情報が示す多数の第三者 OSS を利用しています。各 OSS のライセンス条文および NOTICE は以下の JSON を参照してください。

- `data/license/node-licenses.json` — フロントエンド (Node.js) 依存パッケージ
- `data/license/python-licenses.json` — バックエンド (Python、Termux 要件含む) 依存パッケージ

依存関係の追加・更新後の再生成手順、出力スキーマ、バリデーション、トラブルシューティングは、開発者向けドキュメント **[docs/licensing.md](docs/licensing.md)** ([English](docs/licensing.en.md)) を参照してください。

```bash
cd frontend
npm run licenses   # ライセンス JSON の再生成 + バリデーション
```

## ディレクトリ構成

```text
sector-tail/
├── backend/
│   ├── main.py                 FastAPI アプリ、lifespan、ルーター登録
│   ├── core/                   設定、認証、暗号、ログ、OS 判定
│   ├── routers/                REST / WebSocket API
│   ├── services/               Minecraft、バックアップ、通知、SFTP 等の業務ロジック
│   ├── database.py             SQLite 初期化と軽量マイグレーション
│   ├── models.py               SQLAlchemy モデル
│   └── requirements*.txt       OS 別 Python 依存関係
├── frontend/
│   ├── src/app/                Next.js App Router のページ
│   ├── src/components/         再利用可能な UI コンポーネント
│   ├── src/contexts/            認証、設定、i18n のコンテキスト
│   ├── src/hooks/              API 操作と状態管理のフック
│   └── src/lib/api.ts          API クライアント
├── data/lang/                  日本語・英語の辞書
├── deploy/                     Ubuntu systemd ユニット
├── setup-*.sh / setup-*.ps1    OS 別セットアップ
├── start-*                    OS 別開発・本番起動
└── .env.example                環境変数テンプレート
```

## LAN 内の他端末からのアクセス (ポート要件)

LAN 内の別端末 (スマートフォン・他の PC 等) から `http://<サーバーの IP>:3000` でアクセスする場合のポート要件は次の通りです。フロントエンド (Next.js) が `/api/*` をバックエンドへ同一オリジンプロキシするため、基本動作に必要なのは 3000 番のみです。

| ポート | 用途 | 開放 |
|---|---|---|
| 3000 | Web UI + REST API (Next.js がバックエンドへプロキシ) | 必須 |
| 11443 | コンソール画面の WebSocket 直結 / バックエンド直接アクセス | 任意 (未開放時はコンソールが自動的に HTTP ポーリングモードで動作します) |
| 2222 | 内蔵 SFTP | SFTP 利用時のみ |

ファイアウォール設定例:

- **Windows (管理者 PowerShell)**: `New-NetFirewallRule -DisplayName "SectorTail Web" -Direction Inbound -Protocol TCP -LocalPort 3000 -Action Allow`
- **Ubuntu (ufw)**: `sudo ufw allow 3000/tcp` (コンソールのリアルタイム性を最大にする場合は `sudo ufw allow 11443/tcp` も追加)
- **Termux**: 同一 LAN 内であれば通常は追加設定不要です

## ライセンス

本プロジェクトは **GNU General Public License v3.0 以降 (GPL-3.0-or-later)** の下で公開されています。
詳細はリポジトリ直下の [LICENSE](LICENSE) ファイルをご確認ください。

Copyright © 2026 SectorSky.

## コントリビューション

本プロジェクトへの貢献については、[CONTRIBUTING.md](CONTRIBUTING.md) をご確認ください。
不具合報告や機能提案などの Issues を歓迎しています。コードの Pull Request については著作権一元管理方針に基づき、原則としてマージを行わずクローズした上でメンテナによる独立した独自再実装として取り扱われます。

## デザインシステム (Yumekawa Design System)

本リポジトリは **SectorTail Yumekawa Design System v1.0.0** を採用しています。UI に関わる変更の前に必ず `DESIGN.md` と `frontend/src/app/globals.css` を確認してください。

| ファイル | 役割 |
|---|---|
| `DESIGN.md` | デザインの唯一の正規情報源 (YAML フロントマター = 機械可読トークン定義) |
| `AGENTS.md` | AI コーディングエージェント向けデザイン遵守指示書 |
| `docs/design-tokens.json` | デザイントークンの機械可読版 (DESIGN.md / globals.css と常に同一内容を維持) |
| `frontend/src/app/globals.css` | `@theme` トークンと共通クラス (`.card-puffy` / `.btn-puffy` 等) の実装 |
| `frontend/src/lib/designTokens.ts` | recharts / Monaco Editor 等、HEX 必須ライブラリ向けのトークン HEX ミラー |
| `scripts/check_design.py` | デザイン一貫性リンター (`python3 scripts/check_design.py` で HEX 直書き等を検出) |
| `.github/workflows/design-lint.yml` | CI ワークフロー (導入初期は `continue-on-error` で警告運用 → 棚卸し後に必須化) |

ルール要点: HEX・色名の直書き禁止 (Minecraft カラーコード / Discord ブランド色等の外部固定色のみ `design-allow` 理由コメント付きで許可)、`dark:` バリアント必須、UI テキストは `data/lang/ja_JP.json` / `en_US.json` の i18n キー経由 (ハードコード禁止)。

### ブランドアセット

| ファイル | 用途 |
|---|---|
| `frontend/public/images/logo.svg` | 公式ロゴ (起動スプラッシュ / ログイン画面 / 空状態 / スピナー等) |
| `frontend/public/images/icon-pwa.svg` | PWA・favicon アイコン (logo.svg を maskable セーフゾーン内に配置した派生) |

ロゴ更新時は `logo.svg` を差し替え、`icon-pwa.svg` も同じ変更セットで再生成してください。
