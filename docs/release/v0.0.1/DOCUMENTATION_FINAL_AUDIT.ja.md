# SectorTail v0.0.1 最終ドキュメント監査報告書

**Language / 言語**: [English](DOCUMENTATION_FINAL_AUDIT.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. 監査概要と前提制約

- **監査実施日**: `2026-11-28`（Phase 1〜9 の実装・検証・作業ファイルクリーンアップ完了後に実施）
- **監査対象**: 全正式 Markdown ドキュメント、`docs/design-tokens.json`、および `.github/` テンプレート群と、`backend/`、`frontend/`、`scripts/`、`deploy/`、`data/`、`.github/workflows/`、各 OS スクリプトの実ソースとの全項目照合。
- **アプリケーションコード非変更原則**: 本監査ではアプリケーションのソースコード（`backend/core/`, `backend/routers/`, `backend/services/`, `frontend/src/`）・各種スクリプト（`scripts/*.py`, `setup-*`, `start-*`, `rollback.*`）・`.env*`・依存パッケージ・`data/*` には一切変更を加えていません。ソースコード側に起因する軽微な差異・仕様は事実のままドキュメントへ明記し、第 4 章に整理しています。

---

## 2. ソースコード照合結果（11 必須確認項目）

| # | 照合観点 | 判定 | 主な実コード根拠および修正内容 |
|---|---|---|---|
| 1 | **実在機能のみの記載** | **照合・修正済** | スケジューラ v2（次回実行評価・確認ゲート）とアラートルール（`/rules/{id}/dry-run` シミュレータ）の区別、アーカイブ圧縮（`zip`, `tar.gz`）vs 展開（`zip`, `tar.gz`, `tgz`, `7z`, `rar`＋インポート `.tar`）、3D アイソメトリック描画、および `v0.0.1` 既知の制約事項を正確に整合。 |
| 2 | **API パス・HTTP メソッド・仕様** | **照合・修正済** | `42` ルーター（`44` マウント）／`396` `@router.*` ＋ `/api/health` を照合し、`server.console.read`/`write` 権限、`X-Reauth-Token` 対象、WS JSON フレーム形式（`history`/`log`/`server_stopped`/`error`）、`POST /download-ticket` `{path, decrypt, password}`、`/api/metrics/*`・`/api/reports/*`・`/api/v1/import/*` を修正。 |
| 3 | **DB 構造・マイグレーション** | **照合・修正済** | `backend/models.py` の `38` ORM `Base` モデルと `backend/database.py` の冪等な `_ensure_column`＋`_run_migrations` を確認し、`docs/{en,ja}/database.md` から旧 `Alembic` 残存記述を除去。 |
| 4 | **環境変数・キー・既定値** | **照合・修正済** | `backend/core/config.py`・`.env.example` と照合し、`12` 個の `IMPORT_*` 変数（未強制 2 件は §4 明記）、`CORS_ORIGINS` 既定値、`LOG_LEVEL` 文字／数値、`METRICS_RETENTION_DAYS` vs `AppSetting`、境界値（`>0`, `>=0`, `1-65535`）、コンテナ向け `PUID`/`PGID`/`TZ`/`HOST`/`PORT` を統一。 |
| 5 | **対応 OS・バージョン要件** | **照合・修正済** | Python `3.11+`（`pyproject.toml`, `setup-ubuntu.sh`）、Node.js `20.9+`、Java `8/11/17/21/25`、Android Termux 実験的対応（`pkg` OpenJDK `21/23/24/25`, `7zip`, `requirements-termux.txt`, Bedrock/Adoptium 非対応）を実スクリプトと一致させた。 |
| 6 | **導入・起動・停止・更新手順** | **照合・修正済** | `docker-compose.yml` の `.env` 仮 `SECRET_KEY` 優先順位の注意点、`--build` 更新、非 root コンテナでの `PUID`/`PGID`（`user: "0:0"`）、`start-*-prod` の `--ensure-build` と `/api/system/health`（Docker `/api/health` との区別）、`.sha256` 必須検証（欠落時 HTTP `400`）、`PROTECTED_REL_*`、既定同一オリジン WS（ポート `3000` 経由・`11443` 直結は明示環境変数時のみ）を修正。 |
| 7 | **バックアップ・リストア整合** | **照合・修正済** | `10` 種保存先（`ADAPTERS`＋`cifs` エイリアス）、`STENC1` AES-256-GCM＋Argon2id `.enc` 暗号化と旧 Fernet 互換、ローカルパス制限（`BACKUP_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`）、POST チケット復元契約を実コードに一致させた。 |
| 8 | **セキュリティ制約の正確性** | **照合・修正済** | 12 文字パスワード規定、ユーザー単位 `User.mfa_policy`、`LoginLockout`（HTTP login + SFTP）vs `/api/auth/mfa/verify` `10/minute` 制限、無条件ループバック/メタデータ/CGNAT＋Modpack CDN SSRF 遮断（`mod_download_guard.py`）、`FORBIDDEN_JVM_ARG_PREFIXES`＋`@argfile` 禁止、`0600` Ed25519 SFTP 鍵、`30s` WS / `60s` DL チケット寿命、`SECRET_KEY` ローテーション影響範囲を修正。 |
| 9 | **ライセンス・著作権・デザイン資産** | **照合・修正済** | `data/app-info.json`（`0.0.1`, `SectorSky`, `2026`, `GPL-3.0-or-later`）、`LICENSE`、`NOTICE`、`validate-licenses.js` の `ERROR`/`WARN` 判定、`cyclonedx-py`／`cyclonedx-npm` SBOM コマンド、`frontend/public/images/` の実アセット `41` 件（SVG 26＋PNG 15）と `docs/design-tokens.json`（`--radius-5xl`, `--yk-gloss`, `bg-gradient-dark`, `loading-dot`）を一致させた。 |
| 10 | **旧仕様・廃止機能参照の排除** | **照合・修正済** | `docs/release/v0.0.1/` 内に残存していた削除・改名済み旧ファイルへのリンク切れ `86` 箇所をすべてインラインコード表記へ変換して歴史スナップショット注記を付与し、その他文書内の `Alembic` / 存在しない `--verbose` / `/admin/settings` SMTP / 旧 `33` ペア表記等を解消。 |
| 11 | **README・AGENTS 導線の整備** | **照合・修正済** | `README.{md,ja.md}` を 15 推奨項目に合わせて拡充・正確化し、`AGENTS.{md,ja.md}` と `{backend,frontend}/AGENTS.{md,ja.md}` に「最初に読む順序」「作業目的別参照マップ」「既存機能保護」「依存・ライセンス・Mojang 資産規約」を追加。 |

---

## 3. ドキュメント修正および日英同期サマリー

- **`docs/{en,ja}/` 常設ガイド群（17 ペア = 34 ファイル）**: 全ガイド（`getting-started`, `user-guide`, `import-and-backup`, `automation-and-monitoring`, `deployment`, `operations`, `updating-and-rollback`, `troubleshooting-and-faq`, `architecture`, `development`, `api-and-websocket`, `database`, `configuration`, `security-model`, `testing-and-licensing`, `glossary`, `index`）で実コードとの事実照合・日英内容一致を完了。
- **ルートガバナンス＆デザイン定義（7 ペア + `docs/design-tokens.json` + `.github/` テンプレート）**: `DESIGN.{md,ja.md}` と `docs/design-tokens.json` を `globals.css`・実 PNG/SVG 資産に同期し、`SECURITY.{md,ja.md}`・`CHANGELOG.{md,ja.md}`・`CONTRIBUTING.{md,ja.md}`・`CODE_OF_CONDUCT.{md,ja.md}`・`.github/ISSUE_TEMPLATE/bug_report.yml`・`.github/pull_request_template.md` を更新。
- **総合入口（`README.{md,ja.md}`, `AGENTS.{md,ja.md}`, `{backend,frontend}/AGENTS.{md,ja.md}`）**: 同一オリジン WS 経路図・Docker `.env` 注意点・5 ステップ基本操作・システム要件表を整備し、バックエンド／フロントエンド `AGENTS` の `audit.operations` / `logs/audit/operations_YYYY-MM-DD.log` / `update_archive.py` 記述を実コードと一致させた。
- **リリース文書群（`docs/release/v0.0.1/`、10 ペア = 20 ファイル）**: 既存 7 ペアのリンク切れ 86 件を解消し、`AUDIT_EVIDENCE` の列数対称化・`RISK_REGISTER`／`RELEASE_CHECKLIST` の最新化を実施した上で、本最終監査報告書・README 改善報告書・最終文書索引の日英 3 ペア（6 ファイル）を新設。

---

## 4. ソースコード側の残存観察事項（変更禁止方針により未編集）

本タスクではソースコード・スクリプト・設定ファイル・`data/*` を一切変更しない前提のもと監査を行ったため、コード側に起因する以下の軽微な挙動・表記差異をドキュメント反映の上で事実記録として残します:

1. **`docker-compose.yml` と `.env.example` の `SECRET_KEY` 優先順位**: `docker-compose.yml` は `.env` を `env_file` として読み込むため、`.env.example` を `.env` へそのままコピーして `SECRET_KEY=CHANGE_ME_...` を残すと `deploy/docker-entrypoint.sh` の `data/.env` 自動生成を上書きし、起動時検証で拒否されます。（※`README.{md,ja.md}`、`getting-started.{md,ja.md}`、`deployment.{md,ja.md}` に回避手順を明記済み）
2. **実行時未強制の設定キー (`backend/core/config.py`)**: `IMPORT_MAX_SESSIONS` および `IMPORT_UPLOAD_RATE_LIMIT_BYTES` は `Settings` でバリデーション定義されていますが、`v0.0.1` の `import_sessions` / `import_upload` 実行系では制限値を参照していません。（※`configuration.{md,ja.md}`・`import-and-backup.{md,ja.md}` に明記済み）
3. **メトリクス保持期間の参照元**: `metrics_retention.retention_cleanup_loop` は `.env` の `METRICS_RETENTION_DAYS` ではなく、DB の `AppSetting["metrics_retention_days_default"]`（既定 `30`）を参照します。（※`automation-and-monitoring.{md,ja.md}`・`configuration.{md,ja.md}` に明記済み）
4. **静的検査スクリプトの出力文言**:
   - `scripts/check_design.py` 113, 118 行目の警告メッセージは免除条項を `DESIGN.md §9` ではなく `§8` と出力します。
   - `scripts/check_app_info_sync.py` 232 行目は `frontend/package-lock.json` 存在時に実検査 10 ファイルに対して `"All 9 target files"` と表示します。
5. **配布アーカイブ規約の細部 (`backend/services/update_archive.py`)**:
   - `REQUIRED_ARCHIVE_FILES` の必須チェックは `README.md` のみを検査し、`README.ja.md` の同梱・必須検証は `APP_CODE_FILES` と `.github/workflows/release.yml` 側で担保されています。
   - `is_release_excluded_rel_path` がベース名単位で `AGENTS*.md` と `DESIGN*.md` を全ディレクトリ除外するため、`RELEASE_EXCLUDED_REL_PATHS` 上はルート表記のみでも `backend/AGENTS*.md`・`frontend/AGENTS*.md` 含め配布 ZIP から除外される実挙動を確認済みです。

---

## 5. 最終検証結果および未確認事項

最終編集後の自動整合性検証・リンク監査結果（`2026-11-28` 実行）:

| 検証コマンド / 監査項目 | 検証対象 | 実行結果 |
|---|---|---|
| `python3 scripts/check_docs_sync.py --strict --require-full-tree` | 全 `36` 日英ペア（`72` ファイル） | **PASS (`Exit 0`: `36` ペア・不整合 `0` 件)** |
| `python3 scripts/check_app_info_sync.py` | SSOT `data/app-info.json` と `README*` 等 | **PASS (`Exit 0`: `SectorTail` `v0.0.1` `GPL-3.0-or-later`)** |
| `python3 scripts/check_config.py` | `.env.example`, `config.py`, `configuration.md` | **PASS (`Exit 0`)** |
| `python3 scripts/check_comments.py --strict` | バイリンガルコメント・禁止文言チェック | **PASS (`Exit 0`: `735` ファイル検査)** |
| `python3 scripts/check_spdx.py` | SPDX・著作権ヘッダー検証 | **PASS (`Exit 0`: `757` ファイル検査)** |
| `python3 scripts/check_i18n.py` | `data/lang/{en_US,ja_JP}.json`, `i18nFallbacks.ts`, 静的キー | **PASS (`Exit 0`: `en_US=6087`, `ja_JP=6087`, `fallbacks=1145`, 欠損 `0`)** |
| `python3 scripts/check_design.py` | UI トークンと `DESIGN.{md,ja.md}` 整合性 | **PASS (`Exit 0`)** |
| **Markdown 相対リンク・アンカー・画像監査** | 全正式 `.md` ファイル（`73` 件）および画像パス | **PASS (`TOTAL_MD=73`, `BROKEN_LINKS=0`, `BROKEN_ANCHORS=0`)** |
| **リリースアーカイブ除外ドライラン** | `/tmp` への `build_release_archive` で `docs/release/` 除外確認 | **PASS (`774` ファイル収録、`docs/release/`・`screenshots/` 混入 `0` 件)** |

### 未確認事項 (`[Unverified]`)

- `[Unverified: Docker イメージビルドおよび非 root コンテナ稼働検証, reason: 作業環境に /var/run/docker.sock 実行権限がないため（permission denied）, how to verify: docker compose build && docker compose up -d --build && docker compose ps]`
- `[Unverified: Windows 10/11 実機での setup-windows.ps1・start-windows-prod.bat・rollback.bat 手順検証, reason: 監査作業環境が Linux ホストのみのため, how to verify: Windows 10/11 実機上で setup-windows.ps1 -> start-windows-prod.bat -> rollback.bat を実行]`
- `[Unverified: Android Termux 実機での setup-termux.sh・start-termux-prod.sh 手順検証, reason: Android 実機・Termux 環境が未接続のため, how to verify: Android Termux 上で setup-termux.sh -> start-termux-prod.sh を実行]`
- `[Unverified: 外部クラウド／NAS（S3, Google Drive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV）および Discord Bot / SMTP 実接続, reason: 読み取り専用ドキュメント監査のため実認証情報・外部テスト環境なし, how to verify: ステージング認証情報を用いて Web UI から接続・バックアップ・通知テストを実施]`
- `[Unverified: github.com 実画面での README.{md,ja.md}・Mermaid 図・バッジ・Issue/PR テンプレートの描画確認, reason: 方針により git commit/push および公開操作を禁止しているため, how to verify: push 後にシークレットブラウザで GitHub リポジトリ画面を確認]`
