# SectorTail v0.0.5 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリーススコープと目的

SectorTail **`v0.0.5`** は、アップグレード後などに発生する未完成サーバーの削除・ダウンロード再試行時 HTTP 500 デッドロックを根本修正し、終了済み通知の削除およびダッシュボード「ステータス＆要確認」からのワンクリック解消、ServerCard 上での直接ダウンロード再試行、さらに OS・導入媒体別の常設アンインストールガイドを、**Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的）** 互換性を維持したまま提供するリリースです：

- **バージョン正本 ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.5"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較ベース**: `origin/main`（`v0.0.4` ベースライン）→ `dev`（`v0.0.5` リリース候補）。
- **アップグレード経路の補足**: `v0.0.4` 稼働環境からは Web UI `/admin/update`（オンライン更新および手動 ZIP）で直接 `v0.0.5` へ更新できます。`v0.0.1`〜`v0.0.3` 稼働環境は旧版 `ReauthModal` z-index 不具合を回避するため、引き続き初回のみ CLI／インストーラ／Docker 再ビルドで更新してください。

---

## 2. 実装済み技術変更の詳細

### 2.1 未完成サーバー削除・FK 整合整理・ダウンロード再試行改善
1. **`TaskManager` 引数整合とタスク記憶掃除 ([`task_manager.py`](../../../backend/services/task_manager.py), [`servers.py`](../../../backend/routers/servers.py))**:
   - `TaskManager.has_active_task_for_server` にオプション引数 `task_types` を追加し、メモリ上に進行中タスクが存在しない状態で `DELETE /api/servers/{server_id}` または `POST /api/servers/{server_id}/download-jar` を呼んだ際の `TypeError` (HTTP 500) を解消しました。
   - サーバー削除時にメモリ上のタスク状態を除去する `TaskManager.purge_server_tasks(server_id)` を追加しました。
   - `POST /api/servers/{server_id}/download-jar` の RBAC 判定を `/download/cancel` と統一（`admin`・グローバル `server.update`・対象スコープ内 `server.create`）しました。
2. **`PRAGMA foreign_keys=ON` 下での安全な子→親順削除と監査記録整合 ([`servers.py`](../../../backend/routers/servers.py))**:
   - `delete_server` が ORM `delete(Model)` / `update(Model)` を用いて全依存テーブルをトポロジカルな子→親順（`ServerPortMapping`、`TunnelEndpoint`、メトリクス・ロールアップ・イベント・プレイヤーハッシュ、`AlertIncidentEntry`→`AlertIncident`→`AlertRule`、`SchedulerConfirmation`/`SchedulerExecutionLog`→`SchedulerProfile`、`ScheduledTask`、`Backup`→`BackupProfile`、`NotificationRead`→`Notification`、`RoleServerScope`、委譲権限、タグ、Discord 認証情報、`ImportSession`、`AuditLog`）で削除・更新し、削除監査レコードは `server_id=None` で記録して同一トランザクション内の孤立 FK 違反を防止したうえで `triage.updated` / `notification.deleted` イベントを発行するよう堅牢化しました。
3. **境界検証付き `.part` 掃除と ServerCard 直接再試行 ([`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`ServerCard.tsx`](../../../frontend/src/components/server/ServerCard.tsx), [`ServerCardModals.tsx`](../../../frontend/src/components/server/ServerCardModals.tsx), [`useServerCardActions.ts`](../../../frontend/src/components/server/useServerCardActions.ts))**:
   - 再試行時に `resolve_within` 境界付き `cleanup_stale_part_files` および `supersede_failed_server_notifications` を実行するよう実装しました。
   - 確認モーダルを `ServerCardModals.tsx` へ分離（`ServerCard.tsx` 300 行上限遵守）し、停止中の未完成（`!jar_ready`）サーバーカードへ **ダウンロードを再試行** ボタンを追加しました。

### 2.2 終了済み通知削除 API/UI とダッシュボード要確認解消
1. **通知削除・一括整理エンドポイント ([`notifications.py`](../../../backend/routers/notifications.py), [`audit_service.py`](../../../backend/services/audit_service.py))**:
   - 管理者または本人宛て通知所有者が終了済み通知（`success`/`failed`/`cancelled`）を削除できる `DELETE /api/notifications/{notification_id}` および `DELETE /api/notifications`（実行中 `running`/`cancelling` は `409` 保護、`security` 通知は隔離、監査アクション `AuditAction.NOTIFICATION_DELETE` / `NOTIFICATION_CLEAR` 記録）を実装しました。
   - [`NotificationCenter.tsx`](../../../frontend/src/components/NotificationCenter.tsx)・[`notifications/page.tsx`](../../../frontend/src/app/notifications/page.tsx)・[`NotificationCardItem.tsx`](../../../frontend/src/components/notifications/NotificationCardItem.tsx)・[`NotificationCardActions.tsx`](../../../frontend/src/components/notifications/NotificationCardActions.tsx)・[`useNotificationActions.ts`](../../../frontend/src/hooks/useNotificationActions.ts)・[`notificationStore.ts`](../../../frontend/src/lib/notificationStore.ts) に個別削除・**終了済みを削除** 操作と、折りたたみ済み失敗通知の即時 **再試行** 表示を追加しました。
2. **ダッシュボード要確認の除外条件と即時確認操作 ([`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py), [`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx), [`useDashboard.ts`](../../../frontend/src/hooks/useDashboard.ts))**:
   - ダッシュボード要確認集約から実行ユーザーが既読化（`NotificationRead`）または `detail.superseded_by_retry == true` となった失敗通知を除外するよう修正しました。
   - `useDashboard.ts` に `acknowledgeFailedNotification` を追加し、`TriageWidget.tsx` の各失敗通知行へ **確認済み** ボタンを配置しました。

### 2.3 クロスプラットフォーム・アンインストールガイド整備と文書同期
1. **常設ガイド第 20 番目 ([`docs/en/uninstalling.md`](../../en/uninstalling.md), [`docs/ja/uninstalling.md`](../../ja/uninstalling.md))**:
   - Ubuntu `systemd`（`/opt/sectortail`）・Ubuntu 手動（Git/ZIP）・Windows 10/11・Docker / Docker Compose・Android Termux の 5 環境について「データ保持削除」と「完全削除」の双方を日英対称で文書化しました。
   - `README.{md,ja.md}`・`docs/{en,ja}/index.md`（全 `20` ガイド）・`getting-started.md`・`deployment.md`・`operations.md`・`updating-and-rollback.md`・`troubleshooting-and-faq.md`・`user-guide.md`・`api-and-websocket.md` を相互リンクし、`0.0.5` の SSOT とリリース統制文書を同期しました。

---

## 3. 主要変更ファイル一覧

| コンポーネント / 領域 | 区分 | `v0.0.5` における役割 |
|---|---|---|
| [`task_manager.py`](../../../backend/services/task_manager.py), [`servers.py`](../../../backend/routers/servers.py), [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) | 修正 | `task_types` 修正、`purge_server_tasks`、子→親順 FK 安全 `delete_server`、`.part` 掃除・既読代替・RBAC 統一 |
| [`notifications.py`](../../../backend/routers/notifications.py), [`dashboard_triage_service.py`](../../../backend/services/dashboard_triage_service.py), [`audit_service.py`](../../../backend/services/audit_service.py) | 修正 | `DELETE /api/notifications*`、`409`/セキュリティ保護、監査ログ、既読／再試行済み要確認除外 |
| [`ServerCard.tsx`](../../../frontend/src/components/server/ServerCard.tsx), [`ServerCardModals.tsx`](../../../frontend/src/components/server/ServerCardModals.tsx), [`TriageWidget.tsx`](../../../frontend/src/components/dashboard/widgets/TriageWidget.tsx), 通知 UI 群 | 新規・修正 | 直接 **ダウンロードを再試行**、要確認 **確認済み**、個別削除／**終了済みを削除**、折りたたみ失敗時即時再試行 |
| [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/ja_JP.json), [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), 回帰テスト群 | 新規・修正 | 日英辞書・フォールバック補完、Pytest・Vitest 回帰テスト（`TriageAndNotificationCleanup.test.tsx` 等） |
| [`docs/en/uninstalling.md`](../../en/uninstalling.md), [`docs/ja/uninstalling.md`](../../ja/uninstalling.md), [`data/app-info.json`](../../../data/app-info.json) + 生成物 + 日英ガイド + `docs/release/v0.0.5/*` | 新規・修正 | OS 別アンインストールガイド第 20 番、`0.0.5` SSOT、Issue テンプレート更新、6 組のリリース統制文書群 |
