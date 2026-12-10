# 自動化・テレメトリ監視・アラート・通知ガイド (`docs/ja/automation-and-monitoring.md`)

> **Language / 言語**: [English](../en/automation-and-monitoring.md) | **日本語**

SectorTail は定例メンテナンスの自動実行、リアルタイムおよび長期リソース統計の収集、異常アラートの検知とインシデント追跡、そしてアプリ内・Discord・SMTP へのマルチチャネル通知を一貫して提供します。

---

## 1. 多段スケジューラ・Dry-run シミュレータ・承認ゲート

全体スケジューラ（`/admin/scheduler`）およびサーバー別スケジューラ（`/servers/[id]/scheduler`）は `APScheduler`（`SchedulerService`）上で稼働します:

- **連鎖ワークフロー (`SchedulerProfile`)**: Cron 式（`cron`）、一定間隔（`interval`）、1 回実行（`once`）、手動実行（`manual`）、または外部イベントトリガー（`POST /api/scheduler/events`）を起点に、組み込みタスク群（`server_{start,stop,restart,force_stop,force_restart}`, `backup_run_profile`, `clone_server`, `command`, `script`, `wait`, `notify`, `webhook`, `http_request`, `discord_send`, `schedule_{enable,disable}`。ゲーム内通知や保存は `command` タスクで実行）を順序実行できます。
- **Cron 予定確認・Dry-run シミュレータ (`/admin/scheduler/test`, `/servers/[id]/scheduler/test`)**: 副作用を発生させずに次回実行時刻（`POST /api/scheduler/cron/preview`, `POST /api/scheduler/preview`）や保存済み／編集中プロファイルの実行パス（`POST /api/scheduler/profiles/{profile_id}/dry-run`, `POST /api/scheduler/dry-run/draft`）を事前検証できます。
- **実行前確認ゲート (`SchedulerConfirmation`)**: 影響の大きい定例タスクに対し、実行前に管理者による承認／拒否（`/api/scheduler/confirmations`）を挟む運用が可能です。
- **移植性と履歴管理**: プロファイルの複製・JSON エクスポート／インポート、および `SchedulerExecutionLog` による実行履歴追跡に対応しています。

---

## 2. リソース指標・日次ロールアップ・プレイヤー統計・レポート

バックグラウンドループが継続的にメトリクスを収集・集約します:

- **リアルタイム収集 (`METRICS_INTERVAL_SECONDS=10`)**: ホストおよび各 Minecraft プロセスの CPU、メモリ、ディスク使用量、オンラインプレイヤー数を `ServerMetric` へ記録します（Android Termux では SELinux 制約に安全対応）。
- **ロールアップ集約・保持期間制御・エクスポート**: `metrics_downsample.rollup_loop` がサンプルを `MetricRollup`（`5m` / `1h` / `1d`）へ集約して過去ロールアップを整理し、別途日次ループ **`metrics_retention.retention_cleanup_loop`** が生の `ServerMetric` および `PlayerSessionHash` を `AppSetting["metrics_retention_days_default"]`（既定 `30` 日、サーバー個別設定も可。※`v0.0.2` では `.env` の `METRICS_RETENTION_DAYS` とは自動連動しない）に従って整理します。時系列データは `GET /api/metrics/{server_id}/export`（CSV / JSON / XLSX）や `aggregate`, `baseline`, `forecast`, `anomalies`, `heatmap` エンドポイントで取得できます。
- **イベントマーカー・保存済みビュー**: ライフサイクルイベント（`ServerMetricEvent`）の可視化やカスタム分析画面構成（`SavedView`）の保存に対応します。
- **プライバシー配慮済み統計**: プレイヤーセッション記録はハッシュ化済み識別子（`PlayerSessionHash`）で集計します。
- **HTML・PDF レポート (`GET /api/metrics/{server_id}/report`, `.../report/pdf`, `/api/reports/{daily,weekly}/pdf`)**: サーバー別の HTML／印刷用・PDF レポートや日次・週次 PDF サマリーを出力できます。

---

## 3. 異常検知アラートルールとインシデント管理

`/alerts` および `/alerts/incidents` から異常監視を行います:

- **柔軟なルール定義 (`AlertRule`)**: 閾値条件と推奨是正アクションを定義でき、一時サイレンス設定（`/rules/{id}/silence`）および Dry-run 検証（`POST /api/alerts/rules/{id}/dry-run`, `POST /api/alerts/rules/dry-run`）を備えます。
- **インシデントライフサイクル (`AlertIncident` / `AlertIncidentEntry`)**: 検知時にインシデントが起票され、時系列メモ・確認状態・解決履歴を一元管理できます。
- **再認証・承認付き是正アクション**: インシデント画面からの自動／手動復旧アクションは承認フロー（`/incidents/{id}/approve`）および直接実行（`/incidents/{id}/execute`）の両方で `X-Reauth-Token` 再認証と監査ログ記録を伴って安全に実行されます。

---

## 4. アプリ内通知・Discord 連携・SMTP メール通知

- **アプリ内通知 (`/notifications`)**: バックアップ完了、期限付き権限の失効予告（`GRANT_EXPIRY_NOTIFY_MINUTES=60`）、MFA リカバリーコード使用などのセキュリティ警告、アラート通知の既読／未読を一元管理します。
- **Discord Bot・Webhook 連携 (`/api/discord/...`, `/api/servers/{server_id}/discord/credentials`)**: `SECRET_KEY` で暗号化保管される資格情報セット（`DiscordCredentialSet`）を用いてサーバーごとに Bot の起動／停止、双方向チャット中継、スラッシュコマンド応答（`/status`, `/players`, `/server`）、Webhook 通知、疎通テスト（`/webhook-test`）を行えます（Web UI と異なり Discord 向けメッセージテンプレートでは Unicode 絵文字を使用可能）。
- **SMTP メールとチャネルテスト (`/api/alerts/channels/test`, `/alerts`)**: `/alerts` 画面内のチャネル設定パネルから SMTP 設定を保存（`PATCH /api/settings`）し、テストメール送信を実行できます。
