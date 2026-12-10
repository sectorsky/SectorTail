# SectorTail v0.0.2 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.2 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的と検証エビデンス方針

本テスト計画書は **SectorTail `v0.0.2`** における自動テストおよび手動確認ゲートを定義します。すべての検査結果は実コマンドで観測された合格（`[Verified]`）と、特権・実ホスト・公開後操作に依存する未検証項目（`[Unverified]` / `[Human]`）を厳格に区別して記録します。

---

## 2. `v0.0.2` で追加した自動テストカバレッジ

[`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) により 8 件の自動テストを追加しました:
1. **`test_deploy_systemd_unit_hardening_and_env_order`**: [`deploy/sectortail.service`](../../../deploy/sectortail.service) の必須ハードニングディレクティブ、旧 `sectortail-{backend,frontend}.service` の不在、JIT/psutil 阻害設定の非混入、およびすべての `Environment=` が `EnvironmentFile=` より前にあることを検証。
2. **`test_supervisor_stop_timeout_aligns_with_systemd`**: [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) の非コンテナ停止待機 `45.0s` が `TimeoutStopSec=120` 内に余裕をもって収まることを確認。
3. **`test_update_archive_and_rollback_include_service_installer_and_clean_deploy`**: `build_release_archive` が `install-ubuntu-service.sh` と `deploy/sectortail.service` を収録し、`apply_clean_sync` が旧 2 ユニット `.service` のみを掃除して `.sh` の実行権限を保持することを検証。
4. **`test_sqlite_enforce_file_permissions_and_race_safety`**: POSIX 環境で `_enforce_sqlite_file_permissions` が `.db`・`-wal`・`-shm` を `0o600` に制限し、未存在／一時消失パスを安全に無視することを検証。
5. **`test_ubuntu_shell_scripts_syntax_and_cli_guards`**: Ubuntu 系シェルスクリプトの `bash -n` 構文検査、および `/home`・`/root`・`/run/user`・`1024` 未満ポート・ポート重複・`--user root`・単独 `--remove-user` の終了コード `2` 拒否を検証。
6. **`test_fix_permissions_preserves_extensionless_executables`**: `apply_workspace_permissions` が拡張子なし実行バイナリ（`.venv/bin/python`, `next`, `java`, `jspawnhelper`, `bedrock_server`, `cloudflared`）の `+x`（`0o750`）を壊さず、`.sh` へ `+x` 付与、通常設定ファイルを非実行 `0o640`、機密ファイルおよび `data/*.db*` を `0o600` に制限することを検証。
7. **`test_install_script_env_validation_and_unit_rendering`**: `.env` のホームパス拒否、`--migrate-from` 移行元パス拒否（`exit 4`）、`Environment=` 順序を維持した外部 `ReadWritePaths` 付きユニット生成、およびランタイムデータを消さない安全同期を検証。
8. **`test_start_ubuntu_prod_home_delegation_and_rollback_guard`**: `build_systemd_delegate_args` がホーム配下で `--in-place` を付与しないこと、`rollback.sh` の稼働中停止・再帰防止ガード、および `/home/.../.nvm` ランタイムの実体パス拒否を検証。

---

## 3. リリース前必須検証マトリクス

| ゲート分類 | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期検査** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.2`、9 対象同期一致 | 全環境共通 |
| **Backend Lint & テスト** | `ruff check backend scripts && .venv/bin/python -m pytest -W default backend/tests` | Exit `0`、全 735 件パス | Linux / Windows CI |
| **Python 脆弱性検査** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements.txt --progress-spinner=off`（`requirements-termux.txt` 含む） | Exit `0`、`No known vulnerabilities found` | 全環境共通 |
| **リポジトリ静的監査一式** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | すべて Exit `0`、PR 片側差分 0 件 | リポジトリ全体 |
| **Shell 構文 & Compose** | `bash -n install-ubuntu-service.sh start-ubuntu-prod.sh setup-ubuntu.sh rollback.sh && docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend 検証一式** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0`、High/Critical 脆弱性ゼロ、Vitest 35 件パス、ライセンス警告・エラーゼロ | Linux / Windows CI |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive` による `SectorTail-v0.0.2.zip` 生成確認 | ルート接頭辞一致・必須ファイル収録・`backend/tests/` と `docs/release/` 除外 | Linux / Windows |

---

## 4. 実機・公開環境依存の未検証境界

以下は特権実行権限または実 GitHub 公開基盤を必要とするため、メンテナ操作による確認項目として切り分けて管理します:
- Ubuntu 実機の PID 1 `systemd` 環境における `sudo bash install-ubuntu-service.sh` 実行および `systemctl status sectortail.service` 稼働確認。
- `0.0.2` 編集後におけるフル Docker ビルド（`docker build -t sectortail:ci-test .`）および Playwright E2E（`npm run test:e2e`）の実行。
- `dev` PR 上の Windows ネイティブ CI 通過、ならびに `v0.0.2` タグ発行後の `.github/workflows/release.yml` 5 アセット自動生成と `/admin/update` 実機疎通。
