# SectorTail v0.0.8 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.8 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的と証跡方針

本テスト計画書は **SectorTail `v0.0.8`** における自動テストおよび手動確認ゲートを定義します。すべての検証結果は、直接実行して確認済みの結果（`[Verified]`）と、Windows CI ランナー・Docker デーモンビルド・Android Termux 実機・本番 `/opt/sectortail` 更新・タグ Push 後の GitHub Actions リリース実行（`[Unverified]` / `[Human]`）を厳密に区別して記録します。

---

## 2. `v0.0.8` で追加・更新した自動テスト範囲

### 2.1 バックエンドテスト群 (`backend/tests/`)
1. **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `test_release_archive_includes_all_repo_app_routes_and_zero_unexpected_drops`（`data/app-info.json` のバージョンを動的読込）、`test_clean_sync_and_snapshot_preserve_nested_servers_and_logs_sources_while_protecting_runtime_dirs`、`test_update_pipeline_rejects_missing_routes_and_rolls_back_on_incomplete_route_manifest` を追加し、`_base_archive_files()` に `REQUIRED_FRONTEND_ROUTE_FILES` を反映。
2. **[`test_core_reliability_platform_and_updater.py`](../../../backend/tests/test_core_reliability_platform_and_updater.py)**: `_build_local_archive_files()` に `REQUIRED_FRONTEND_ROUTE_FILES` を反映。
3. **[`test_qa_audit_scripts.py`](../../../backend/tests/test_qa_audit_scripts.py)**: `test_check_spdx_collects_nested_servers_and_logs_dirs_in_non_git_tree` を追加。

### 2.2 フロントエンド単体・Playwright E2E テスト群 (`frontend/`)
1. **[`CommandPaletteRoutes.test.tsx`](../../../frontend/src/__tests__/CommandPaletteRoutes.test.tsx)**（`3` 件）: `NAV_ITEMS`・`ADMIN_NAV_GROUPS`・`SERVER_SUBROUTES` の全遷移先が実在する `frontend/src/app/**/page.tsx` を指すこと、バックアップが `/servers/srv-1/backup`・メトリクスが `/analytics?server=srv-1`（`/backups` や `/servers/srv-1/metrics` 不在）へ遷移すること、`menu.metrics.read` 未保有の非管理者にメトリクス項目が表示されないことを検証。
2. **[`e2eHelpers.ts`](../../../frontend/e2e/e2eHelpers.ts)**・**[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**（`5` 件）: テスト #5 を追加し、サイドバー遷移（`/servers`, `/files`, `/analytics`, `/alerts`, `/admin/logs`, `/admin/update`）・29 ルート直接 GET HTTP `200`・主要 3 ルートのリロード HTTP `200` を、ブラウザエラー／5xx ゼロ・Next.js 404 非表示・未翻訳 `i18n:` キーゼロで確認。

---

## 3. リリース前必須検証マトリクス

| ゲート区分 | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期と冪等性** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.8`、9 ターゲット一致、再実行差分 0 | 全環境 |
| **BE 静的解析・クリーンルーム試験** | `.venv/bin/ruff check backend scripts`、`.venv/bin/python -m pytest -W default backend/tests`、クリーンルーム Python `3.12` `pytest` | Exit `0`、全バックエンドテスト合格 | Linux / Windows CI |
| **Python 脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`、`No known vulnerabilities found` | 全環境 |
| **静的監査・標準ライブラリ確認** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | 全 Exit `0`、リンク切れ・片側差分ゼロ | リポジトリ全体 |
| **シェル構文・Compose 検証** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **FE CI・E2E・ライセンス検証** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`、High/Critical 脆弱性 0、ライセンス警告／エラー 0、E2E `5 passed` | Linux / Windows CI |
| **ZIP 展開ビルド・SBOM・ハッシュ検証** | `release.yml` 同一手順で `SectorTail-v0.0.8.zip` 生成、展開物単体 `next build` と `.next/app-path-routes-manifest.json` 照合、CycloneDX `1.6` Python/Node SBOM、`sha256sum -c` | 全 39 ページ・5 ログ部品を収録・出力、開発ファイル混入 0、ハッシュ `OK` | Linux / CI |

---

## 4. 実環境・公開後の未検証境界

- 稼働中 Docker デーモンによるコンテナイメージフルビルド（`docker build -t sectortail:ci-test .`）（ローカル停止時は GitHub Actions `security-and-container` で検証）。
- Windows 実機 CI（`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`）および Android Termux 実機（`setup-termux.sh`, `start-termux-prod.sh`）。
- ステージング環境での `v0.0.7` → `v0.0.8` 初回 CLI 更新、移行後 Web UI `/admin/update` 疎通確認、およびタグ `v0.0.8` に対する `.github/workflows/release.yml` の 5 アセット公開動作。
