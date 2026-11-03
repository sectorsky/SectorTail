# SectorTail 設定管理アーキテクチャ仕様書 (CONFIGURATION.md)

本仕様書は、SectorTail におけるバックエンドおよびフロントエンドの設定管理体系、初期化手順、値の優先順位、バリデーションルール、Single Source of Truth (SSOT) の整合性保証、およびセキュリティ規約を定義するものです。

---

## 1. 設定管理の基本方針とアーキテクチャ

SectorTail では、以下の 4 大原則に基づいて設定値を管理・運用します。

1. **Single Source of Truth (SSOT) の徹底**:
   - アプリケーション基本情報（製品名 `SectorTail`、バージョン、著作権、ライセンス定義など）の正本は **`data/app-info.json`** ただ 1 箇所です。
   - `.env` や `.env.example` に `APP_NAME` や `APP_VERSION` を定義することは禁止されており、バックエンド・フロントエンド双方が `data/app-info.json` から値を直接または自動同期経由で参照します。
2. **環境変数テンプレート (`.env.example`) と実行時設定 (`.env`) の責務分離**:
   - リポジトリにコミットされる正本テンプレートは `.env.example` です。
   - 実行時設定である `.env` は `.gitignore` によりバージョン管理から除外され、セットアップスクリプトや起動スクリプトの初動によって安全に自動初期化されます。既存の `.env` が存在する場合は絶対に上書きされません。
3. **機密情報の完全隔離**:
   - フロントエンドへ露出する環境変数は `NEXT_PUBLIC_*` プレフィックスに厳密に制限されます。
   - `SECRET_KEY` や各種パスワード、認証トークンなどの秘密情報を `NEXT_PUBLIC_*` に定義してはなりません。
4. **クロスプラットフォーム完全同一動作**:
   - Windows (PowerShell / cmd.exe)、Ubuntu (汎用 Linux bash / systemd)、および Android Termux (POSIX bash) のすべての対象環境で、設定のロード・初期化・バリデーションが同一の結果をもたらします。

---

## 2. 設定ファイルの構成と関係性

```mermaid
flowchart TD
    SSOT["正本: data/app-info.json\n(名称, バージョン, ライセンス)"] -->|起動時読み込み| BackendConfig["backend/core/config.py\n(Settings モデル)"]
    SSOT -->|scripts/sync-app-info.js| GeneratedAppInfo["frontend/src/lib/appInfo.generated.json"]
    GeneratedAppInfo -->|インポート| FrontendUI["フロントエンドコンポーネント & フッター"]

    EnvExample[".env.example (テンプレート)"] -->|scripts/init_env.py\n(SECRET_KEY 自動生成)| EnvActual[".env (実行時環境変数)"]
    EnvActual -->|pydantic-settings| BackendConfig
    EnvActual -->|frontend/scripts/run-next.js| FrontendServer["Next.js サーバー (process.env)"]

    BackendConfig -->|リンター検証| CheckConfig["scripts/check_config.py"]
    EnvExample -->|網羅性 & 形式検証| CheckConfig
```

---

## 3. 設定値の優先順位 (Precedence Order)

設定値は、以下の優先順位（上が最優先）で評価・解決されます。

1. **OS / コンテナ / シェルのプロセス環境変数** (`export KEY=val`, `set KEY=val`)
2. **プロジェクトルート直下の `.env` ファイル** (`pydantic-settings` / `dotenv`)
3. **Pydantic `Settings` モデルに定義された既定値** (`backend/core/config.py`)
4. **SSOT ファイルからの補完値** (`data/app-info.json`)

※ バックエンド起動時、カレントディレクトリに依存しないよう `_PROJECT_ROOT / ".env"` の絶対パスで解決されます。

---

## 4. バックエンド設定項目一覧 (`backend/core/config.py`)

| 設定変数名 | 型 | 既定値 | 許可範囲・書式 | 説明 |
|---|---|---|---|---|
| `APP_HOST` | `str` | `"0.0.0.0"` | IPアドレス/ホスト名 | バックエンド API のバインドアドレス |
| `APP_PORT` | `int` | `11443` | `1` 〜 `65535` | バックエンド API のリッスンポート |
| `APP_DEBUG` | `bool` | `False` | `true` / `false` | デバッグモード。`false` 時は Swagger 非公開・プレースホルダー秘密鍵拒否 |
| `SECRET_KEY` | `str` | ランダム生成値 | 32文字以上の安全な文字列 | 暗号化・JWT署名キー。既知プレースホルダーでの本番起動は不可 |
| `PROXY_TRUSTED_HOSTS` | `str` | `"127.0.0.1,::1"` | カンマ区切り IP | X-Forwarded-* ヘッダーを信頼するリバースプロキシの IP アドレス |
| `JWT_ALGORITHM` | `str` | `"HS256"` | アルゴリズム名 | JWT 署名方式 |
| `JWT_EXPIRE_MINUTES` | `int` | `1440` | `> 0` | アクセストークンの有効期間 (分) |
| `MFA_ISSUER_NAME` | `str` | `"SectorTail"` | 任意の文字列 | MFA (TOTP) アプリに表示される発行者名。未設定時は SSOT アプリ名 |
| `MFA_PENDING_TOKEN_TTL_MINUTES` | `int` | `5` | `> 0` | MFA 入力待ち一次トークンの有効期間 (分) |
| `REAUTH_TOKEN_TTL_MINUTES` | `int` | `5` | `> 0` | 高危険操作時の再認証トークン有効期間 (分) |
| `GRANT_EXPIRY_CHECK_INTERVAL_SECONDS` | `int` | `60` | `> 0` | 期限付き権限の失効チェック周期 (秒) |
| `GRANT_EXPIRY_NOTIFY_MINUTES` | `int` | `60` | `> 0` | 権限失効前の事前通知送信閾値 (分) |
| `DATABASE_URL` | `str` | `sqlite+aiosqlite:///./data/sector_tail.db` | 接続 URI | DB接続先。`sqlite:///` は自動的に `sqlite+aiosqlite:///` へ正規化 |
| `CORS_ORIGINS` | `Union[str, List[str]]` | ローカルオリジン | カンマ区切りまたはリスト | 許可オリジン。本番は完全な URL をカンマ区切りで明示 |
| `SFTP_HOST` | `str` | `"0.0.0.0"` | IPアドレス/ホスト名 | 組み込み SFTP サーバーのバインドアドレス |
| `SFTP_PORT` | `int` | `2222` | `1` 〜 `65535` | 組み込み SFTP サーバーのリッスンポート |
| `DISCORD_BOT_TOKEN` | `str` | `""` | 任意文字列 | Discord Bot 連携トークン (任意) |
| `DISCORD_GUILD_ID` | `str` | `""` | 任意文字列 | Discord 連携ギルド ID (任意) |
| `CURSEFORGE_API_KEY` | `str` | `""` | 任意文字列 | CurseForge API キー (任意) |
| `GITHUB_REPO` | `str` | `"sectorsky/SectorTail"` | `owner/repo` | システム更新確認先の GitHub リポジトリ |
| `GITHUB_API_BASE_URL` | `str` | `"https://api.github.com"` | 完全な URL | GitHub REST API のベースエンドポイント |
| `GITHUB_TOKEN` | `str` | `""` | 任意文字列 | レート制限緩和・プライベート取得用 GitHub PAT (任意) |
| `UPDATE_CHECK_CACHE_TTL` | `int` | `7200` | `>= 0` | 更新確認結果のインメモリキャッシュ秒数 (既定 2時間) |
| `UPDATE_MAX_ZIP_SIZE_MB` | `int` | `250` | `>= 1` | オフライン手動更新 ZIP の最大許可容量 (MB) |
| `SERVERS_DIR` | `str` | `"./servers"` | ディレクトリパス | Minecraft サーバー実データ保存先 |
| `BACKUP_DIR` | `str` | `"./backups"` | ディレクトリパス | バックアップアーカイブ保存先 |
| `JAVA_DIR` | `str` | `"./java_runtimes"`| ディレクトリパス | Java ランタイム保存先 |
| `DATA_DIR` | `str` | `"./data"` | ディレクトリパス | 永続アプリケーションデータ保存先 |
| `BACKUP_MAX_COUNT` | `int` | `10` | `> 0` | サーバーごとの自動バックアップ保持世代数 |
| `METRICS_INTERVAL_SECONDS` | `int` | `10` | `> 0` | リソースメトリクス収集間隔 (秒) |
| `METRICS_RETENTION_DAYS` | `int` | `30` | `> 0` | メトリクスデータの保持期間 (日) |
| `IMPORT_CHUNK_SIZE_BYTES` | `int` | `8388608` | `> 0` | インポートアップロード時のチャンクサイズ (8MiB) |
| `IMPORT_FOLDER_PARALLEL` | `int` | `6` | `> 0` | フォルダインポート時の並列チャンク数 |
| `IMPORT_MAX_SESSIONS` | `int` | `3` | `> 0` | 同時進行可能なインポートセッション上限数 |
| `IMPORT_MAX_EXTRACT_BYTES` | `int` | `214748364800` | `> 0` | 展開後合計サイズ上限 (既定 200GB) |
| `IMPORT_MAX_COMPRESSION_RATIO` | `int` | `100` | `> 0` | Zip Bomb 検知のための圧縮率閾値 (倍率) |
| `IMPORT_DECLARE_TOLERANCE_PERCENT` | `int` | `110` | `> 0` | 事前申告容量に対する超過許容パーセント |
| `IMPORT_INTERRUPT_MINUTES` | `int` | `30` | `> 0` | アップロード中断判定の無通信時間 (分) |
| `IMPORT_COMPLETED_RETENTION_DAYS` | `int` | `7` | `> 0` | 完了・失敗セッションの保持期間 (日) |
| `IMPORT_GC_INTERVAL_SECONDS` | `int` | `60` | `> 0` | インポート GC の実行間隔 (秒) |
| `IMPORT_PORT_SCAN_LIMIT` | `int` | `200` | `> 0` | インポート時空きポート探索の走査上限 |
| `IMPORT_UPLOAD_RATE_LIMIT_BYTES` | `int` | `0` | `>= 0` | アップロード帯域制限 (バイト/秒。0 = 無制限) |
| `SSL_CERTFILE` | `str` | `""` | ファイルパス | SSL 証明書パス (任意。終端を直接行う場合) |
| `SSL_KEYFILE` | `str` | `""` | ファイルパス | SSL 秘密鍵パス (任意) |
| `LOG_LEVEL` | `str` | `"INFO"` | DEBUG/INFO/WARN/ERROR/FATAL | 5段階のログレベル制御 |
| `LOG_DIR` | `str` | `"logs"` | ディレクトリパス | 責務別ログ出力先ルートディレクトリ |
| `LOG_RETENTION_DAYS` | `int` | `14` | `>= 0` | ログローテーション・過去ログ zip 保持日数 |
| `LOG_MAX_BYTES` | `int` | `10485760` | `>= 0` | ログファイル 1 件あたりの最大バイト数 (10MB) |

---

## 5. フロントエンド設定項目一覧 (`frontend/`)

| 設定変数名 | 参照場所 | 既定値 | 説明 |
|---|---|---|---|
| `FRONTEND_PORT` | `run-next.js` / CLI | `3000` | Next.js サーバーのリッスンポート |
| `FRONTEND_HOST` | `run-next.js` / CLI | `0.0.0.0` | Next.js サーバーのバインドアドレス |
| `NEXT_ALLOWED_ORIGINS` | `next.config.js` | `localhost,127.0.0.1` | Next.js HMR 開発時のクロスオリジンアクセス許可ホスト |
| `NEXT_PUBLIC_LOG_LEVEL` | `@/lib/logger` | `"INFO"` | ブラウザ側クライアントロガーの出力閾値 |
| `NEXT_PUBLIC_API_URL` | `@/lib/api` | `""` (相対パス `/api`) | 外部ドメインや別ポートで API を直叩きする場合のベース URL |
| `NEXT_PUBLIC_WS_URL` | `@/lib/api` | `""` (自動判定) | コンソール WebSocket の直接接続先 URL |

> [!CAUTION]
> **NEXT_PUBLIC_* のセキュリティ原則**
> `NEXT_PUBLIC_` プレフィックスの付いた環境変数は、Next.js のビルド時にクライアント JavaScript バンドル内に平文で固化されます。
> パスワード、API キー、秘密鍵、トークンなどの機密情報を絶対に `NEXT_PUBLIC_` に含めてはなりません。
> 自動リンター `scripts/check_config.py` が機密パターンの混入を常時監視しています。

---

## 6. 初期セットアップと `.env` の自動生成 (`scripts/init_env.py`)

本リポジトリでは、初回のクローン時または初回起動時に `.env` を安全に自動生成するユーティリティスクリプトを提供しています。

```bash
# 手動での初期化実行 (Windows / Ubuntu / Termux 共通)
python3 scripts/init_env.py
```

### 動作仕様:
1. プロジェクトルートに `.env` が存在しない場合、`.env.example` を読み込みます。
2. `secrets.token_urlsafe(48)` を用いて 64 文字の暗号学的に安全なランダム文字列を生成し、`SECRET_KEY` 行のプレースホルダーを置換して `.env` を新規作成します。
3. **既存の `.env` が既に存在する場合は、絶対に上書きや変更を行わずそのまま保護します (完全な冪等性)。**
4. セットアップスクリプト (`setup-ubuntu.sh`, `setup-termux.sh`, `setup-windows.ps1`) および各起動スクリプトの先頭で自動的に呼び出されます。

---

## 7. 設定管理整合性リンター (`scripts/check_config.py`)

リポジトリの設定管理が健全に保たれているかを自動検証するリンターです。GitHub Actions CI (`lint.yml`) およびプリコミット検証で実行されます。

```bash
python3 scripts/check_config.py
```

### 主な検査項目:
1. **SSOT 違反検知**: `data/app-info.json` が正本である `APP_NAME` や `APP_VERSION` が `.env.example` に重複定義されていないこと。
2. **網羅性検知**: `Settings` モデルに定義されたすべての設定変数が `.env.example` にアクティブまたはコメントアウト形式で記載されていること。
3. **未知の設定検知**: `.env.example` に書かれた設定値が、バックエンドまたはフロントエンドのコードで実際に認知されていること。
4. **秘密情報漏洩検知**: `NEXT_PUBLIC_*` に `SECRET`, `PASSWORD`, `PRIVATE`, `TOKEN` 等の機密単語が含まれていないこと。
5. **名称統一検知**: `.env.example` や設定ファイル内に旧表記 `Sector-Tail` が残存していないこと。
