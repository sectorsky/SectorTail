# SectorTail v0.0.1 最終クリーンアップ報告書

**Language / 言語**: [English](FINAL_CLEANUP_REPORT.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. クリーンアップ方針・保護対象

- **整理実施日**: `2026-11-28`（最終リリース検証の完了後、最終文書・リンク再検証の前に実施）
- **厳格非破壊原則**: アプリケーションのソースコード（`backend/`, `frontend/src/`）、正式テスト（`backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/`）、各種スクリプト・設定テンプレート、正式日英ドキュメント（`38` ペア）、承認済み計画書・各種報告書、Git 履歴、および稼働用ランタイム領域（`servers/`, `backups/`, `java_runtimes/`, `logs/`, `.env`, `data/sector_tail.db*`, `data/sftp_host_key`, `data/cache/*`, `.venv/`, `frontend/node_modules/`, `frontend/.next/`, `frontend/public/sw.js`）には一切手を触れていません。

---

## 2. 削除した一時ファイル・ディレクトリと理由

以下の各項目は、Git 非追跡（または `/tmp/` 配下）であり、コード・テスト・ドキュメントから参照されていないことおよび実内容を確認した上で安全に削除しました（`2026-11-28`）:

| 削除対象パス | 削除前実測サイズ | 生成経緯・用途 | 削除理由 |
|---|---|---|---|
| `backend/java_runtimes/` | `0` B（空ディレクトリ） | 過去の `backend/` CWD 実行時に生じた空フォルダ | 空（`total 0`）かつ Git 非追跡を確認（正規配置はルート `java_runtimes/`） |
| `backend/servers/` | `0` B（空ディレクトリ） | 過去の `backend/` CWD 実行時に生じた空フォルダ | 空（`total 0`）かつ Git 非追跡を確認（正規配置はルート `servers/`） |
| `frontend/tsconfig.tsbuildinfo` | `273 KiB` | TypeScript インクリメンタルビルドキャッシュ（`npx tsc`） | Git 非追跡の `.gitignore` 対象キャッシュ（Phase 1 で追跡解除済、必要時自動再生成） |
| `.pytest_cache/` | `82 KiB` | ローカル pytest キャッシュ | テスト実行用一時キャッシュ（クリーン実行では `/tmp` を利用） |
| `.ruff_cache/` | `160 KiB` | ローカル Ruff 静的解析キャッシュ | 静的解析一時キャッシュ（クリーン実行では `--no-cache` を利用） |
| `frontend/test-results/` | `45 B` (`.last-run.json`) | Playwright E2E 実行結果の一時出力 | 一時的なテスト実行状態ファイル |
| `/tmp/st_final_audit_pytest/` | `66 KiB` | Step 0 最終監査実行時の一時 pytest キャッシュ | `/tmp` 上の一時検証キャッシュ |
| `/tmp/st_pip_audit_cache/` | `907 KiB` | Step 0 監査時の `pip-audit` キャッシュ | `/tmp` 上の一時検証キャッシュ |
| `/tmp/st_final_release_dryrun/` | `4.8 MiB` | `SectorTail-v0.0.1.zip`・SBOM・チェックサムの検証用一時生成物 | ドライラン検証完了に伴う `/tmp` 作業領域の回収 |

（※これ以前に実施された Phase 9 清掃分〔`.tmp-release-qa/`、0 バイト `sector_tail.db`、`backend/data/`、`backend/backups/`、空 `.import-staging/`、`backend/.venv/` 等〕は [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) Gate 6 および [RISK_REGISTER.ja.md](RISK_REGISTER.ja.md) `R-OPS-01` に記録済みです。）

---

## 3. 保持した正式成果物および保護対象ファイル

- **人間向け・AI 向け総合入口**: [`README.md`](../../../README.md), [`README.ja.md`](../../../README.ja.md), [`AGENTS.md`](../../../AGENTS.md), [`AGENTS.ja.md`](../../../AGENTS.ja.md), [`backend/AGENTS.md`](../../../backend/AGENTS.md), [`backend/AGENTS.ja.md`](../../../backend/AGENTS.ja.md), [`frontend/AGENTS.md`](../../../frontend/AGENTS.md), [`frontend/AGENTS.ja.md`](../../../frontend/AGENTS.ja.md)。
- **ガバナンス・デザイン・技術ドキュメント**: `DESIGN.{md,ja.md}`, `docs/design-tokens.json`, `CONTRIBUTING.{md,ja.md}`, `SECURITY.{md,ja.md}`, `CODE_OF_CONDUCT.{md,ja.md}`, `CHANGELOG.{md,ja.md}`, `.github/ISSUE_TEMPLATE/*`, `.github/pull_request_template.md`, `LICENSE`, `NOTICE`, および `docs/{en,ja}/` 全 `17` トピックペア。
- **v0.0.1 リリース計画書・監査資料（`docs/release/v0.0.1/` 全 `12` ペア）**: `IMPLEMENTATION_PLAN`, `TEST_PLAN`, `DOCUMENTATION_PLAN`, `README_IMPROVEMENT_PLAN`, `RELEASE_CHECKLIST`, `RISK_REGISTER`, `AUDIT_EVIDENCE`, `DOCUMENTATION_FINAL_AUDIT`, `README_IMPROVEMENT_REPORT`, `FINAL_DOCUMENTATION_INDEX`, [`FINAL_RELEASE_AUDIT.ja.md`](FINAL_RELEASE_AUDIT.ja.md), および本報告書（`FINAL_CLEANUP_REPORT.{md,ja.md}`）。
- **稼働用ランタイム資産とパーミッション保全**: `.env`（`0600`）、`data/sftp_host_key`（`0600`）、`data/sector_tail.db*`（`0600`）、`data/license/{node,python}-licenses.json`、`data/license/validation-report.json`、`data/cache/*`、`servers/`、`backups/`、`java_runtimes/`、`logs/`、`.venv/`、`frontend/node_modules/`、`frontend/.next/`、`frontend/public/sw.js`。

---

## 4. クリーンアップ後のリポジトリ状態・再検証結果

クリーンアップおよび最終ドキュメント更新後に `PYTHONDONTWRITEBYTECODE=1`・`--no-cache` で再確認済み:

- **削除対象の非存在確認**: `backend/java_runtimes/`, `backend/servers/`, `frontend/tsconfig.tsbuildinfo`, `.pytest_cache/`, `.ruff_cache/`, `frontend/test-results/`, および `/tmp/st_*` が完全に消去されていることを確認済み。
- **静的整合性・Ruff (`--no-cache`)**: Step 5 で `check_app_info_sync`, `check_config`, `check_comments --strict`, `check_spdx`, `check_i18n`, `check_design`, `check_docs_sync --strict --require-full-tree`（`38` ペア）, `ruff check backend scripts --no-cache` を再実行して全合格を確認（実測件数は [FINAL_RELEASE_AUDIT.ja.md](FINAL_RELEASE_AUDIT.ja.md) を参照）。
- **リンク・アンカー整合性**: 全 `77` 件の正式 Markdown ファイル（`38` 日英ペア＋`.github/pull_request_template.md`）でリンク切れ `0` 件・アンカー切れ `0` 件を再確認。
- **Git 未改変維持**: 未承認の `commit`・`push`・`tag`・ブランチ変更は **0 件**（`git log -1`: `636241d` のまま維持）。
