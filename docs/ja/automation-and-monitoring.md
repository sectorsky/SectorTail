# 自動化・テレメトリ監視・アラート・通知ガイド (`docs/ja/automation-and-monitoring.md`)

> **Language / 言語**: [English](../en/automation-and-monitoring.md) | **日本語**

SectorTail は定例メンテナンスの自動実行、リアルタイムおよび長期リソース統計の収集、異常アラートの検知とインシデント追跡、そしてアプリ内・Discord・SMTP へのマルチチャネル通知を一貫して提供します。

---

## 1. 多段スケジューラ・Dry-run シミュレータ・承認ゲート

全体スケジューラ（`/admin/scheduler`）およびサーバー別スケジューラ（`/servers/[id]/scheduler`）は `APScheduler`（`SchedulerService`）上で稼働します:

- **連鎖ワークフロー (`SchedulerProfile`)**: Cron 式（`cron`）、一定間隔（`interval`）、1 回実行（`once`）、手動実行（`manual`）、ホスト負荷・サーバー状態・プレイヤー参加／退出／在席（Bedrock の `Player connected:` / `Player disconnected:` および Java 各版の公式ログヘッダ検証に基づく）、または外部イベントトリガー（`POST /api/scheduler/events`）を起点に、組み込みタスク群（`server_{start,stop,restart,force_stop,force_restart}`, `backup_run_profile`, `clone_server`, `command`, `script`, `wait`, `notify`, `webhook`, `http_request`, `discord_send`, `schedule_{enable,disable}`。ゲーム内通知や保存は `command` タスクで実行）を順序実行できます。オンデマンド即時実行（`POST /api/scheduler/profiles/{profile_id}/run-now`）では `bypass_conditions=true` により承認ゲート・排他ロックを維持したまま実行条件をバイパスしてタスク動作をテストできます。
- **Cron 予定確認・Dry-run シミュレータ (`/admin/scheduler/test`, `/servers/[id]/scheduler/test`)**: 副作用を発生させずに次回実行時刻（`POST /api/scheduler/cron/preview`, `POST /api/scheduler/preview`）や保存済み／編集中プロファイルの実行パス（`POST /api/scheduler/profiles/{profile_id}/dry-run`, `POST /api/scheduler/dry-run/draft`）を事前検証できます。
- **実行前確認ゲート (`SchedulerConfirmation`)**: 影響の大きい定例タスクに対し、実行前に管理者による承認／拒否（`/api/scheduler/confirmations`）を挟む運用が可能です。
- **移植性・プリセット・履歴管理**: プロファイルの複製・JSON エクスポート／インポート、スターターテンプレート（`countdown_restart`, `periodic_save`, `discord_daily_report`, `player_join_discord_welcome` 等）およびタスク／条件クイックプリセット、さらに `SchedulerExecutionLog` による実行履歴追跡に対応しています。

---

## 2. リソース指標・日次ロールアップ・プレイヤー統計・レポート

バックグラウンドループが継続的にメトリクスを収集・集約します:

- **リアルタイム収集 (`METRICS_INTERVAL_SECONDS=10`)**: ホストおよび各 Minecraft プロセスの CPU、メモリ、ディスク使用量、オンラインプレイヤー数を `ServerMetric` へ記録します（Android Termux では SELinux 制約に安全対応）。
- **ログ無汚染ハイブリッドプレイヤー監視と 16 種別ケイパビリティ制御 (`server_capabilities.py`, `server_protocol_ping.py`)**: 既定（`metrics_player_probe_mode="auto"`）では、Java 系サーバー／プロキシを TCP Server List Ping (SLP)、Bedrock 系サーバー／プロキシを UDP RakNet Unconnected Ping で照会し、入退室ログ追跡（`log_event_bridge.py`）と統合した共有インメモリスナップショットを `/status`・ダッシュボード `online_players` ウィジェット・`/api/players/{id}/*`・Discord スラッシュコマンドから参照します。`list` 対応ゲームサーバーでは、連続乖離またはオーファン回収直後のみ最短 5 分クールダウンで 1 回だけ RCON 優先 `list` 同期を行います。プロキシ群には `list` を一切送信せず、`mc_xbox_broadcast` 等の非待受補助アプリは CPU/RAM のみ収集して `collection_status="ok"` 扱い（`data_missing` 誤警告を防止）とします。また TPS/MSPT/エンティティ等の監視コマンドは RCON を優先し、stdin 経由時のみ `metrics_console_probe_interval_seconds`（既定 `60` 秒）で間引きます（コンソール生ログの隠蔽フィルタは行いません）。
- **ロールアップ集約・保持期間制御・エクスポート**: `metrics_downsample.rollup_loop` がサンプルを `MetricRollup`（`5m` / `1h` / `1d`）へ集約して過去ロールアップを整理し、別途日次ループ **`metrics_retention.retention_cleanup_loop`** が生の `ServerMetric` および `PlayerSessionHash` を `AppSetting["metrics_retention_days_default"]`（既定 `30` 日、サーバー個別設定も可。※`v0.0.9` では `.env` の `METRICS_RETENTION_DAYS` とは自動連動しない）に従って整理します。時系列データは `GET /api/metrics/{server_id}/export`（CSV / JSON / XLSX）や `aggregate`, `baseline`, `forecast`, `anomalies`, `heatmap` エンドポイントで取得できます。
- **イベントマーカー・保存済みビュー**: ライフサイクルイベント（`ServerMetricEvent`）の可視化やカスタム分析画面構成（`SavedView`）の保存に対応します。
- **プライバシー配慮済み統計**: プレイヤーセッション記録はハッシュ化済み識別子（`PlayerSessionHash`）で集計します。
- **HTML・PDF レポート (`GET /api/metrics/{server_id}/report`, `.../report/pdf`, `/api/reports/{daily,weekly}/pdf`)**: サーバー別の HTML／印刷用・PDF レポートや日次・週次 PDF サマリーを出力できます。

---

## 3. 異常検知アラートルールとインシデント管理

`/alerts` および `/alerts/incidents` から異常監視を行います:

- **柔軟なルール定義 (`AlertRule`)**: 7 種のワンクリックプリセット（`high_cpu`, `high_memory`, `low_tps`, `low_disk`, `high_mspt`, `low_uptime`, `player_spike`）や指標・詳細項目のツールチップ付きで閾値条件と推奨是正アクションを定義でき、一時サイレンス設定（`/rules/{id}/silence`）および Dry-run 検証（`POST /api/alerts/rules/{id}/dry-run`, `POST /api/alerts/rules/dry-run`）を備えます。
- **インシデントライフサイクル (`AlertIncident` / `AlertIncidentEntry`)**: 検知時にインシデントが起票され、時系列メモ・確認状態・解決履歴を一元管理できます。
- **再認証・承認付き是正アクション**: インシデント画面からの自動／手動復旧アクションは承認フロー（`/incidents/{id}/approve`）および直接実行（`/incidents/{id}/execute`）の両方で `X-Reauth-Token` 再認証と監査ログ記録を伴って安全に実行されます。

---

## 4. アプリ内通知・Discord 連携・SMTP メール通知

- **アプリ内通知 (`/notifications`)**: バックアップ完了、期限付き権限の失効予告（`GRANT_EXPIRY_NOTIFY_MINUTES=60`）、MFA リカバリーコード使用などのセキュリティ警告、アラート通知の既読／未読を一元管理します。
- **Discord Bot・Webhook 連携 (`/api/discord/...`, `/api/discord/credentials`, `/api/discord/placeholders`, `/api/discord/templates`, `/api/servers/{server_id}/discord/...`)**: `SECRET_KEY` で暗号化保管される資格情報セット（`DiscordCredentialSet`）を用い、サーバー別 Discord Bot を管理対象の Bot 資格情報セット（`minecraft_servers.discord_bot_credential_id`・`default_channel_id` フォールバック・削除時 HTTP `409 Conflict` ガード・無効化時自動停止・トークン更新時の稼働中 Bot 限定再起動）または従来の個別トークンへ紐づけて起動／停止できます。あわせてカスタマイズ可能な双方向チャット中継（`plain` / `embed` / `webhook_persona` の MC→Discord 方式・`2d`/`3d` アバター、Discord→MC 書式／色／Bedrock `tellraw|say`・`clean_content`/カスタム絵文字整形）および 6 イベント別通知制御（`start`, `stop`, `crash`, `restart`, `force_kill`, `backup`。`minecraft_servers.discord_config_json` に保存）、スラッシュコマンド応答（`/status`, `/players`, `/server`）、従来型 Webhook 通知疎通（`/webhook-test`）、および資格情報セット単位の直接テスト送信（`POST .../credentials/{credential_id}/test`）を行えます。サーバーイベント・チャット中継・スケジューラ `discord_send`・アラート通知のすべてで単一パス 42 変数エンジン・安全既定の `allowed_mentions`（`{"parse": []}`）・イベント固有 `trigger_meta` 伝播（連続参加イベントは FIFO 直列実行）・多段 2D/3D アバター解決（揮発性プレイヤー識別キャッシュ・Floodgate UUID→XUID・Mojang／GeyserMC／`mcprofile.io`／HTTP 検証済み `mc-api.io`・`MHF_Steve` フォールバック、TTL キャッシュ付き）・空 Markdown 装飾 Embed フィールド除外・ローカル `server-icon.png` の `attachment://server-icon.png` multipart 添付・組み込み 17 プリセット・DB 保存型カスタムテンプレート（`DiscordMessageTemplate`）・項目別検索＆URL 自動絞り込み対応 `+ 変数` ピッカー（PC ポップオーバー／スマホ ボトムシート）・レスポンシブライブプレビュー（`DiscordResponsiveWorkspace`: PC 2 カラム追従、スマホ編集／プレビュータブ切替、全画面モーダル）を共有します。スケジューラの `discord_send` Bot タスクは Discord REST API v10（`POST /channels/{channel_id}/messages`）へ直接送信し、タスク側の `channel_id` 指定で資格情報セットの既定チャンネル ID を上書きできるほか、HTTP `401` / `403` / `404` / `429` 等の詳細な失敗理由を `SchedulerExecutionLog` 実行履歴へ記録します（Web UI と異なり Discord 向けメッセージテンプレートでは Unicode 絵文字を使用可能）。
- **SMTP メール・アラート Discord Embed・チャネルテスト (`/api/alerts/channels/test`, `/alerts`)**: `/alerts` 画面内のチャネル設定パネルから SMTP 設定（プリセット付き）および重要度色付きアラート Discord Embed テンプレート（`alert_discord_template_json`）を保存（`PATCH /api/settings`）し、`"email"` / `"webhook"` / `"discord"` のテスト送信を実行できます。
