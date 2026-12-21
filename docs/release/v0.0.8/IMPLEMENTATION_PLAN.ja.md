# SectorTail v0.0.8 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.8 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース対象と目的

SectorTail **`v0.0.8`** は、Web UI `/admin/update` 実行後に本番環境で発生した **サーバー管理（`/servers`・`/servers/[id]/*`）およびシステムログ（`/admin/logs`）の `404 This page could not be found.` 不具合** を根本解消し、あわせて **コマンドパレット** のサーバー個別サブルート 404 不具合（`/backups` → `/backup`・`/metrics` → `/analytics?server=<id>`）を修正、アーカイブ／ビルド／ロールバック境界のフェイルクローズ検証と 3 層再発防止を **Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的対応）** 横断で導入するパッチリリースです。

- **正本 SSOT ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.8"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較ベースライン**: `origin/main`（`v0.0.7`）→ `dev`（`v0.0.8` リリース候補）。
- **アップグレード境界**: **`v0.0.1`〜`v0.0.7`** の稼働中バックエンドには全階層共通 `EXCLUDED_DIR_NAMES` による旧 `apply_clean_sync()` が残っているため、**`v0.0.8`** への移行時のみ一度 CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）での更新が必要です。`v0.0.8` 到達後は Web UI `/admin/update` とスナップショットロールバックが全 39 ルートを安全に保全します。

---

## 2. 実装済み技術変更点

### 2.1 ルート限定除外フィルタとフェイルクローズ型ルート検証ガード
1. **アーカイブ・クリーン同期フィルタ修正 ([`update_archive.py`](../../../backend/services/update_archive.py), [`rollback_update.py`](../../../scripts/rollback_update.py), [`.dockerignore`](../../../.dockerignore), [`check_spdx.py`](../../../scripts/check_spdx.py))**:
   - 全階層共通 `EXCLUDED_DIR_NAMES` から `"servers"`・`"backups"`・`"java_runtimes"`・`"logs"`・`"env"` を除去し、入れ子のフロントエンドソース（`frontend/src/app/servers/**` 12 ページ、`frontend/src/app/admin/logs/page.tsx`、`frontend/src/components/logs/*.tsx` 5 コンポーネント、計 18 ファイル）を常に同梱・保全するよう修正。
   - 実行時ディレクトリの除外・保護をルート限定（`PROTECTED_REL_PREFIXES`: `"env/"`, `"backend/env/"`, `"data/tunnels/"` を含む）および `backend/` 直下限定（`EXCLUDED_BACKEND_TOP_DIRS`）に統一し、標準ライブラリ専用の `scripts/rollback_update.py`・ルートアンカー付き `.dockerignore`・ルート／`backend/` 直下限定の `scripts/check_spdx.py` を同期改修。
2. **ビルド前後マニフェスト検証 ([`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py))**:
   - `REQUIRED_FRONTEND_ROUTE_FILES`（`page.tsx`, `dashboard/page.tsx`, `servers/page.tsx`, `admin/logs/page.tsx`, `admin/update/page.tsx`）を `REQUIRED_ARCHIVE_FILES`（全 13 点）に追加し、`REQUIRED_BUILT_APP_ROUTES`（`"/"`, `"/dashboard"`, `"/servers"`, `"/admin/logs"`, `"/admin/update"`）を定義。
   - `_run_smart_dependencies_and_build()` 内で `npm run build` 前に `_verify_frontend_routes_present(root)`、ビルド後に `_verify_built_route_manifest(root)` を実行し、欠落時は `RuntimeError` を送出して自動ロールバックを発動。

### 2.2 3 層再発防止策
1. **バックエンド回帰テスト ([`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py), [`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py))**:
   - Git 追跡対象（全 39 App Router ページおよび 5 ログコンポーネント）の配布 ZIP 収録確認、クリーン同期／スナップショットにおけるソース保全と実行時データ保護、マニフェスト欠落時の自動ロールバック、非 Git 環境下での `check_spdx.py` 入れ子 `servers`/`logs` 監査を自動検証。
   - `test_release_archive_includes_all_repo_app_routes_and_zero_unexpected_drops` で `data/app-info.json` からバージョンを動的取得するよう改善。
2. **リリース CI の ZIP 展開ビルド検証 ([`.github/workflows/release.yml`](../../../.github/workflows/release.yml))**:
   - `Build clean release archive` 内で全 `frontend/src/app/**/page.tsx` および `frontend/src/components/logs/*.tsx` の ZIP 収録を検査し、`.tmp-release-qa/archive-verify` へ展開した上で `NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production npm run build` を実行し、`.next/app-path-routes-manifest.json` に全ルートが出力されることを検証。
3. **Playwright 本番ルート遷移・リロード E2E ([`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts), [`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts))**:
   - 共通ヘルパー（エラー監視・`i18n:` 生キー検出・Next.js 404 画面検出・`/api/files/e2e-demo/*` を含むデモ API モック）を `e2eHelpers.ts` に抽出し、テスト #5 でサイドバー遷移・29 ルート直接 GET HTTP `200`・主要 3 ルートのリロード HTTP `200` を検証。

### 2.3 コマンドパレットのサーバー個別サブルート 404 修正
- [`sidebarNavConfig.ts`](../../../frontend/src/components/layout/sidebarNavConfig.ts) に `ServerSubroute` と `resolveServerSubrouteHref` を追加し、`/backups` を `/backup` へ修正、`/metrics` を `menu.metrics.read` 権限付きで `/analytics?server=<id>` へ誘導するよう修正。
- [`CommandPaletteModal.tsx`](../../../frontend/src/components/layout/CommandPaletteModal.tsx) を権限チェック・`resolveServerSubrouteHref` 対応へ更新し、全ナビゲーション／コマンドパレット項目が実在する `page.tsx` に一致することを検証する [`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx) を追加。

---

## 3. 主要変更ファイル一覧

| 領域・対象ファイル | 区分 | `v0.0.8` における役割 |
|---|---|---|
| [`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py), [`rollback_update.py`](../../../scripts/rollback_update.py), [`check_spdx.py`](../../../scripts/check_spdx.py), [`.dockerignore`](../../../.dockerignore) | 更新 | ルート限定除外フィルタ、`REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` 検証、SPDX 監査・Docker ignore 統一 |
| [`sidebarNavConfig.ts`](../../../frontend/src/components/layout/sidebarNavConfig.ts), [`CommandPaletteModal.tsx`](../../../frontend/src/components/layout/CommandPaletteModal.tsx) | 更新 | `/backups` → `/backup` および `/metrics` → `/analytics?server=<id>`（`menu.metrics.read` 制御）修正 |
| [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py), [`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py), [`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx) | 新規／更新 | アーカイブ収録・自動ロールバック・SPDX 走査・App Router 実ルート整合性の回帰テスト |
| [`.github/workflows/release.yml`](../../../.github/workflows/release.yml), [`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts), [`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts) | 新規／更新 | ZIP 展開後 `next build` ルートゲートおよび Playwright 遷移・直接アクセス・リロード検証 |
| [`data/app-info.json`](../../../data/app-info.json)・同期マニフェスト・日英文書・`docs/release/v0.0.8/*` | 新規／更新 | `0.0.8` SSOT 更新、`CHANGELOG` 昇格、`v0.0.1`〜`v0.0.7` 更新注意、6 ペアのリリース監査文書 |
