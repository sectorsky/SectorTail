# SectorTail v0.0.3 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.3 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.3`** は `v0.0.2` ベースライン（[`docs/release/v0.0.2/`](../v0.0.2/FINAL_RELEASE_AUDIT.ja.md)）を土台として、**Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的対応）** の完全互換性を維持したまま、セキュリティ・ダウンロード信頼性・緊急復旧・複数インスタンス運用の 4 領域を抜本強化するリリースです。

- **正本メタデータ (SSOT: [`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.3"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較基準**: `origin/main`（`v0.0.2` ベースライン）→ `dev`（`v0.0.3` リリース候補）。
- **互換性維持方針**: `data/app-info.json` 正本同期、クリーンアーカイブ自己更新規約（[`update_archive.py`](../../../backend/services/update_archive.py)）、RBAC 境界、SQLite WAL 安全性を一切損なわず拡張しています。

---

## 2. 実装アーキテクチャと主な変更内容

### 2.1 Docker Node.js 22 LTS ベースイメージ刷新
1. **EOL 済み Node.js 20 の脆弱性対策**: [`Dockerfile`](../../../Dockerfile) のフロントエンドビルドおよびランタイムコピー元を EOL 済みの `node:20-bookworm-slim` から `node:22-bookworm-slim`（Node.js 22 LTS `22.24.0+`、2026 年 12 月公開の `CVE-2026-143941`〜`CVE-2026-143948` 対策）へ移行しました。
2. **検証・文書同期**: [`test_docker_and_container_mode.py`](../../../backend/tests/test_docker_and_container_mode.py)、`AGENTS*.md`、[`docs/en/deployment.md`](../../en/deployment.md)、[`docs/ja/deployment.md`](../../ja/deployment.md)、[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md) を日英対称で更新しました。

### 2.2 Bedrock 等のサーバーダウンロード耐障害性向上・キャンセル・起動時修復
1. **HTTP/2・IPv4 フォールバックとタイムアウト制御 ([`server_download.py`](../../../backend/services/server_download.py), [`config.py`](../../../backend/core/config.py))**:
   - `.env` / `Settings` へ正の整数検証付きタイムアウト設定（`SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS=30`、`SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS=60`、`SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS=900`）を追加しました。
   - 64KB チャンクごとの過剰な SQLite 通知更新を `ThrottledSetupNotifier` へ置換し、Bedrock サイズ上限のフォールバック参照（`IMPORT_MAX_EXTRACT_BYTES`）を修正、全 16 サーバー種別へ HTTP/2 優先＋自動 IPv4・HTTP/1.1 フォールバック（`stream_url_to_file_with_resilience`）を導入しました。
   - `create_server` 時の二重バックグラウンドタスク起動を解消し、ZIP 破損（`BadZipFile`）・タイムアウト・キャンセル・例外時に一時ファイルやサブプロセスを確実に掃除する構成へ改修しました。
2. **キャンセル API・起動時孤立ジョブ修復・UI 操作 ([`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`servers.py`](../../../backend/routers/servers.py))**:
   - ジョブ追跡レジストリ、二重起動 `409` ガード、サーバー削除時の自動中断、`POST /api/servers/{server_id}/download/cancel`（RBAC・監査ログ `server_download_cancel`）、および `TaskManager` の `cancelling`/`cancelled` 状態を追加しました。
   - 起動時の `_reconcile_orphaned_job_notifications`（`server` / `backup` / `restore`）修復、ならびに `ServerCard` と `NotificationCardItem` での即時キャンセル／失敗・キャンセル通知の `retry_endpoint` ワンクリック再試行を実装しました。

### 2.3 クロスプラットフォーム管理者緊急回復機能
1. **ホスト信頼境界コアサービスと一時パスワード失効 ([`admin_recovery_service.py`](../../../backend/services/admin_recovery_service.py), [`auth.py`](../../../backend/routers/auth.py))**:
   - 復旧対象を `role == "admin"`（または `--create-admin`）へ厳格制限し、TTY `getpass` 対話設定、有効期限付き `0600` 一時パスワード出力（`data/admin_recovery_password.txt`, 既定 `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES=30`, `User.recovery_password_expires_at`）、`--reset-mfa`（`mfa_policy` 維持）、`--reset-passkeys`、`--reactivate`、`--no-password-reset`、全 IP ロック解除、監査記録（`admin.emergency_recovery`, `auth.recovery_password.expired`）をトランザクション実行します。
   - Docker GUI / NAS 向けワンショットトリガー `<DATA_DIR>/RESET_ADMIN_REQUEST`（`ADMIN_RECOVERY_TRIGGER_ENABLED=true`、シンボリックリンク・`4096`B 超・平文 `password=` 拒否、DB 更新前アンリンク、`RecoveryError` 時起動継続）を実装しました。
   - 期限切れ一時パスワードを Web ログイン・MFA・SFTP で拒否するとともに、同一秒内リセット直後の誤失効を防ぐマイクロ秒 `iat_us`（[`security.py`](../../../backend/core/security.py), [`session_service.py`](../../../backend/services/session_service.py)）および Console WebSocket の即時再検証（`4001`/`4003`、[`console.py`](../../../backend/routers/console.py)）を追加しました。
2. **複数インスタンス誤操作防止と情報非露出ヘルプモーダル ([`recover_admin.py`](../../../scripts/recover_admin.py), [`recover-admin.sh`](../../../recover-admin.sh), [`recover-admin.bat`](../../../recover-admin.bat), [`LoginRecoveryHelpModal.tsx`](../../../frontend/src/components/auth/LoginRecoveryHelpModal.tsx))**:
   - `--db-path` ＞ `--env-file` ＞ `--app-dir` ＞ スクリプトルートの優先順位、曖昧な `CWD` および非コンテナ下ターゲット未指定 `--yes` 拒否、CLI 平文 `--password` 拒否（終了コード `2`）、POSIX `root` 自動権限降格と UID 不一致遮断（終了コード `3`）、`--list-admins`・`--dry-run`・事前フィンガープリント確認、API 非通信かつパス非開示のログイン画面ヘルプモーダルを実装しました。

### 2.4 複数インスタンス環境での `.env` `APP_PORT` 反映と Next.js 自己プロキシループ解消
1. **ポート解決優先順位の統一**: 全開発／本番起動スクリプト（`start-{ubuntu,termux,windows}-{dev,prod}*`）、[`startup_supervisor.py`](../../../scripts/startup_supervisor.py)、[`deploy/sectortail.service`](../../../deploy/sectortail.service)、および [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) にて `明示 HOST/PORT` ＞ `.env APP_HOST/APP_PORT` ＞ `0.0.0.0/11443` の解決順と `APP_PORT` 伝播を統一しました。
2. **Next.js `/api/*` 自己プロキシ遮断**: [`frontend/scripts/run-next.js`](../../../frontend/scripts/run-next.js) が `FRONTEND_PORT` を `PORT` へ注入する仕様との衝突を解消するため、[`frontend/next.config.js`](../../../frontend/next.config.js)（`rewrites()`）および [`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts)（`resolveSsrBackendPort()`）が `process.env.PORT` を参照せず `NEXT_PUBLIC_API_URL` ＞ `APP_PORT` ＞ `11443` のみ参照するよう修正し、`ECONNABORTED` / `ECONNRESET` や別インスタンス誤転送を根絶しました。

---

## 3. 主な対象成果物

| コンポーネント / 領域 | 種別 | `v0.0.3` における役割 |
|---|---|---|
| [`Dockerfile`](../../../Dockerfile), [`test_docker_and_container_mode.py`](../../../backend/tests/test_docker_and_container_mode.py) | 変更 | Node.js `22` LTS ベースイメージ刷新と検証 |
| [`server_download.py`](../../../backend/services/server_download.py), [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py), [`servers.py`](../../../backend/routers/servers.py), [`task_manager.py`](../../../backend/services/task_manager.py), [`notification_service.py`](../../../backend/services/notification_service.py), `ServerCard` / `NotificationCard*` | 変更 / 新規 | ダウンロード耐障害化・タイムアウト設定・キャンセル API/UI・起動時孤立修復 |
| [`admin_recovery_service.py`](../../../backend/services/admin_recovery_service.py), [`recover_admin.py`](../../../scripts/recover_admin.py), [`recover-admin.sh`](../../../recover-admin.sh), [`recover-admin.bat`](../../../recover-admin.bat), [`LoginRecoveryHelpModal.tsx`](../../../frontend/src/components/auth/LoginRecoveryHelpModal.tsx), `auth` / `security` / `session_service` / `console` / `database` / `update_archive` | 変更 / 新規 | 管理者緊急回復 CLI/トリガー・一時PW期限・`iat_us` 精度・WS即時遮断 |
| [`next.config.js`](../../../frontend/next.config.js), [`api.ts`](../../../frontend/src/lib/api.ts), `start-*.{sh,bat}`, [`startup_supervisor.py`](../../../scripts/startup_supervisor.py), [`sectortail.service`](../../../deploy/sectortail.service), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) | 変更 | 複数インスタンス `.env` `APP_PORT` 伝播と Next.js 転送先統一 |
| [`data/app-info.json`](../../../data/app-info.json) ＋ 同期先 ＋ 日英文書 ＋ [`admin-recovery.md`](../../ja/admin-recovery.md) ＋ `docs/release/v0.0.3/*` | 変更 / 新規 | `0.0.3` SSOT 更新・バイリンガル文書・6 ペア監査文書一式 |
