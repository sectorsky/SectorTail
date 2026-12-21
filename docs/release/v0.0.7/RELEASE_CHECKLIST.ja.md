# SectorTail v0.0.7 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要と判定ルール

- **対象バージョン**: `0.0.7`（正本は [`data/app-info.json`](../../../data/app-info.json) のみ） / **リリースタグ**: `v0.0.7`（通常 Latest リリース）
- **判定ルール**: 最終編集後にすべての `[Automated]` ゲートを通過してから `dev` コミット・`dev` → `main` PR マージ・`v0.0.7` タグ push へ進みます。実機環境依存および GitHub UI 操作は完了まで `[Human]` として管理します。

---

## 2. Gate 1 — 監視・アップグレード・プレイヤー検知・Discord 配信

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.7` へ更新して `sync-app-info.js` を実行済み。再実行差分 0、`python3 scripts/check_app_info_sync.py` で全 9 対象一致（`version=0.0.7`, `GPL-3.0-or-later`）。
- [x] `[Automated]` 全 16 種別ケイパビリティ・Java SLP (TCP) / Bedrock RakNet Unconnected Ping (UDP)・ハイブリッド監視・プロキシ/`mc_xbox_broadcast` `list` 抑止を `test_protocol_ping_and_capabilities.py`（`6` 件）で検証済み。
- [x] `[Automated]` Bedrock 解決共通化・チャンネル切替・非 4 セグメント時の警告ログ付き最新フォールバック・`mc_version` DB 永続化・設定保護・`.bak` 実行バイナリ復旧を `test_bedrock_and_core_upgrade.py`（`4` 件）で検証済み。
- [x] `[Automated]` 統合版/Java 入退室検知・2000 行リングバッファ修正・Discord REST API v10・トークン正規化・チャンネル優先順位・`bypass_conditions`・`send_command` 正規化・42 変数/アバター/アイコン/テンプレートを自動テストで検証済み（`test_scheduler_player_join_and_discord_bot.py`, `test_scheduler_v2_complete.py`, `test_discord_placeholders_and_delivery.py`, `test_discord_chat_relay_events_and_templates.py`）。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt`・`requirements-termux.txt`）および `npm audit --audit-level=high` で High/Critical 脆弱性 0 件、`node frontend/scripts/validate-licenses.js` は `0 error(s) / 0 warning(s)`。

---

## 3. Gate 2 — レスポンシブ UX・アップグレード案内・ドキュメント整合

- [x] `[Automated]` 項目別 `+ 変数` ポータルピッカー・`DiscordResponsiveWorkspace`・スマホ `DiscordMessagePreview`・スケジューラ折りたたみカード・画面横断ヒント／プリセットを Vitest（`23` ファイル / `80` 件）および `check_design.py` で検証済み。
- [x] `[Automated]` [`CHANGELOG.md`](../../../CHANGELOG.md)・[`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)・`README*`・`AGENTS*`・`.github/ISSUE_TEMPLATE/bug_report.yml`・`docs/{en,ja}/index.md`・常設ガイド群・`docs/release/v0.0.7/`（`6` 日英ペア）を対称更新し、`v0.0.6` の Web UI 更新対応と `v0.0.1`〜`v0.0.5` の初回 CLI／インストーラ更新案内を明記済み。
- [x] `[Automated]` 静的規約検査（`check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`）が全 `77` 日英ペアでエラー 0。

---

## 4. Gate 3 — 品質スイート・パッケージ・作業ツリー清浄性

- [x] `[Automated]` `ruff check backend scripts`、`.venv` Python `3.15.0` `pytest`、およびクリーンルーム Python `3.12.16`（`release.yml` 同等）で全 `786` 件のバックエンドテストが通過。
- [x] `[Automated]` フロントエンド `npm ci`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit`（`23 ファイル / 80 件`）, `npm run build`（`40` ルート項目 / 静的ページ `29` 生成）, `npm run sbom`, および Playwright E2E（`4 passed`）がすべて通過。
- [x] `[Automated]` POSIX スクリプト `12` 本の `bash -n`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet`、および `release.yml` 同等ドライラン（`SectorTail-v0.0.7.zip` `879` ファイル、Python SBOM `80` コンポーネント、Node SBOM `670` コンポーネント、`sha256sum -c` OK、テスト/`docs/release/` 混入 0）が通過し、`dist/` とツール生成ノイズを撤去済み。

---

## 5. Gate 4 — GitHub PR・タグ作成・リリース後確認（手動）

- [ ] `[Human]` GitHub Desktop で `dev` へコミット・Push し、`main` 向け PR の全 CI チェック（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`, `Frontend`, `Browser E2E Smoke`, `Dependency Security & Docker Build`, `lint`, `design-lint`、`--check-git-diff origin/main` 含む）が緑であることを確認する。
- [ ] `[Human]` `dev` → `main` をマージし（`dev` ブランチは削除しない）、GitHub Desktop で `main` へ切替・Pull 後に注釈付きタグ `v0.0.7` を作成・Push する。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による 5 アセット（`SectorTail-v0.0.7.zip`, `SectorTail-v0.0.7.zip.sha256`, `SectorTail-v0.0.7.python.sbom.cdx.json`, `SectorTail-v0.0.7.node.sbom.cdx.json`, `SHA256SUMS.txt`）公開を確認し、**Set as the latest release** を有効にしてリリースノートを公開後、ステージングで `/admin/update`（`v0.0.6` → `v0.0.7`）および Discord／Bedrock 動作をスモーク確認する。
