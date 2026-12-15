# SectorTail v0.0.5 最終リリース可否監査報告

**Language / 言語**: [English](FINAL_RELEASE_AUDIT.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 総合判定と監査概要

- **総合リリース可否判定**: **`コミット・PR・タグ発行・GitHub Release 公開可能 (READY FOR COMMIT, PR, TAG & GITHUB RELEASE)`** *（`dev` / PR 送信後の GitHub Actions 全マトリックス通過、および公開後の人間による実機確認を前提とする）*
  - **コード・テスト・配布パッケージ**: Ubuntu 環境で実行可能な全バックエンド・フロントエンド・E2E・セキュリティ・静的ガバナンス検査が `0.0.5` 作業ツリーで正常終了しています（`.venv` Python およびクリーン環境 Python `3.12` 双方で `pytest 758 passed`, `ruff`, `uv pip-audit CVE ゼロ`, `npm audit --audit-level=high High/Critical ゼロ`, `tsc`, `eslint`, Vitest `18 ファイル / 52 テスト合格`, Next.js `38 ルート`本番ビルド, Playwright E2E `4 passed`, `validate-licenses.js エラー 0 / 警告 0`, CycloneDX `1.6` SBOM, `docker compose config --quiet`, ローカル `SectorTail-v0.0.5.zip` ドライラン `841` ファイル）。
  - **GitHub CI ＆ `release.yml` 適合性**: `data/app-info.json` (`0.0.5`) と 5 つの生成・マニフェストファイルが完全同期済みで、日英全ペアが `--strict --require-full-tree` と `--check-git-diff origin/main` を通過し、`frontend/src/**` の変更を含むため `design-lint.yml` も停滞せず正常実行されます。
  - **アップグレード案内**: `v0.0.4` 環境からは Web UI `/admin/update` で直接更新可能ですが、`v0.0.1`〜`v0.0.3` からは旧 `ReauthModal` 問題を回避するため引き続き初回のみ CLI／インストーラ／Docker 更新が必要です。

---

## 2. 領域別監査判定表

| 監査領域 | 判定 | 検証済み根拠 |
|---|---|---|
| **未完成サーバー削除・再試行復旧** | **PASS** | [`task_manager.py`](../../../backend/services/task_manager.py)（`task_types` 修正・`purge_server_tasks`）、[`servers.py`](../../../backend/routers/servers.py)（子→親順 FK 安全 `delete_server`・`download-jar` RBAC 統一）、[`server_download_jobs.py`](../../../backend/services/server_download_jobs.py)（`cleanup_stale_part_files`・`supersede_failed_server_notifications`）、および [`ServerCardModals.tsx`](../../../frontend/src/components/server/ServerCardModals.tsx) の直接再試行を `test_server_download_resilience_and_cancel.py`（`11` 件）で検証済み。 |
| **終了済み通知整理・要確認解消** | **PASS** | [`notifications.py`](../../../backend/routers/notifications.py)（`DELETE /api/notifications*`・`409` 保護・`security` 隔離・監査ログ）、[`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py)（既読／再試行済み失敗除外）、[`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx)（**確認済み**）、および通知 UI 群を `test_notification_lifecycle_and_i18n.py`（`5` 件）・`test_dashboard.py`（`7` 件）・`TriageAndNotificationCleanup.test.tsx`（`3` 件）で検証済み。 |
| **アンインストール手順書・ガバナンス** | **PASS** | `data/app-info.json`（`0.0.5`）同期、常設ガイド第 20 番 [`docs/{en,ja}/uninstalling.md`](../../ja/uninstalling.md) 新設、[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md)・`README*`・`AGENTS*`・`docs/{en,ja}/index.md`・`docs/release/v0.0.5/`（`6` ペア）を整備し、全 `65` ペア対訳検査・`818` コメント検査・`843` SPDX 検査・`6465` i18n キー・ライセンス検査（エラー/警告 `0`）・`841` ファイル ZIP ドライランを通過。 |

---

## 3. 残余の未検証項目

- `[Unverified: フル Docker イメージビルド (docker build -t sectortail:ci-test .), reason: ローカル環境では Docker Desktop デーモンソケットが停止中のため, how to verify: dev プッシュ後の GitHub Actions security-and-container ジョブ結果を確認する]`
- `[Unverified: Windows CI マトリックス（windows-latest Python 3.11/3.13・Node 20.18/22）、v0.0.4 → v0.0.5 の Web UI /admin/update 実機確認、および v0.0.5 タグ発行による GitHub Actions release.yml 実実行, reason: 本作業環境は Linux であり Windows 実機やリモート git/タグ操作を行わないため, how to verify: dev プッシュ〜PR CI 全緑〜main マージ〜v0.0.5 タグ発行後に 5 アセット公開と検証環境での疎通確認を実施する]`
