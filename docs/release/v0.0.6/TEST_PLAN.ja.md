# SectorTail v0.0.6 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.6 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. テスト方針と証跡基準

本計画書は **SectorTail `v0.0.6`** における自動テストおよび手動検証ゲートを定義します。すべての検証結果は、ローカル実コマンドで直接確認した実績（`[Verified]`）と、Windows CI・Docker デーモンビルド・Android Termux 実機・`/opt/sectortail` 実ホスト更新・タグ発行後ワークフローに依存する未検証項目（`[Unverified]` / `[Human]`）を明確に区別して記録します。

---

## 2. `v0.0.6` で追加・拡充した自動テスト網羅範囲

1. **[`backend/tests/test_system_update.py`](../../../backend/tests/test_system_update.py)**（計 `11` 件）:
   - `test_node_manifest_hash_ignores_app_version_and_strips_node_env`: `compute_node_manifest_deps_sha256` が `package.json` / `package-lock.json`（`packages[""].version`）のアプリバージョン変更のみを除外して依存変更のみを検出すること、および `_run_cmd_sync` が `None` 指定された `NODE_ENV`・`NPM_CONFIG_PRODUCTION`・`NPM_CONFIG_OMIT` を除去することを検証。
   - `test_update_version_bump_skips_npm_and_repairs_missing_dev_deps_with_sanitized_env`: 必須ビルド依存（`@tailwindcss/postcss` 等）が欠損している場合は `NODE_ENV` 解除＋`npm ci --include=dev` で自動修復され、揃っている場合はバージョン番号のみの更新で npm 実行を安全スキップすることを検証。
   - `test_build_failure_diagnostics_and_auto_rollback_rc_and_repair`: 長いスタックトレースより前の `Cannot find module '@tailwindcss/postcss'` が UI 要約とログに残ること、自動ロールバックが `npm run build` の失敗を隠蔽しない（`rolled_back=False`）こと・欠損 `devDependencies` を `--include=dev` で修復してから再ビルドすること、さらに CLI `scripts/rollback_update.py` の自動修復／オフラインスキップ挙動を検証。
2. **[`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py)**（計 `10` 件）:
   - `test_deploy_systemd_unit_hardening_and_env_order` を更新し、`deploy/sectortail.service` に `Environment="NODE_ENV=production"` が含まれないことを検査。
   - `test_setup_and_launcher_scripts_protect_frontend_dev_dependencies` を追加し、`install-ubuntu-service.sh`・`setup-ubuntu.sh`・`setup-termux.sh`・`setup-windows.ps1`・`start-termux-prod.sh`・`scripts/startup_process_ops.py` 全体の `NODE_ENV` スコープ分離を検証。

---

## 3. リリース前必須検証マトリックス

| 検査カテゴリ | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期検査** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.6`、全 9 対象一致 | 全環境 |
| **Backend Lint ＆ 全テスト** | `ruff check backend scripts`、`.venv` Python、クリーン環境 Python `3.12` で `pytest -W default backend/tests` | Exit `0`、全 `762` 件合格 | Linux / Windows CI |
| **Python 脆弱性監査** | `uv run --no-project --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`、`No known vulnerabilities found` | 全環境 |
| **静的検査・標準ライブラリ検証** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | 全 Exit `0`、リンク切れ・片側差分 `0` | リポジトリ全体 |
| **Shell 構文 ＆ Compose** | `12` 本の POSIX スクリプト `bash -n` ＋ `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`、Vitest `52` 件＋E2E `4` 件合格、High/Critical CVE `0`、ライセンス不備 `0` | Linux / Windows CI |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive` による `SectorTail-v0.0.6.zip` 検証 | ルート `SectorTail-v0.0.6/`・`version=0.0.6`・`sectortail.service` 改善反映・`backend/tests/` や `docs/release/` 非混入 | Linux / Windows |

---

## 4. 実機・公開基盤制約に伴う未検証境界

- 稼働中 Docker デーモン上でのフルイメージビルド（`docker build -t sectortail:ci-test .`）（GitHub Actions `security-and-container` で検証）。
- Windows 実機ランナー（`windows-latest` Python `3.11`/`3.13`、Node `20.18`/`22`、`setup-windows.ps1`、`start-windows-*.bat`）および Android Termux 実機確認（`setup-termux.sh`, `start-termux-prod.sh`）。
- 実ホスト `/opt/sectortail`（`v0.0.4`/`v0.0.5` CLI 更新→`v0.0.6`→Web UI `/admin/update`）でのライブ更新疎通、および `v0.0.6` タグ発行による `.github/workflows/release.yml` 5 アセット自動公開確認。
