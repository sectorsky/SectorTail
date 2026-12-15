# SectorTail v0.0.5 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. テスト方針と証跡基準

本計画書は **SectorTail `v0.0.5`** における自動テストおよび手動検証ゲートを定義します。すべての検証結果は、ローカル実コマンドで直接確認した実績（`[Verified]`）と、Windows CI・Docker デーモンビルド・実機再起動・タグ発行後ワークフローに依存する未検証項目（`[Unverified]` / `[Human]`）を明確に区別して記録します。

---

## 2. `v0.0.5` で追加・拡充した自動テスト網羅範囲

1. **[`backend/tests/test_server_download_resilience_and_cancel.py`](../../../backend/tests/test_server_download_resilience_and_cancel.py)**（計 `11` 件）:
   - `test_download_jar_retry_when_idle_cleans_part_files_and_supersedes_notifications`: 非稼働時の `POST /api/servers/{server_id}/download-jar` が `task_types` の `TypeError` (HTTP 500) なしに開始し、境界内 `.part` ファイルを掃除し、既存失敗通知を `superseded_by_retry=True` かつ既読化することを検証。
   - `test_delete_incomplete_server_when_idle_and_with_fk_constraints`: 非稼働時の `DELETE /api/servers/{server_id}` が SQLite `PRAGMA foreign_keys=ON` 下でも全依存レコードを子→親順で削除し、`TaskManager` 状態を掃除して `server_delete` を `server_id=None` で記録することを検証。
2. **[`backend/tests/test_notification_lifecycle_and_i18n.py`](../../../backend/tests/test_notification_lifecycle_and_i18n.py)**（計 `5` 件）:
   - `test_notification_delete_and_clear_finished_rbac_and_guards`: `DELETE /api/notifications/{id}` および `DELETE /api/notifications` が管理者・所有者認可を強制し、実行中 `running`/`cancelling` を `409` 保護し、`security` 通知を隔離して監査ログへ記録することを検証。
3. **[`backend/tests/test_dashboard.py`](../../../backend/tests/test_dashboard.py)**（計 `7` 件）:
   - `test_dashboard_triage_excludes_read_and_superseded_failed_notifications`: 既読済みおよび `superseded_by_retry=True` の失敗通知がダッシュボード要確認集約から除外されることを検証。
4. **[`frontend/src/__tests__/TriageAndNotificationCleanup.test.tsx`](../../../frontend/src/__tests__/TriageAndNotificationCleanup.test.tsx)**（`3` 件）:
   - `TriageWidget` の **確認済み** ボタン発火および `NotificationCardItem` の折りたたみ時即時 **再試行**／削除制御を検証（Vitest 計 `18` ファイル / `52` テスト）。

---

## 3. リリース前必須検証マトリックス

| 検査カテゴリ | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期検査** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.5`、全 9 対象一致 | 全環境 |
| **Backend Lint ＆ 全テスト** | `ruff check backend scripts`、`.venv` Python、クリーン環境 Python `3.12` で `pytest -W default backend/tests` | Exit `0`、全 `758` 件合格 | Linux / Windows CI |
| **Python 脆弱性監査** | `uv pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`、`No known vulnerabilities found` | 全環境 |
| **静的コンプライアンス一式** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | 全 Exit `0`、リンク切れ・片側差分 `0` | リポジトリ全体 |
| **Shell 構文 ＆ Compose** | 主要 POSIX スクリプトの `bash -n` ＋ `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`、Vitest `52` 件＋E2E `4` 件合格、High/Critical CVE `0`、ライセンス不備 `0` | Linux / Windows CI |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive` による `SectorTail-v0.0.5.zip` 検証 | ルート `SectorTail-v0.0.5/`・`uninstalling.md` 同梱・`backend/tests/` や `docs/release/` 非混入 | Linux / Windows |

---

## 4. 実機・公開基盤制約に伴う未検証境界

- 稼働中 Docker デーモン上でのフルイメージビルド（`docker build -t sectortail:ci-test .`）（GitHub Actions `security-and-container` で検証）。
- Windows 実機ランナー（`windows-latest` Python `3.11`/`3.13`、Node `20.18`/`22`、`start-windows-*.bat`、`recover-admin.bat`）および Android Termux 実機確認。
- ステージング環境での `v0.0.4` → `v0.0.5` Web UI `/admin/update` 実ブラウザ疎通テスト、および `v0.0.5` タグ発行による `.github/workflows/release.yml` 5 アセット自動公開確認。
