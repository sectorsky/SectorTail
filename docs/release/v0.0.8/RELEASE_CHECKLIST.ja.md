# SectorTail v0.0.8 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.8 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要・判定ルール

- **対象バージョン**: `0.0.8`（正本: [`data/app-info.json`](../../../data/app-info.json) のみ） / **リリースタグ**: `v0.0.8`（通常 Latest リリース）
- **判定ルール**: `dev` コミット、`dev` → `main` マージ、および `v0.0.8` タグ Push 前に、すべての `[Automated]` ゲートが最終編集後に合格している必要があります。実機や GitHub Web UI 操作が必要な項目は `[Human]` として管理します。

---

## 2. Gate 1 — 本番 404 修正・ルート保護・コマンドパレット修正

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.8` へ更新し `sync-app-info.js` で同期済み（再実行差分 0、`check_app_info_sync.py` 全 9 ターゲット一致: `version=0.0.8`, `GPL-3.0-or-later`）。
- [x] `[Automated]` ルート限定 `update_archive.py` 除外、`REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` 検証、`rollback_update.py` / `.dockerignore` / `check_spdx.py` 整合、動的バージョン読込が `test_system_update.py`・`test_core_reliability_platform_and_updater.py`・`test_qa_audit_scripts.py` で合格。
- [x] `[Automated]` コマンドパレット `SERVER_SUBROUTES` 修正（`/backup`、および `menu.metrics.read` 制御付き `/analytics?server=<id>`）が `CommandPaletteRoutes.test.tsx` で合格。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt`・`requirements-termux.txt`）および `npm audit --audit-level=high` で High/Critical 脆弱性 0、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)`。

---

## 3. Gate 2 — ドキュメント・アップグレード案内・静的監査

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md)・[`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)・`README*`・`AGENTS*`・`.github/ISSUE_TEMPLATE/bug_report.yml`・`docs/{en,ja}/index.md`・関連常設ガイド・`docs/release/v0.0.8/`（`6` EN/JA ペア）を日英対称で更新し、`v0.0.1`〜`v0.0.7` 向けの初回 CLI／インストーラ／Docker 更新手順を明記。
- [x] `[Automated]` 静的監査（`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main` および作業ツリー差分対称性検査）がエラー 0 で合格（`83` EN/JA 文書ペア）。

---

## 4. Gate 3 — 品質テスト・パッケージ検証・作業ツリー整理

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python `3.15.0` `pytest`（`790 passed`）、クリーンルーム Python `3.12.16` `pytest`（`790 passed`）、Python `3.11.7` / `3.13.16` 対象試験（各 `40 passed`）で合格。
- [x] `[Automated]` フロントエンド `npm ci`・`npx tsc --noEmit`・`npm run lint`・`npm run test:unit`（`24` ファイル / `83` テスト）・`npm run build`（`29/29` 静的ページ）・`npm run sbom`・Playwright E2E（`5 passed (1.6m)`）が合格。
- [x] `[Automated]` `12` 本の POSIX シェルスクリプト `bash -n`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet`、および `release.yml` 同一手順の ZIP 生成（`SectorTail-v0.0.8.zip` `897` ファイル・`39` ページ・`5` ログ部品）・展開後 `next build`（`39` ルート出力）・CycloneDX `1.6` SBOM・`sha256sum -c` ドライランが合格し一時ファイルを削除済み。

---

## 5. Gate 4 — GitHub PR・タグ打刻・公開後確認（手動）

- [ ] `[Human]` GitHub Desktop で `dev` をコミット・Push し、`main` 向け PR の全 CI（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`、`Frontend`、`Browser E2E Smoke`、`Dependency Security & Docker Build`、`lint`、`design-lint`、`--check-git-diff origin/main`）が緑色になったことを確認。
- [ ] `[Human]` `dev` → `main` をマージ（`dev` ブランチは削除しない）、GitHub Desktop で `main` を Pull し、注釈付きタグ `v0.0.8` を作成・Push。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) が 5 アセット（`SectorTail-v0.0.8.zip`, `SectorTail-v0.0.8.zip.sha256`, `SectorTail-v0.0.8.python.sbom.cdx.json`, `SectorTail-v0.0.8.node.sbom.cdx.json`, `SHA256SUMS.txt`）を公開したことを確認し、**Set as the latest release** を有効にしてリリースノートを確定、ステージングで `v0.0.7` → `v0.0.8` の初回 CLI 更新と `/servers`・`/admin/logs`・コマンドパレット動作を確認。
