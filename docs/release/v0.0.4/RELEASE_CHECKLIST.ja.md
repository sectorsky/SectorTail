# SectorTail v0.0.4 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.4 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要および承認ルール

- **対象バージョン**: `0.0.4`（正本：[`data/app-info.json`](../../../data/app-info.json)） / **リリースタグ**: `v0.0.4`（標準 Latest リリース）
- **運用ルール**: `dev` へのコミット、`dev` → `main` の PR マージ、または `v0.0.4` タグ発行の前に、すべての `[Automated]` 項目が最終編集後状態で合格している必要があります。実機・GitHub UI 操作を伴う項目は完了まで `[Human]` として管理します。

---

## 2. Gate 1 — SSOT・段階的再認証・進捗監視の安全性

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.4` へ更新し `sync-app-info.js` で同期済み（`check_app_info_sync.py` にて全 9 対象 `version=0.0.4`, `GPL-3.0-or-later` 一致を確認）。
- [x] `[Automated]` [`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx) を `document.body` Portal・`z-[10020]`（`UpdateConfirmModal` `z-[10000]`・`UpdateRestartOverlay` `z-[10001]` より前面）へ変更し、`<Toaster>` を `zIndex: 10050` へ引き上げ、全 `22` 箇所の `withReauth` 呼び出し元へ `ReauthCancelledError` 抑止を適用済み。
- [x] `[Automated]` [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts)・[`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx)・[`update_service.py`](../../../backend/services/update_service.py) にて再起動フラグ遅延、`verify_checksum`/`auto_rollback` 表示（`update.progress.auto_rolling_back_notice`）、高速再起動時 `idle` 復帰、および同時開始競合制御を実装済み（`test_system_update.py`・`SystemUpdateAndReauthFlow.test.tsx`）。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt` および `requirements-termux.txt`）・`npm audit --audit-level=high` で High/Critical 脆弱性 0 件、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認済み。

---

## 3. Gate 2 — 旧版アップグレード注意喚起および文書整合性

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md)・[`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)・[`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md)・[`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) に、`v0.0.1`〜`v0.0.3` から Web UI `/admin/update` では直接 `v0.0.4` へ更新できない旨と CLI／インストーラ／Docker 手順を明記済み。
- [x] `[Automated]` [`frontend/AGENTS.md`](../../../frontend/AGENTS.md)・[`frontend/AGENTS.ja.md`](../../../frontend/AGENTS.ja.md) に z-index 階層標準と `isReauthCancelled(err)` 規約を日英対称で記載済み。
- [x] `[Automated]` `check_config.py`・`check_comments.py --strict`・`check_spdx.py`・`check_i18n.py`・`check_design.py`・`check_docs_sync.py --strict --require-full-tree`・`--check-git-diff origin/main` が全 `58` 組の日英ペアで不備 `0` を確認済み。

---

## 4. Gate 3 — テスト一式・パッケージ検査・作業ツリー清浄性

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python `3.15.0`、およびクリーン環境 Python `3.12.16`（`release.yml` 同等）で全 `754` 件のバックエンドテストが合格（[`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py) の Windows WSL スタブ回避修正を含む）。
- [x] `[Automated]` フロントエンド `npm ci`・`npx tsc --noEmit`・`npm run lint`・`npm run test:unit`（`17 ファイル / 48 テスト`）・`npm run build`（`38` ルート）・`npm run sbom`・Playwright E2E（`4 passed`）がすべて合格。
- [x] `[Automated]` `9` スクリプトの `bash -n`、`docker compose config --quiet`、およびローカル `SectorTail-v0.0.4.zip` ドライラン（`838` ファイル、テスト／開発／`docs/release/` 非混入）が成功し、一時出力除去済み。

---

## 5. Gate 4 — GitHub PR・タグ発行・公開後確認（手動実施）

- [ ] `[Human]` GitHub Desktop で `dev` をコミット＆プッシュし、`main` 向け PR 全チェック（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`・`Frontend`・`Browser E2E Smoke`・`Dependency Security & Docker Build`・`lint`・`design-lint`・`--check-git-diff origin/main`）の通過を確認する。
- [ ] `[Human]` `dev` → `main` をマージ（`dev` ブランチは削除しない）、GitHub Desktop で `main` を最新化し、注釈付きタグ `v0.0.4` を作成・プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による全 5 アセット（`SectorTail-v0.0.4.zip`, `SectorTail-v0.0.4.zip.sha256`, `SectorTail-v0.0.4.python.sbom.cdx.json`, `SectorTail-v0.0.4.node.sbom.cdx.json`, `SHA256SUMS.txt`）の生成、**Latest** 指定でのリリースノート公開（`v0.0.1`〜`v0.0.3` からの手動更新注意喚起含む）、および CLI 更新後環境での `/admin/update` 動作確認を実施する。
