# システム更新・配布パッケージ・ロールバックガイド (`docs/ja/updating-and-rollback.md`)

> **Language / 言語**: [English](../en/updating-and-rollback.md) | **日本語**

本ガイドでは、SectorTail のバージョン正本管理（SSOT）、配布アーカイブと SBOM 成果物、オンライン／オフライン ZIP／Docker 更新フロー、保護対象データの隔離境界、および CLI 緊急ロールバック手順を定めます。

---

## 1. バージョンの Single Source of Truth (`data/app-info.json`)

製品名、バージョン番号、著作権、ライセンスメタデータの唯一の正本は [data/app-info.json](../../data/app-info.json) です。`frontend/package.json`、`frontend/package-lock.json`、`frontend/public/manifest.json`、`frontend/src/lib/appInfo.generated.json`、`pyproject.toml` を直接手編集しないでください。

```bash
# 1. data/app-info.json を更新したあと同期スクリプトを実行:
node frontend/scripts/sync-app-info.js

# 2. SSOT ターゲット群の同期整合性を検証（package-lock.json を含め最大 10 ファイルを検査・標準出力は 9 targets 表記）:
python3 scripts/check_app_info_sync.py
```

---

## 2. GitHub Releases とサプライチェーン成果物

`v*.*.*` タグのプッシュで実行される [.github/workflows/release.yml](../../.github/workflows/release.yml) は、全自動テスト・静的監査・ライセンス検査に合格した上で以下を生成・公開します:
- `SectorTail-v<version>.zip`: [update_archive.py](../../backend/services/update_archive.py) の `build_release_archive` により生成されたクリーン配布 ZIP（テストコード、`AGENTS*.md`、`DESIGN*.md`、`docs/release/`、`docs/assets/screenshots/`、生成済み `sw*.js*`、開発用一時ファイルを除外）。
- `SectorTail-v<version>.zip.sha256` および `SHA256SUMS.txt`: 配布物の SHA-256 チェックサム。
- `SectorTail-v<version>.python.sbom.cdx.json` および `SectorTail-v<version>.node.sbom.cdx.json`: CycloneDX 1.6 JSON 形式のソフトウェア部品表（SBOM）。

---

## 3. オンライン・オフライン ZIP・Docker コンテナでの更新方式

- **オンライン更新 (`/admin/update`, `GET /api/system/update/check` -> `POST /api/system/update/apply`)**: `GITHUB_REPO` から最新リリースを取得し、**SHA-256 ダイジェストを必須検証**（`<archive>.sha256` または `SHA256SUMS.txt` / `SHA256SUM.txt` が不在・不一致時は `HTTP 400` `i18n:update.checksum_missing` で安全停止）した上で現行コード（`app_code.zip`）と SQLite DB（`sectortail.db.bak`）を `data/update_backups/` へ退避し、クリーン同期・ビルドを経て終了コード `42` で `start-*-prod` / `systemd` による再起動を実行します。
- **コンテナモード保護 (`SECTOR_TAIL_CONTAINER`)**: Docker コンテナ内部（`SECTOR_TAIL_CONTAINER=1` または `/.dockerenv` 検出時）では、アプリ内自己書き換え更新およびロールバック API は安全のため **HTTP `409`**（`i18n:update.container.blocked_error`）を返します。同梱 `docker-compose.yml`（ローカルビルド構成）では `git pull && docker compose up -d --build`（自前レジストリ利用時は `docker compose pull && docker compose up -d`）で更新してください。
- **オフライン環境での手動 ZIP 更新 (`POST /api/system/update/inspect-zip` -> `POST /api/system/update/apply-zip`)**:
  1. インターネット接続端末で `SectorTail-v<version>.zip` と `.sha256` を取得し、チェックサム検証済みの ZIP を対象ホストへ持ち込みます。
  2. `/admin/update` からアップロードします（既定サイズ上限 `UPDATE_MAX_ZIP_SIZE_MB=250`）。
  3. 適用前に `backend/requirements*.txt` と `frontend/package*.json` の SHA-256 を比較し、変化がなければ `pip install` と `npm install` をスキップしてオフライン環境でも直接リビルドします。

> [!IMPORTANT]
> 新規の Python パッケージや npm パッケージが追加されたバージョンを完全オフライン環境へ適用する場合は、事前に接続環境でホイール／npm キャッシュを準備するかセットアップを更新してください（依存解決に失敗した場合は変更前スナップショットへ自動ロールバックされます）。

---

## 4. 更新ホワイトリストとユーザーデータの厳格保護

[update_archive.py](../../backend/services/update_archive.py) は必須コアファイル（`backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`）の存在検証、ZipSlip・絶対ドライブパス・Symlink 拒否、`2 GiB` 展開上限チェックを行った上で、以下を厳密に分離します:

| 分類 | 対象パス | 更新時の扱い |
|---|---|---|
| **同期対象プログラムコード (`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`)** | **アーカイブ全対象 (`APP_CODE_TARGETS`)**: `backend/`, `frontend/{src,public,scripts}/`, `data/{lang,license}/`, `scripts/`, `deploy/`, `docs/`（`docs/release/`, `docs/assets/screenshots/`, `backend/tests/`, `frontend/{src/__tests__,e2e}/`, `AGENTS*.md`, `DESIGN*.md`, `sw*.js*` 除外）＋ ルート各種ファイル（`.env.example`, `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, `setup-*`, `start-*`, `rollback.*`, `README*`, `LICENSE`, `NOTICE` 等）<br>**クリーン削除対象 (`CLEAN_SYNC_DIRS`)**: `frontend/{src,public,scripts}`, `backend/{core,routers,services}`, `data/{lang,license}` | 検証済みアーカイブ内容で上書き更新（不要ファイルの自動削除は `CLEAN_SYNC_DIRS` 範囲内のみ実施） |
| **絶対保護対象データ (`PROTECTED_REL_*`)** | `.env`, `.env.local`, `.env.production`, `data/initial_admin_password.txt`, `data/update_backups/`, `data/update_staging/`, `servers/`, `backups/`, `data/java/`, `java_runtimes/`, `logs/`, `.venv/`, `venv/`, `backend/{.venv,venv}/`, `frontend/{node_modules,.next,tsconfig.tsbuildinfo,public/sw*.js*,public/swe-worker-*.js*}`, `data/sftp_host_key`, `data/config/executable_allowlist.json`, カスタム `data/lang/*.json`, SQLite DB (`data/sector_tail.db*`) | **スナップショット走査および上書き対象から完全除外** |

---

## 5. 緊急 CLI ロールバック（完全オフライン復旧）

万一更新後に Web UI が起動しない場合でも、Git 非依存で [scripts/rollback_update.py](../../scripts/rollback_update.py) のラッパーを実行することで `data/update_backups/` 内の直近保持スナップショットから復旧できます（直近数世代を保持）:

```bash
# Ubuntu / Linux / Termux
bash rollback.sh --list                 # 利用可能なバックアップ世代を一覧表示
bash rollback.sh                        # 最新世代のコード＋DB復元＋再ビルド
bash rollback.sh --no-db                # 現行 DB を維持したままプログラムコードのみ復元
bash rollback.sh --backup-id <id> --skip-build
```

```bat
REM Windows (コマンドプロンプト)
rollback.bat --list
rollback.bat
```
