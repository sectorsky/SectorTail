# SectorTail v0.0.9 リリース判定チェックリスト (Go / No-Go)

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.9 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要と判定ルール

- **対象バージョン**: `0.0.9`（正本 [`data/app-info.json`](../../../data/app-info.json) のみ定義）/ **リリースタグ**: `v0.0.9`（通常 Latest リリース）
- **運用ルール**: 最終編集後にすべての `[Automated]` 項目がグリーンであることを必須条件とし、`dev` コミット・`dev`→`main` PR・`v0.0.9` タグ公開を実行します。実機・GitHub UI 操作を伴う項目は完了まで `[Human]` として管理します。

---

## 2. ゲート 1 — 動的プレースホルダー・Bot 資格情報連携・セキュリティ監査

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.9` へ更新し `sync-app-info.js` を実行。再実行差分 0 件および `python3 scripts/check_app_info_sync.py` による全 9 対象一致（`version=0.0.9`, `GPL-3.0-or-later`）を確認済み。
- [x] `[Automated]` 統合版・Java 版・プロキシの動的プレースホルダー伝播（FIFO ロック、`trigger_meta`、純粋 BDS セカンダリアバター、42+6 変数修正、循環 import 解消）および Bot 資格情報セット連携（`discord_bot_credential_id`、409 削除ガード、`switched_to_cred` 旧トークン消去、ライフサイクル連動）が `test_v009_discord_placeholders_and_credentials.py`・`DiscordBotTokenSourceAndSettings.test.tsx` で通過。
- [x] `[Automated]` `v0.0.8` → `v0.0.9` 配布アーカイブ構成、クリーン同期、`discord_bot_credential_id` 冪等マイグレーション、旧個別トークン後方互換性、およびスナップショット復元が `test_v008_to_v009_upgrade_migration_legacy_token_and_rollback` で通過。
- [x] `[Automated]` `npm audit --audit-level=high` が High/Critical 脆弱性 `0` 件（`jsdom` → `happy-dom@^21.0.4` 置換、`minimatch@^11.0.0` → `11.0.21` オーバーライド）、`pip-audit --ignore-vuln CVE-2026-137940` が両マニフェスト通過（`No known vulnerabilities found, 1 ignored`）、`node frontend/scripts/validate-licenses.js` が `0 error(s) / 0 warning(s)`（Node `557` パッケージ）を達成。

---

## 3. ゲート 2 — ドキュメント・アップグレード案内・静的監査

- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md), [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md), `README*`, `AGENTS*`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `docs/{en,ja}/index.md`, 各関連ガイド, `docs/release/v0.0.9/`（日英 `6` ペア）を `v0.0.8`→`v0.0.9` 直接更新／オフライン `devDependencies` 注意・`v0.0.1`〜`v0.0.7` 初回 CLI 更新注意とともに完全同期。
- [x] `[Automated]` 静的監査（`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main` および作業ツリー差分対称性）がエラー 0 件で通過（日英 `89` ペア）。

---

## 4. ゲート 3 — 品質テスト・配布物検証・作業ツリー清浄性

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python `3.15.0` `pytest`（`796 passed`）、クリーンルーム Python `3.12.16` `pytest`（`796 passed`）、および Python `3.11.7` / `3.13.16` 対象スイート（各 `62 passed`）がすべて通過。
- [x] `[Automated]` フロントエンド `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit`（`happy-dom` 上 `25` ファイル / `86` テスト）, `npm run build`（静的 `29/29` ページ）, `npm run sbom`, および Playwright E2E（`5 passed (1.4m)`）がすべて通過。
- [x] `[Automated]` POSIX スクリプト `12` 本の `bash -n`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet`、および `release.yml` 同一パッケージング検証（`SectorTail-v0.0.9.zip` `899` ファイル・`39` ページ・ログ `5` コンポーネント）＋展開物単体 `next build`（`39` ルート出力）＋CycloneDX `1.6` SBOM（Python `80` / Node `642`）＋`sha256sum -c` がすべて通過（一時生成物削除済み）。

---

## 5. ゲート 4 — GitHub PR・タグ公開・リリース後手動確認

- [ ] `[Human]` `dev` をコミット＆プッシュし、`main` 向け PR 上の全 CI チェック（Windows/Ubuntu Python `3.11`/`3.12`/`3.13`・Node `20.18`/`22`・Playwright E2E・`Dependency Security & Docker Build`・`lint`・`design-lint`・`--check-git-diff origin/main`）のグリーン通過を確認する。
- [ ] `[Human]` `dev` → `main` をマージ（`dev` ブランチは残す）し、ローカルで `main` を最新化して注釈付きタグ `v0.0.9` を作成＆プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) が 5 アセット（`SectorTail-v0.0.9.zip`, `SectorTail-v0.0.9.zip.sha256`, `SectorTail-v0.0.9.python.sbom.cdx.json`, `SectorTail-v0.0.9.node.sbom.cdx.json`, `SHA256SUMS.txt`）を公開したことを確認し、Release Notes を整形して **Set as the latest release** 有効のまま公開、ステージングで `v0.0.8` → `v0.0.9` `/admin/update` および実サーバー／Discord Bot 連携動作を確認する。
