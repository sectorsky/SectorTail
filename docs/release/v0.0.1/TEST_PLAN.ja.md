# SectorTail v0.0.1 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **Phase 0 基準計画スナップショット（`2026-11-25` 作成）**: 本ファイルは Phase 1〜8 実施前の品質基準・リネーム予定表です。§2.2 の改名前テストファイル名はリンク切れ防止のためインラインコード表記（`...`）へ変換しています。最新の検証状況は [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) および [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) をご参照ください。

---

## 1. 目的・ベースライン現状・証跡報告原則

本テスト計画書は、SectorTail `v0.0.1` の初回公開前に必須となる全自動テスト・静的検査・E2E・OS 別実機確認の基準を定める。すべての検証報告では、**確認済み合格 (Verified Pass)**、**失敗 (Verified Fail)**、**未実行／未確認 (Unverified / Not Executed：環境制約理由と確認手順を明記)** を厳密に分離し、未実行項目を合格として扱ってはならない。

### 1.1 読み取り専用監査の実測ベースライン (`HEAD 636241d`, 2026-11-25)

| 検査領域 | 実行コマンド・対象 | 観測された結果 (`[確認済み]`) | 確認された課題・不足 |
|---|---|---|---|
| **バックエンド pytest** | `.venv/bin/python -m pytest -o cache_dir=/tmp/sectortail_audit_pytest_cache -q backend/tests` | **651 passed, 3 skipped, 32 warnings**（53.81s、63 ファイル / 26,186 行） | `conftest.py` で `await engine.dispose()` 未呼出（`Event loop is closed` 警告多数）；`item_asset_service.py` テストが実 `data/cache/item_assets/` を汚染 |
| **バックエンド静的解析** | `ruff check backend scripts --no-cache` | **Exit 0 (Pass)** | CI（`lint.yml`）では実行済みだが、`pytest` と型チェックは未実行 |
| **フロント型チェック・ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | **Exit 0 (Pass)** | `eslint.config.mjs:12-44` で `react/*` や `no-explicit-any` 等を無効化中；`tsc` 実行で追跡中の `tsconfig.tsbuildinfo` が汚れる |
| **フロントエンド自動テスト** | なし | **0 件**（Vitest / Jest / Playwright 未導入） | Phase 6 で新規構築する最優先 QA ギャップ |
| **リポジトリ独自監査** | `check_config.py`, `check_comments.py --strict`, `check_design.py`, `check_app_info_sync.py` | **全 Exit 0 (Pass)** | `check_comments.py:376` が `--strict` でも `missing_bilingual_files` をエラー終了しないバグあり |
| **フロント依存脆弱性** | `cd frontend && npm audit --audit-level=low` | **0 vulnerabilities** | devDependencies 含め脆弱性 0 件を確認 |
| **Python 依存脆弱性** | `pip-audit` | **`[未確認]`** | ローカル環境に未導入のため Phase 6・CI で必須実行 |
| **Next.js 本番ビルド** | `cd frontend && npm run build` | **Exit 0**（直前ビルド確認；v0.0.1 修正後の再ビルド必須） | `.github/workflows/lint.yml` や `release.yml` で未実行 |
| **i18n キー整合** | `ja_JP.json` vs `en_US.json` リーフキー照合 | **6,053 / 6,053 完全一致**、静的 `t()` 欠損 0 | CI 自動検査 `check_i18n.py` 不在；`i18nFallbacks.ts` にドリフト（JA 1,089 vs EN 1,134） |
| **ライセンス検証** | `node frontend/scripts/validate-licenses.js` | **`[未確認]`**（前回記録 `2026-11-18`: 683 件 / エラー 0） | ワークフロー未組み込み；Python 3.13+ 依存 `audioop-lts` 欠落、クロスプラットフォーム npm 任意依存 72 件未収録 |

---

## 2. バックエンドテスト改修・拡張方針

### 2.1 テスト基盤とキャッシュ汚染の修正（Phase 4・Phase 6）
1. **非同期エンジンの確実な破棄**: [`backend/tests/conftest.py`](../../../backend/tests/conftest.py#L28-L40) の `db_session` フィクスチャ終了処理へ `await engine.dispose()` を追加し、`Event loop is closed` スレッド例外警告を一掃する。
2. **テスト用キャッシュパスの分離**: [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py#L30) および [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py#L20) を `settings.DATA_DIR` 基準へ変更し、テストの `tmp_path` 分離で本番 `data/cache/item_assets/` が汚れないようにする。
3. **`pytest` 設定の明文化**: [`pyproject.toml`](../../../pyproject.toml) へ `[tool.pytest.ini_options]`（`asyncio_mode = "strict"`, `testpaths = ["backend/tests"]`）を追加し、[`backend/requirements-dev.txt`](../../../backend/requirements-dev.txt) に `pytest`, `pytest-asyncio`, `pip-audit`, `cyclonedx-bom` を記載する。
4. **バージョン定数テストの動的化**: [`backend/tests/test_app_info.py`](../../../backend/tests/test_app_info.py) と [`backend/tests/test_licenses_api.py`](../../../backend/tests/test_licenses_api.py) の `"0.0.1"` 直書き比較を [`data/app-info.json`](../../../data/app-info.json) 参照へ変更する。

### 2.2 フェーズ／ウェーブ名テストファイルの一括リネーム表（Phase 1）

| 旧ファイル名 (Phase 1/6 で改名済) | 改名後の機能別ファイル名 |
|---|---|
| `backend/tests/test_alerts_phase2.py` | [`backend/tests/test_alerts_lifecycle.py`](../../../backend/tests/test_alerts_lifecycle.py) |
| `backend/tests/test_import_phase4.py` | [`backend/tests/test_import_execution.py`](../../../backend/tests/test_import_execution.py) |
| `backend/tests/test_metrics_phase3.py` | [`backend/tests/test_metrics_rollups.py`](../../../backend/tests/test_metrics_rollups.py) |
| `backend/tests/test_metrics_phase5.py` | [`backend/tests/test_metrics_analytics.py`](../../../backend/tests/test_metrics_analytics.py) |
| `backend/tests/test_metrics_phase7.py` | [`backend/tests/test_metrics_reports.py`](../../../backend/tests/test_metrics_reports.py) |
| `backend/tests/test_wave0_fixes.py` | [`backend/tests/test_auth_session_hardening.py`](../../../backend/tests/test_auth_session_hardening.py) |
| `backend/tests/test_wave2_power_features.py` | [`backend/tests/test_server_power_features.py`](../../../backend/tests/test_server_power_features.py) |
| `backend/tests/test_wave3_ux_consistency.py` | [`backend/tests/test_ux_consistency.py`](../../../backend/tests/test_ux_consistency.py) |
| `backend/tests/test_wave5_cpu_and_discord.py` | [`backend/tests/test_cpu_quota_and_discord.py`](../../../backend/tests/test_cpu_quota_and_discord.py) |
| `backend/tests/test_wave6_features.py` | [`backend/tests/test_platform_and_transfer.py`](../../../backend/tests/test_platform_and_transfer.py) |
| `backend/tests/test_v001_essential_features.py` | [`backend/tests/test_core_server_features.py`](../../../backend/tests/test_core_server_features.py) |
| `backend/tests/test_v001_security_and_defects.py` | [`backend/tests/test_security_defects_regression.py`](../../../backend/tests/test_security_defects_regression.py) |

### 2.3 新設必須バックエンドテスト（Phase 2〜6）
1. **コンソール WebSocket テスト (`backend/tests/test_console_websocket.py`)**:
   - `mfa_pending` / `reauth` / 失効済み JWT の拒否、および `POST /api/console/{server_id}/ws-ticket` ワンタイムチケットの検証。
   - `Origin` 検証、`must_change_password` ブロック、`server.console.read` / `write` 権限チェック、停止中サーバーへの適切な切断コード。
2. **`HttpOnly` Cookie・CSRF・初期認証テスト (`backend/tests/test_auth_httponly_csrf.py`)**:
   - Cookie 属性（`HttpOnly`, `SameSite=Lax`）、`X-CSRF-Token` 不一致/欠落時の `403` 拒否、API `Bearer` フォールバック互換、ランダム初期パスワード `0600` ファイル生成と変更後削除、`must_change_password` ブロック、12 文字パスワード要件、`(username, ip)` ロックアウト分離、TOTP ステップ使い回し防止、HKDF ＋ 旧 SHA-256 Fernet 復号互換。
3. **セキュリティ攻撃再現回帰テスト (`test_security_defects_regression.py`)**:
   - `B-03` `"global"` 非管理者遮断、`B-04` `LocalStorageAdapter`・`delete_backup` 境界外拒否、`B-05`/`H-1` Modpack/Mod SSRF＋`overrides` 境界検証、`B-08` `@argfile`・非管理者 `run.sh` 書込拒否、`H-2` RBAC/Group/Delegation 自己昇格遮断、`H-3` `clone_server`/スケジューラタスク権限制御、`H-4` TAR シンボリックリンク連鎖 ZipSlip、`H-5` SFTP `SFTP_ENABLED=false`・MFA 必須拒否・ロックアウト・`0600` 鍵、`H-6` 展開ボム＆Bedrock シンボリックリンク拒否、`H-7` リモート保存先 SSRF＆`BACKUP_ALLOW_PRIVATE_NETWORK`、および `M-1` 認証付きアセット/アイコン検証。
4. **機能・互換回帰テスト**:
   - アップグレード失敗時ロールバック、Forge `jvm_args` 非誤読、キーワード検知クラッシュの自動再起動＆`"Failed to open"` 誤爆回避、64KB 超ログ行生存、更新 `.zip.sha256` 改ざん拒否、カスタム `data/lang/*.json` 保護、モック Termux `psutil` `PermissionError` 回避、Docker コンテナ更新ガード。

---

## 3. フロントエンド自動テスト導入計画（Phase 6：Vitest & Playwright）

フロントエンド自動テスト `0` 件の状態を解消するため、GPLv3 互換パッケージ（`vitest`, `@testing-library/react`, `jsdom`, `@playwright/test` — すべて MIT / Apache-2.0）で単体テストおよびブラウザ E2E スモークを新設する。

### 3.1 単体・コンポーネントテスト (`frontend/vitest.config.ts`)
- **`src/__tests__/apiCsrf.test.ts`**: `withCredentials: true`、更新系リクエストへの `st_csrf_token` → `X-CSRF-Token` 自動付与、`X-Reauth-Token` 1 回消費、末尾スラッシュ除去、JS 読取可能 `token` Cookie 非保存を検証。
- **`src/__tests__/i18n.test.ts`**: 変数補間、`i18n:<key>?param=...` バックエンド文字列変換、フォールバック辞書整合を検証。
- **`src/__tests__/parsersAndBackupPaths.test.ts`**: 16 色 ANSI SGR パーサー、Minecraft `§` MOTD レンダラ、バックアップ推奨パスツリー同期を検証。

### 3.2 ブラウザ E2E スモークテスト (`frontend/playwright.config.ts`, `frontend/e2e/smoke.spec.ts`)
- 分離された一時 DB 上のテストバックエンド＋本番 Next.js サーバーに対し以下を自動実行：
  1. 未認証 `/dashboard` アクセス時の `/` リダイレクト。
  2. ログイン前 `AboutAppModal` での `SectorSky`・`GPL-3.0-or-later`・Mojang 非公式免責・Node/Python OSS 表示確認。
  3. 初回ランダムパスワードでのログイン → `/security` 強制変更遷移 → 12 文字以上設定後の `/dashboard` 到達。
  4. デスクトップ (`1440x900`) およびモバイル (`390x844`) ビューポートでの横溢れゼロ（`scrollWidth <= innerWidth`）と `console.error` = `0` 確認。

---

## 4. 全自動静的・品質・セキュリティ検査ゲート一覧

各フェーズおよび Phase 8 最終 QA では以下全コマンドが `Exit 0` であることを要件とする。

| 検査コマンド | 検査対象 | Phase 6 強化内容 |
|---|---|---|
| `python3 scripts/check_app_info_sync.py` | `app-info.json` と `appInfo.generated.json`, `package*.json`, `manifest.json`, `pyproject.toml`, `README*`, `data/lang/*.json` 同期 | `footer` 著作権者 `"© 2026 SectorSky"` 検査を追加 |
| `python3 scripts/check_config.py` | `.env.example`・`config.py`・設定文書間の環境変数整合 | `SFTP_ENABLED`, `SFTP_HOST`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `BACKUP_ALLOW_PRIVATE_NETWORK` 追従 |
| `python3 scripts/check_comments.py --strict` | 日英 Docstring・開発時禁止表現・死にコード検出 | L376 の `missing_bilingual_files` 無視バグを修正 |
| `python3 scripts/check_design.py` | Yumekawa トークン・`dark:`・HEX 直書き禁止検証 | 更新後 `DESIGN.md` / `design-tokens.json` (`dream-neon-*`) と同期 |
| `python3 scripts/check_spdx.py` | 全追跡ソース・スクリプトの `SPDX-License-Identifier: GPL-3.0-or-later` 検査 | 新設（Phase 1） |
| `python3 scripts/check_i18n.py` | `data/lang/{en_US,ja_JP}.json` 完全一致・プレースホルダ一致・静的 `t()` / `i18n:` 実在検証・`i18nFallbacks.ts` 整合 | 新設（Phase 6） |
| `python3 scripts/check_docs_sync.py --strict` | ルート・`docs/{en,ja}/` 日英ファイル対称性・相互リンク・相対リンク切れゼロ・見出し構造一致 | 新設（Phase 6） |
| `node frontend/scripts/validate-licenses.js` | ロックファイル/要件定義と `data/license/*.json` 鮮度一致・GPLv3 互換確認 | 互換/鮮度チェック追加（Phase 6） |
| `ruff check backend scripts` | バックエンド Python 静的解析（`py311` ターゲット） | `target-version = "py311"` 統一（Phase 4） |
| `cd frontend && npx tsc --noEmit && npm run lint && npm run build` | TypeScript 型検証・ESLint・Next.js + Serwist 本番ビルド | CI 必須化＋`tsconfig.tsbuildinfo` 未追跡確認 |
| `pip-audit -r backend/requirements.txt` & `npm audit --audit-level=high` | Python / Node 依存ライブラリ既知脆弱性 (CVE) 検査 | `ci.yml` へ追加（Phase 6） |

---

## 5. CI/CD ワークフロー設計 (`.github/workflows/`)

- **`ci.yml`（新設：Push / PR ごと自動実行）**:
  - **Backend Matrix**: `os: [ubuntu-latest, windows-latest]`, `python-version: ["3.11", "3.13"]` → `ruff`, `pytest -W default`, `check_app_info_sync.py`, `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_docs_sync.py --strict`。
  - **Frontend Matrix**: `os: [ubuntu-latest, windows-latest]`, `node-version: ["20.18", "22"]` → `npm ci`, `tsc --noEmit`, `npm run lint`, `npm run test:unit`, `npm run build`, `node scripts/validate-licenses.js`, `check_design.py`（Ubuntu 上で Playwright E2E スモークも実行）。
  - **Security & Docker Job**（`ubuntu-latest`）: `pip-audit -r backend/requirements.txt`, `pip-audit -r backend/requirements-termux.txt`, `npm audit --audit-level=high`, `docker compose config`, `docker build -t sectortail:ci-test .`。
- **`release.yml`（強化：タグ `v*.*.*` で起動）**:
  - L54 を `frontend/src/lib/appInfo.generated.json`・`frontend/package.json`・`frontend/package-lock.json`・`frontend/public/manifest.json`・`pyproject.toml` の `git diff --exit-code` へ修正。
  - パッケージ化前に全静的監査・`pytest`・`tsc`・`eslint`・`vitest`・`validate-licenses.js` を必須実行。
  - `update_archive.py` の共有マニフェスト構築関数を利用し、必須ファイルに `LICENSE`, `NOTICE`, `README.md`, `README.ja.md`, `data/license/*.json` を含めて検証。
  - `SectorTail-v{version}.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `SectorTail-v{version}.python.sbom.cdx.json`, `SectorTail-v{version}.node.sbom.cdx.json` を生成・公開。

---

## 6. クロスプラットフォーム・E2E 実測マトリクス（Phase 8）

| 検証シナリオ | 実施方式 | 合格基準・検証範囲 | 担当／記録区分 |
|---|---|---|---|
| **配布 ZIP クリーン展開 E2E (Ubuntu)** | Ubuntu 上でスクリプト/手動実行 | `SectorTail-v0.0.1.zip` 展開 → `.sha256` 確認 → `setup-ubuntu.sh` 起動 → ランダム初期パスワード確認・強制変更 → テスト MC サーバー作成/起動/WS コマンド/停止 → バックアップ/リストア → `rollback_update.py` ドライラン | エージェント検証＋人間確認 |
| **Docker Compose E2E (Ubuntu)** | `docker compose up -d` 実機検証 | `/api/health` 正常、`sectortail` 非 root 実行、コンテナ再作成後の永続化、UI ZIP 更新 `409` 保護、`SIGTERM` 90 秒以内正常停止 | エージェント（Docker 不在時は CI で確認） |
| **PWA オフライン・10 秒超 DL 検証** | ブラウザ / Playwright (`next start`) | `sw.js` 登録、オフライン時 `/~offline` 表示、10 秒超の大容量エクスポート/バックアップ DL が SW により中断されないこと | エージェント検証 |
| **Windows 10/11 実機スモーク** | CI `windows-latest` ＋ 実機手動 | CI 全テストパス ＋ 実機 `setup-windows.ps1` / `start-windows-prod.bat` 起動・サーバー稼働・ドライブレターローカル保存先・`rollback.bat` | CI（自動）＋人間実機確認 |
| **Termux 実機スモーク (Experimental)** | モック単体テスト ＋ 実 Android 端末 | モック環境 `psutil` `PermissionError` パス ＋ 実端末 `bash setup-termux.sh`, `Pillow` import, `./start-termux-prod.sh`, OpenJDK 起動 | エージェント（モック）／実機未実行時は `[未確認]` 明記 |
| **外部クラウド・NAS バックアップ** | 任意サンドボックス／実接続テスト | S3 (MinIO) や SFTP へのアップロード・プレビュー・リストア・保持削除確認 | 外部資格情報なしのため既定 `[未確認]`・必要時実機確認 |
