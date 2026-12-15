# SectorTail v0.0.5 リリース監査・検証エビデンス記録

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査対象と完全性保証

- **対象ブランチ状態**: `dev`（比較ベース `origin/main` `v0.0.4` に対する `v0.0.5` リリース候補状態）。
- **記録方針**: 以下に示す合格件数・ハッシュ・所要時間・結果はすべて `0.0.5` 作業ツリーに対する実コマンド実行から直接観測した値であり、Windows ランナー・Docker デーモン・実機再起動・タグ公開基盤を必要とする項目は推測せず `[Unverified]` として明記します。

---

## 2. 実測検証エビデンス一覧 (`[Verified]`)

| 検査項目 / スイート | 実行コマンド | 実測結果 |
|---|---|---|
| **SSOT メタデータ同期** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — 全 `9` 対象が `data/app-info.json` と完全一致（`name=SectorTail`, `version=0.0.5`, `license=GPL-3.0-or-later`） |
| **Backend Ruff Lint** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest 全件** | `.venv/bin/python -m pytest -W default backend/tests` ＆ クリーン環境 Python `3.12` | Exit `0` — `.venv` Python で `758 passed`、クリーン環境 Python `3.12` で `758 passed, 10 warnings in 74.22s` |
| **Python 依存脆弱性監査** | `uv run --no-project --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache`（`backend/requirements.txt` および `backend/requirements-termux.txt`） | Exit `0` — 両ファイルとも `No known vulnerabilities found` |
| **設定・コメント規約検査** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` 合格、`check_comments` は `818` ファイルを検査し違反ゼロ |
| **SPDX・i18n・UI デザイン** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `843` ファイル、`check_i18n` `6465`/`6465` キー（フォールバック `1223` 対・未定義 `0`）、`check_design` 合格 |
| **日英対訳・PR 差分同期** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` ＋ `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — 全 `65` 組の有効日英ペア（`v0.0.1`〜`v0.0.5`・常設 `20` ガイド含む）で不備ゼロ・片側 PR 差分ゼロ |
| **Shell 構文・Docker Compose** | `12` 本の `bash -n` ＋ `docker compose config --quiet` | Exit `0` |
| **Frontend ビルド・単体・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` パッケージ、High/Critical CVE `0` 件（low `1` 件）、`tsc`・`eslint` 合格、Vitest `18` ファイル / `52` テスト合格（`TriageAndNotificationCleanup.test.tsx` `3` 件含む）、Next.js ビルド（`38` ルート / `29` 静的ページ）、`validate-licenses.js` `0 error(s) / 0 warning(s)`、CycloneDX `1.6` SBOM 生成 |
| **Playwright ブラウザ E2E** | `cd frontend && npm run test:e2e`（`0.0.5`） | Exit `0` — `4 passed (18.8s)` |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive(..., "0.0.5")` | Exit `0` — `SectorTail-v0.0.5.zip`（`841` ファイル、ルート `SectorTail-v0.0.5/`、`sha256=67da197d8f3080697ca296b12f9760e41548f48ebd704f0c97e9b39eca8091e1`）、確認後に `rm -rf dist` で掃除済み |

---

## 3. 実機・外部基盤制約に伴う未検証項目 (`[Unverified]`)

- `[Unverified: フル Docker イメージビルド (docker build -t sectortail:ci-test .), reason: ローカル環境では Docker Desktop デーモンソケットが停止中のため, how to verify: dev プッシュ後の GitHub Actions security-and-container ジョブ、または Docker 稼働ホストで確認する]`
- `[Unverified: Windows CI マトリックス（windows-latest Python 3.11/3.13・windows-latest Node 20.18/22・start-windows-*.bat・recover-admin.bat）および Android Termux 実機動作確認, reason: 本作業環境は Linux であり Windows / Termux 実機を持たないため, how to verify: dev/PR 送信後の GitHub Actions マトリックス結果で確認する]`
- `[Unverified: ステージング環境での Web UI /admin/update 実更新検証（v0.0.4 → v0.0.5）、v0.0.5 タグ発行による GitHub Actions release.yml 実実行、および公開後の実機動作検証, reason: 稼働中ホスト環境を変更せず、commit/push/PR/タグ発行はメンテナ手動操作とするため, how to verify: dev プッシュ〜PR 全チェック通過〜main マージ〜v0.0.5 タグ発行後に 5 アセットを確認し、検証環境で更新と未完成サーバー削除・再試行を実施する]`
