# SectorTail v0.0.6 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.6 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要および承認ルール

- **対象バージョン**: `0.0.6`（正本：[`data/app-info.json`](../../../data/app-info.json)） / **リリースタグ**: `v0.0.6`（標準 Latest リリース）
- **運用ルール**: `dev` へのコミット、`dev` → `main` の PR マージ、または `v0.0.6` タグ発行の前に、すべての `[Automated]` 項目が最終編集後状態で合格している必要があります。実機・GitHub UI 操作を伴う項目は完了まで `[Human]` として管理します。

---

## 2. Gate 1 — `NODE_ENV` 隔離・依存更新・ロールバック安全性

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.6` へ更新し `sync-app-info.js` で同期済み（`check_app_info_sync.py` にて全 9 対象 `version=0.0.6`, `GPL-3.0-or-later` 一致を確認）。
- [x] `[Automated]` `compute_node_manifest_deps_sha256`（[`update_archive.py`](../../../backend/services/update_archive.py)）、`_run_cmd_sync` 環境除去（`NODE_ENV`/`NPM_CONFIG_PRODUCTION`/`NPM_CONFIG_OMIT`）、`_find_missing_frontend_build_packages`、および `npm ci --include=dev`（[`update_service.py`](../../../backend/services/update_service.py)）により `devDependencies` 削除（`getPostCssPlugins`）防止と欠損時自動修復を実装済み。
- [x] `[Automated]` 自動ロールバック（[`update_service.py`](../../../backend/services/update_service.py)）および CLI ロールバック（[`rollback_update.py`](../../../scripts/rollback_update.py)）で `sync-app-info.js`・`npm run build` 終了コードを検証し、依存欠損時 `--include=dev` 修復・マスク付き詳細ログ出力・原因行優先要約を実装済み。
- [x] `[Automated]` [`deploy/sectortail.service`](../../../deploy/sectortail.service)・[`start-termux-prod.sh`](../../../start-termux-prod.sh) から親全体 `NODE_ENV=production` を除去（`startup_process_ops.py` の Next.js 子プロセス限定へ統一）し、全 OS セットアップスクリプトへ環境解除＋`--include=dev` を適用済み。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt` および `requirements-termux.txt`）・`npm audit --audit-level=high` で High/Critical 脆弱性 0 件、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認済み。

---

## 3. Gate 2 — アップグレード注意喚起・対訳文書整合性

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md)・[`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)・[`updating-and-rollback.md`](../../en/updating-and-rollback.md)・[`updating-and-rollback.ja.md`](../../ja/updating-and-rollback.md) に、`v0.0.4`〜`v0.0.5` の `systemd`（`/opt/sectortail`）／Termux（`start-termux-prod.sh`）／全体 `NODE_ENV=production` 環境（および `v0.0.1`〜`v0.0.3`）は初回のみ CLI／インストーラで `v0.0.6` へ更新すべき旨を明記し、[`troubleshooting-and-faq.md`](../../ja/troubleshooting-and-faq.md) に修復 FAQ を追記済み。
- [x] `[Automated]` `README*`・`AGENTS*`・`.github/ISSUE_TEMPLATE/bug_report.yml`・`docs/{en,ja}/index.md`・主要常設ガイド・`docs/release/v0.0.6/`（`6` ペア）を日英対称で更新済み。
- [x] `[Automated]` 静的ガバナンス一式（`check_config.py`・`check_comments.py --strict`・`check_spdx.py`・`check_i18n.py`・`check_design.py`・`check_docs_sync.py --strict --require-full-tree`・`--check-git-diff origin/main`）が違反 `0` で通過済み。

---

## 4. Gate 3 — テスト一式・パッケージ検査・作業ツリー清浄性

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python、およびクリーン環境 Python `3.12.16`（`release.yml` 同等）で全 `762` 件のバックエンドテストが合格。
- [x] `[Automated]` フロントエンド `npm ci`・`npx tsc --noEmit`・`npm run lint`・`npm run test:unit`（`18 ファイル / 52 テスト`）・`npm run build`（`38` ルート / `29` 静的ページ）・`npm run sbom`・Playwright E2E（`4 passed`）がすべて合格。
- [x] `[Automated]` `12` スクリプトの `bash -n`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet`、およびローカル `SectorTail-v0.0.6.zip` ドライラン（`841` ファイル、`version=0.0.6`、テスト／`docs/release/` 非混入）が成功し、一時出力除去済み。

---

## 5. Gate 4 — GitHub PR・タグ発行・公開後確認（手動実施）

- [ ] `[Human]` GitHub Desktop で `dev` をコミット＆プッシュし、`main` 向け PR 全チェック（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`・`Frontend`・`Browser E2E Smoke`・`Dependency Security & Docker Build`・`lint`・`design-lint`・`--check-git-diff origin/main`）の通過を確認する。
- [ ] `[Human]` `dev` → `main` をマージ（`dev` ブランチは削除しない）、GitHub Desktop で `main` を最新化し、注釈付きタグ `v0.0.6` を作成・プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による全 5 アセット（`SectorTail-v0.0.6.zip`, `SectorTail-v0.0.6.zip.sha256`, `SectorTail-v0.0.6.python.sbom.cdx.json`, `SectorTail-v0.0.6.node.sbom.cdx.json`, `SHA256SUMS.txt`）の生成、**Latest** 指定でのリリースノート公開（`systemd`/Termux `v0.0.4`〜`v0.0.5` 初回 CLI 更新注意喚起含む）、および検証環境での `v0.0.6` 適用後 Web UI `/admin/update` 疎通確認を実施する。
