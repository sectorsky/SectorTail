# SectorTail v0.0.5 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要および承認ルール

- **対象バージョン**: `0.0.5`（正本：[`data/app-info.json`](../../../data/app-info.json)） / **リリースタグ**: `v0.0.5`（標準 Latest リリース）
- **運用ルール**: `dev` へのコミット、`dev` → `main` の PR マージ、または `v0.0.5` タグ発行の前に、すべての `[Automated]` 項目が最終編集後状態で合格している必要があります。実機・GitHub UI 操作を伴う項目は完了まで `[Human]` として管理します。

---

## 2. Gate 1 — サーバー削除・通知整理・SSOT の安全性

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.5` へ更新し `sync-app-info.js` で同期済み（`check_app_info_sync.py` にて全 9 対象 `version=0.0.5`, `GPL-3.0-or-later` 一致を確認）。
- [x] `[Automated]` [`task_manager.py`](../../../backend/services/task_manager.py)・[`servers.py`](../../../backend/routers/servers.py)・[`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) にて `task_types` の `TypeError` 解消、FK 安全 `delete_server`、`.part` 掃除付き非稼働時再試行、ServerCard 直接 **ダウンロードを再試行**（`ServerCardModals.tsx` 分離）を実装済み。
- [x] `[Automated]` [`notifications.py`](../../../backend/routers/notifications.py)・[`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py)・[`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx)・通知センター・`/notifications` にて終了済み通知削除／**終了済みを削除**（`409`・`security` 隔離）と要確認 **確認済み** を実装済み。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt` および `requirements-termux.txt`）・`npm audit --audit-level=high` で High/Critical 脆弱性 0 件、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認済み。

---

## 3. Gate 2 — アンインストールガイド・対訳文書整合性

- [x] `[Automated]` 常設ガイド第 20 番（[`docs/en/uninstalling.md`](../../en/uninstalling.md)・[`docs/ja/uninstalling.md`](../../ja/uninstalling.md)）にて Ubuntu `systemd`・Ubuntu 手動・Windows 10/11・Docker・Android Termux のデータ保持／完全削除手順を整備し、`README`・`index.md`・関連ガイドから相互リンク済み。
- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md)・[`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)・[`updating-and-rollback.md`](../../en/updating-and-rollback.md)・[`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) に `v0.0.4`→`v0.0.5` の Web UI `/admin/update` 対応と `v0.0.1`〜`v0.0.3` からの初回手動更新注意を明記済み。
- [x] `[Automated]` 静的ガバナンス一式（`check_config.py`・`check_comments.py --strict`・`check_spdx.py`・`check_i18n.py`・`check_design.py`・`check_docs_sync.py --strict --require-full-tree`・`--check-git-diff origin/main`）が違反 `0` で通過済み。

---

## 4. Gate 3 — テスト一式・パッケージ検査・作業ツリー清浄性

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python、およびクリーン環境 Python `3.12`（`release.yml` 同等）で全 `758` 件のバックエンドテストが合格。
- [x] `[Automated]` フロントエンド `npm ci`・`npx tsc --noEmit`・`npm run lint`・`npm run test:unit`（`18 ファイル / 52 テスト`）・`npm run build`（`38` ルート）・`npm run sbom`・Playwright E2E（`4 passed`）がすべて合格。
- [x] `[Automated]` `12` スクリプトの `bash -n`、`docker compose config --quiet`、およびローカル `SectorTail-v0.0.5.zip` ドライラン（`841` ファイル、`docs/{en,ja}/uninstalling.md` 完備、テスト／`docs/release/` 非混入）が成功し、一時出力除去済み。

---

## 5. Gate 4 — GitHub PR・タグ発行・公開後確認（手動実施）

- [ ] `[Human]` GitHub Desktop で `dev` をコミット＆プッシュし、`main` 向け PR 全チェック（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`・`Frontend`・`Browser E2E Smoke`・`Dependency Security & Docker Build`・`lint`・`design-lint`・`--check-git-diff origin/main`）の通過を確認する。
- [ ] `[Human]` `dev` → `main` をマージ（`dev` ブランチは削除しない）、GitHub Desktop で `main` を最新化し、注釈付きタグ `v0.0.5` を作成・プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による全 5 アセット（`SectorTail-v0.0.5.zip`, `SectorTail-v0.0.5.zip.sha256`, `SectorTail-v0.0.5.python.sbom.cdx.json`, `SectorTail-v0.0.5.node.sbom.cdx.json`, `SHA256SUMS.txt`）の生成、**Latest** 指定でのリリースノート公開、および検証環境での `v0.0.4`→`v0.0.5` Web UI 更新と未完成サーバー削除・再試行の動作確認を実施する。
