# リリース手順・プログラム更新・オフライン手動更新・ロールバック仕様書

> [English version](./releasing.en.md)

本ドキュメントは、公式リポジトリ（`https://github.com/sectorsky/SectorTail`）におけるリリース手順、バージョン管理の Single Source of Truth（SSOT）、配布アーカイブ仕様、オンライン／オフライン環境での更新仕組み、および緊急ロールバック手順をまとめた開発者・運用者・AIエージェント向け仕様書です。

---

## 1. バージョンの Single Source of Truth（SSOT）

SectorTail のアプリケーションバージョン・名称・著作権・ライセンス定義の正本は **`data/app-info.json` ただ1箇所** です。

### バージョン更新時の必須手順

バージョン番号（例: `"0.0.1"` ➔ `"0.2.0"`）を変更する際は、`frontend/package.json` 等を直接手編集せず、必ず以下の順序で同期・検証を実行してください。

```bash
# 1. data/app-info.json の "version" を更新する

# 2. フロントエンド側の package.json および生成ファイルへ同期する
node frontend/scripts/sync-app-info.js

# 3. SSOT 整合性チェックスクリプトを実行する (不一致があれば非ゼロ終了)
python3 scripts/check_app_info_sync.py

# 4. デザイン規約チェックおよびバックエンド静的解析を実行する
python3 scripts/check_design.py
uvx ruff@0.17 check backend scripts/rollback_update.py
```

---

## 2. GitHub Releases 公開手順と自動パッケージング

SectorTail のユーザー環境には `.git` ディレクトリや `git` コマンドが存在しないことを前提としています。更新配布は GitHub Releases に添付されるクリーンな ZIP アーカイブ（`SectorTail-v{version}.zip`）を介して行われます。

### リリース発行フロー

1. 上記 SSOT 手順に従い `data/app-info.json` を更新し、同期結果（`frontend/package.json`, `frontend/src/generated/app-info.json` 等）をコミットして `main` ブランチへマージします。
2. サードパーティ依存パッケージを追加・更新した場合は `docs/licensing.md` に従い OSS ライセンス JSON（`data/license/`）も再生成します。
3. バージョンと一致する `v*.*.*` タグを作成して push します：
   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```
4. GitHub Actions（`.github/workflows/release.yml`）が自動起動し、以下を実行します：
   - Git タグ名（`v0.2.0`）と `data/app-info.json` の `"version"`（`0.2.0`）の完全一致検査
   - `sync-app-info.js` / `check_app_info_sync.py` / `check_design.py` / `ruff` の全自動検証
   - ホワイトリスト対象ファイルのみを収録したクリーンな `SectorTail-v{version}.zip` および `SectorTail-v{version}.zip.sha256` の生成・自己検査
   - GitHub Release の自動作成とアセット添付

---

## 3. 配布アーカイブ `SectorTail-v{version}.zip` の仕様

### 必須コアファイル（アーカイブ検査条件）

更新システムは ZIP 展開前に全エントリを検査します（単一トップフォルダ `SectorTail-v{version}/` の自動アンラップに対応）。以下の **3ファイルすべて** が存在しない ZIP（Modpack や無関係な ZIP 等）は即座に拒否・削除されます：

- `backend/main.py`
- `frontend/package.json`
- `data/app-info.json`

あわせて Zip Slip（`..` や絶対パス、シンボリックリンク、破損エントリ）を含むアーカイブも事前検査で拒否されます。

### ホワイトリスト対象（`APP_CODE_TARGETS`）

アップデート時のバックアップ（`app_code.zip`）および配布アーカイブには、以下のプログラムファイルのみが含まれます：

- **ディレクトリ**:
  - `backend/`（`__pycache__/`, `*.pyc`, `.pytest_cache/`, `.venv/`, `venv/`, `*.db` 等は除外）
  - `frontend/src/`, `frontend/public/`, `frontend/scripts/`
  - `data/lang/`, `data/license/`（※ `data/` 全体は対象外）
  - `scripts/`, `deploy/`, `docs/`
- **単一ファイル**:
  - `frontend/package.json`, `frontend/package-lock.json`, `frontend/next.config.js`, `frontend/tsconfig.json`, `frontend/postcss.config.js`, `frontend/eslint.config.mjs`, `frontend/next-env.d.ts`（※ `tsconfig.tsbuildinfo` は除外）
  - `data/app-info.json`, `data/config/executable_allowlist.default.json`
  - ルート直下の設定・起動・復旧スクリプト一式（`pyproject.toml`, `uv.lock`, `README.md`, `LICENSE`, `CONTRIBUTING.md`, `AGENTS.md`, `DESIGN.md`, `.env.example`, `setup-*.sh`, `setup-windows.ps1`, `start-*.sh`, `start-*.bat`, `rollback.sh`, `rollback.bat`）

### 絶対保護対象（バックアップ走査・上書きから完全除外）

以下のユーザーデータ・実行環境には一切触れず、走査・コピーも行いません（数 MB・数秒での超軽量スナップショットを保証）：

- Minecraft サーバーデータ一式（`servers/`, ワールド、JAR、Mod、プラグイン）、サーバーバックアップ（`backups/`）
- インストール済み Java ランタイム（`data/java/`, `java_runtimes/`）
- ユーザー環境設定（`.env`, `data/config/executable_allowlist.json`, `data/sftp_host_key`）
- 管理用 SQLite DB 本体（コード同期からは除外し、別途 SQLite `backup()` API で `sectortail.db.bak` として安全にオンライン退避）
- Python 仮想環境（`.venv/`, `venv/`）、Node パッケージ（`frontend/node_modules/`）、ビルド生成物（`frontend/.next/`, `frontend/tsconfig.tsbuildinfo`）、ログ（`logs/`）

---

## 4. スマートビルドとオフライン環境での手動 ZIP 更新

### スマート依存関係ビルド（オフライン失敗防止）

更新適用時、更新前後の以下のファイルハッシュ（SHA-256）を比較します：

1. **Python 依存関係**: `backend/requirements.txt`（Termux 環境では `backend/requirements-termux.txt`）の SHA-256 が同一であれば **`pip install` をスキップ** します。変化がありオフライン等で `pip install` が失敗した場合も、既存環境で全パッケージがインポート可能か検証し、満たされていれば続行・不足していれば自動ロールバックします。
2. **Node 依存関係**: `frontend/package-lock.json` および `frontend/package.json` の SHA-256 が同一かつ `frontend/node_modules/` が存在すれば **`npm install` をスキップ** し、外部通信を一切行わずに `node frontend/scripts/sync-app-info.js` と `NEXT_TELEMETRY_DISABLED=1 npm run build` へ直接進みます。

### オフライン環境（クローズドネットワーク）での手動更新手順

1. インターネットに接続できる別端末で、GitHub Releases（`https://github.com/sectorsky/SectorTail/releases`）から `SectorTail-v{version}.zip` をダウンロードします。
2. USB メモリや LAN 経由で、SectorTail 管理画面へアクセスできる端末に `.zip` ファイルを持ち込みます。
3. 管理画面のシステム更新ページ（または API `POST /api/system/update/inspect-zip` ➔ `POST /api/system/update/apply-zip`）へ `.zip` をアップロードして事前検査を実行し、表示されたバージョンを確認して更新を適用します。
4. 更新完了から 3 秒後に Backend が終了コード **`42`** で終了し、本番起動スクリプト（`start-ubuntu-prod.sh` / `start-termux-prod.sh` / `start-windows-prod.bat`）が稼働中の Frontend も一旦停止した上で **Backend と Frontend の両方を再起動** し、新しい `.next` ビルドを反映します。

> [!IMPORTANT]
> メジャーアップデート等で新規の Python / npm ライブラリが追加されたバージョンを完全オフライン環境へ適用する場合は、インターネット接続環境で一度セットアップ／依存更新を行うか、事前にホイール・npm キャッシュを配置してください（依存不足時は自動的に元のバージョンへ安全にロールバックされます）。

---

## 5. `.env` 環境変数リファレンス

更新機能に関するすべての設定は `.env` から `backend/core/config.py` 経由で読み込まれます。

| 環境変数名 | デフォルト値 | 説明 |
|---|---|---|
| `GITHUB_REPO` | `sectorsky/SectorTail` | 更新確認先の GitHub リポジトリ（`owner/repo` 形式） |
| `GITHUB_API_BASE_URL` | `https://api.github.com` | GitHub REST API のベース URL（GitHub Enterprise 等にも対応） |
| `GITHUB_TOKEN` | `""`（空文字） | 任意。設定時のみ `Authorization: Bearer <token>` を付与し API レート制限を緩和（ログには一切出力されません） |
| `UPDATE_CHECK_CACHE_TTL` | `7200` | 更新確認結果のメモリキャッシュ有効秒数（既定 2 時間） |
| `UPDATE_MAX_ZIP_SIZE_MB` | `250` | 手動アップロードおよびダウンロード可能な更新 ZIP の最大サイズ（MB） |

---

## 6. 緊急ロールバック手順（CLI / オフライン完全対応）

アップデート中のビルド失敗時は自動的に直前のスナップショット（`app_code.zip` + `sectortail.db.bak`）へロールバックされますが、万が一更新後に起動しなくなった場合でも、プロジェクトルートで以下のコマンドを実行するだけで **Git 非依存・完全オフライン** で直前の正常状態へ復旧できます。

### Ubuntu / Linux / Termux

```bash
bash rollback.sh
```

### Windows（コマンドプロンプト / PowerShell）

```bat
rollback.bat
```

### 詳細オプション（`scripts/rollback_update.py`）

`rollback.sh` / `rollback.bat` には以下のオプション引数をそのまま渡すことができます：

- `bash rollback.sh --list`: `data/update_backups/` に保存されている利用可能なバックアップ世代（最大直近 2 世代）を一覧表示
- `bash rollback.sh --no-db`: SQLite データベースは現在のまま維持し、プログラムコードとフロントエンドビルドのみを復元
- `bash rollback.sh --backup-id backup_0.0.1_...`: 特定のバックアップ世代を指定して復元
- `bash rollback.sh --skip-build`: ファイルと DB の復元のみを行い、`npm run build` をスキップ
