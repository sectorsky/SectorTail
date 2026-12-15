# SectorTail v0.0.3 リリース監査・検証エビデンス記録

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.3 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査対象と完全性保証

- **対象ブランチ状態**: `dev`（比較ベース `origin/main` の `v0.0.2` → `v0.0.3` リリース候補状態）。
- **記録方針**: 以下に示す合格件数・ハッシュ・所要時間・判定はすべて `0.0.3` 作業ツリーに対する実コマンド実行結果から直接観測した値であり、Windows・Termux・Docker デーモン・特権ホスト再起動・GitHub 公開基盤を必要とする項目は推測せず `[Unverified]` として明記します。

---

## 2. 実測検証エビデンス一覧 (`[Verified]`)

| 検査項目 / スイート | 実行コマンド | 実測結果 |
|---|---|---|
| **SSOT メタデータ同期** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0` — 全 `9` 対象が `data/app-info.json` と完全一致（`name=SectorTail`, `version=0.0.3`, `license=GPL-3.0-or-later`） |
| **Backend Ruff Lint** | `ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **Backend Pytest 全件** | `.venv/bin/python -m pytest -W default backend/tests` ＆ クリーン環境 Python `3.12.16` | Exit `0` — `.venv` Python `3.15.0` で `753 passed, 96 warnings in 71.27s`、クリーン環境 Python `3.12.16`（新規一時 DB＋既定 `CORS_ORIGINS`）で `753 passed, 9 warnings in 90.16s` |
| **Python 依存脆弱性監査** | `pip-audit --cache-dir /tmp/pip-audit-cache`（`backend/requirements.txt` および `backend/requirements-termux.txt`） | Exit `0` — 両ファイルとも `No known vulnerabilities found` |
| **設定・コメント規約検査** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` 合格、`check_comments` は `815` ファイルを検査し違反ゼロ |
| **SPDX・i18n・UI デザイン** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `840` ファイル、`check_i18n` `6452`/`6452` キー（フォールバック `1210` 対・未定義 `0`）、`check_design` 合格 |
| **日英対訳・PR 差分同期** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` ＋ `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — 全有効日英ペア（`v0.0.1`・`v0.0.2`・`v0.0.3`・常設/運用文書）で構造不備ゼロ・リンク切れゼロ・片側 PR 差分ゼロ |
| **Shell 構文・Docker Compose** | 主要 `9` 本の `bash -n` ＋ `docker compose config --quiet` | Exit `0` — [`recover-admin.sh`](../../../recover-admin.sh)、[`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh)、[`rollback.sh`](../../../rollback.sh)、全 `start-{ubuntu,termux}-*`、[`deploy/docker-entrypoint.sh`](../../../deploy/docker-entrypoint.sh) を確認 |
| **Frontend ビルド・単体・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` パッケージ、High/Critical CVE `0` 件（low `1` 件）、`tsc`・`eslint` 合格、Vitest `16` ファイル / `43` テスト合格、Next.js ビルド（`38` ルート）、`validate-licenses.js` `0 error(s) / 0 warning(s)`、CycloneDX `1.6` SBOM 生成 |
| **Playwright ブラウザ E2E** | `cd frontend && npm run test:e2e`（`/usr/bin/google-chrome`） | Exit `0` — `4 passed (24.0s)` |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive(..., "0.0.3")` | Exit `0` — `SectorTail-v0.0.3.zip`（`838` ファイル、ルート `SectorTail-v0.0.3/`、`sha256=8cb0ad01528e7544a4efcc0ca6f5e0e55c4643548422306f168530f237dffb49`）、確認後に `rm -rf dist` で掃除済み |

---

## 3. 実機・外部基盤制約に伴う未検証項目 (`[Unverified]`)

- `[Unverified: node:22-bookworm-slim によるフル Docker イメージビルド (docker build -t sectortail:ci-test .), reason: ローカル環境では Docker Desktop デーモンソケット (/home/sectorsky-server/.docker/desktop/docker.sock) が停止中のため, how to verify: dev プッシュ後の GitHub Actions security-and-container ジョブ結果を確認するか、Docker 稼働ホストで docker build -t sectortail:ci-test . を実行する]`
- `[Unverified: Windows ランナー CI（windows-latest Python 3.11/3.13・windows-latest Node 20.18/22・recover-admin.bat）および Android Termux 実機動作確認, reason: 本作業環境は Linux であり Windows / Termux 実機を持たないため, how to verify: dev/PR 送信後の GitHub Actions マトリックスと実機ランチャーで確認する]`
- `[Unverified: 実ホスト systemd サービスの再起動、稼働中複数インスタンスのポート分離実機疎通、および v0.0.3 タグによる GitHub Actions release.yml 実実行, reason: 稼働中ホストサービスを停止せず commit/push/PR/タグ発行はメンテナ手動実施とするため, how to verify: リリース手順完了後に CI・release.yml の 5 アセット生成・実機更新疎通を確認する]`
