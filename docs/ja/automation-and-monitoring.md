# 自動化・テレメトリ監視・アラート・通知ガイド (`docs/ja/automation-and-monitoring.md`)

> **Language / 言語**: [English](../en/automation-and-monitoring.md) | **日本語**

SectorTail は定例メンテナンスの自動実行、リアルタイムおよび長期リソース統計の収集、異常アラートの検知とインシデント追跡、そしてアプリ内・Discord・SMTP へのマルチチャネル通知を一貫して提供します。

---

## 1. オートメーション（トリガー・条件・アクション）

全体オートメーション（`/admin/automation`）とサーバー別オートメーション（`/servers/[id]/automation`）は、次の 3 つで構成します（`AutomationProfile`、`AutomationService`）。

| 要素 | 役割 | 設定できる内容 |
|---|---|---|
| **トリガー** | 実行のきっかけ | **スケジュール**（`cron` / `interval` / `once` / 手動のみの `manual`）、または **イベント**（最大 20 件。いずれかが発生するたびに 1 回実行） |
| **条件** | 発火時点の確認（任意） | プレイヤー数、前回の成功から遊ばれた時間、サーバーの稼働状態、メンテナンスモード、時間帯、CPU・TPS などの状態と、「直近 N 秒以内にイベントが発生した／していない」の AND / OR / 否定の組み合わせ |
| **アクション** | 順番に実行するアクション | `server_{start,stop,restart,force_stop,force_restart}`, `world_reset`, `backup_run_profile`, `clone_server`, `command`, `script`, `wait`, `notify`, `webhook`, `http_request`, `discord_send`, `automation_{enable,disable}` |

### イベントの扱い

- 1 件の発生につき 1 回だけ実行します。保存または有効化より前のイベントでは実行しません。
- **状態の変化 (`state.changed`)** は、「CPU が 90% 以上」などの条件が成立へ変わったときに 1 回実行します。保存や起動の時点ですでに成立している場合は実行しません。成立中に繰り返す場合は、再発火間隔を指定します。
- **前回の成功から遊ばれた時間 (`player.played_minutes`)** は、そのオートメーションが前回成功してから、だれかが参加していた時間の合計（分）です。保存済みの人数の記録（`server_metrics`）から数えるため、再起動しても失われず、実行に失敗した分は成功するまで残ります。テンプレート「遊び終わったらバックアップ」で使っています。
- 「イベント A と B がそろったとき」は、A と B の両方をトリガーに登録し、条件に「直近 N 秒以内に A が発生」「直近 N 秒以内に B が発生」を追加します。
- オートメーション同士も連鎖できます。無限に続かないよう、連鎖が 8 回を超えると停止します。
- 外部からは `POST /api/automations/events` でイベントを送信できます（例: `{"kind": "webhook", "value": "ci-passed"}`）。

### Discord 送信で使える変数

`{player}` やバックアップ名などの変数は、選んだきっかけから値を得られる場合だけ選択できます。複数のイベントのうち一部でしか得られない変数には「イベントによっては空」と表示します。

### お知らせへの表示

オートメーションごとに `notification_center_mode` を選べます。

| 値 | 表示する結果 | 初期値になる場合 |
|---|---|---|
| `always`（常に表示） | 成功・失敗・見送り | スケジュールの新規作成、v0.0.9 以前からの移行 |
| `on_error`（失敗時のみ） | 失敗のみ | イベントの新規作成 |
| `none`（表示しない） | なし | - |

- 変わるのはお知らせの表示だけです。実行履歴（`AutomationExecutionLog`）、ログ、Discord などの送信には影響しません。
- 実行前の承認依頼と、アプリ内通知（`notify`）アクションの通知は、設定にかかわらず表示します。
- イベントで発火したものの条件を満たさなかった場合は、実行履歴にだけ残ります。
- `on_error` と `none` ではバックアップの進捗も表示しないため、実行中にお知らせからキャンセルできません。
- ホームの「確認すること」も通知を参照するため、`none` にした失敗は表示されません。

### 自動ワールドリセット（`world_reset`）

資源ワールドや企画サーバーのワールドを、好きな周期でリセットできます。サーバー設定の「ワールド」タブにある「自動リセットを設定」か、オートメーションのテンプレートから始められます。

| 設定 | 選択肢 |
|---|---|
| **実行タイミング** | **予定時刻に実行**: 稼働中なら予告（初期値は 5 分前から、0〜60 分）、停止、バックアップ、リセット、起動を続けて行います。停止中だったサーバーは起動しません。<br>**次の起動直前**: 予定時刻には予約だけを行い、次にサーバーを起動するときにリセットします。 |
| **リセット方法** | **地形のみ**（初期値）: 選んだ対象の地形、建築物、エンティティを消去し、同じシード値で作り直します。<br>**ワールド全体を作り直す**: ゲームルールなども初期状態に戻します。シード値（毎回ランダム、現在と同じ、指定）と、プレイヤーデータ、データパックを残すかを選べます。 |
| **対象**（地形のみ） | オーバーワールド、ネザー、エンド、およびサーバー内で見つかったプラグインのワールドと Mod の次元 |
| **バックアップ** | リセットする部分を ZIP に保存し、内容を確認してから消去します。自動リセットで作成した分だけを、新しいものから指定数（初期値 3）残します。確認のうえで作成しない設定にもできます。 |
| **起動直前のリセットに失敗した場合**（詳細設定） | **起動しない**（初期値）: 予約を残し、原因を通知します。<br>**予約を取り消して起動**: 元のワールドで起動します。容量不足などの問題が残ったまま起動するため、保存に失敗するおそれがあります。 |

**予約の扱い**

- 予約は 1 サーバーにつき 1 件です。SectorTail を再起動しても残ります。ワールド管理画面で確認と取り消しができます。
- 手動の起動、再起動、SectorTail 起動時の自動起動、オートメーション、Discord からの起動のいずれでもリセットします。クラッシュ後の自動再起動ではリセットせず、予約を残します。
- SectorTail の停止中に予定時刻を過ぎた場合、「次の起動直前」は 1 件にまとめて予約します。「予定時刻に実行」は見送って通知します。

**安全のための動作**

- 途中で失敗した場合や SectorTail が異常終了した場合は、元のワールドに戻します。戻せなかった場合は、設定にかかわらずサーバーを起動しません。
- 同じサーバーの自動リセットは、前回の成功から 1 時間以内なら見送ります。「今すぐ実行」はこの制限を受けません。
- 消去する地形データがない場合は、何も変更せずに完了とします。サーバーの起動は妨げません。
- リセット中は、起動、バックアップ、手動リセット、ワールドの取り込みと復元を受け付けません。
- 失敗と見送りは、お知らせの表示設定にかかわらず通知します。
- 設定の作成、変更、複製、取り込み、有効化、即時実行、承認には、`server.settings.write` 権限と再認証が必要です。

**エディションごとの違い**

- **統合版**: 地形とプレイヤーデータが同じデータベースに保存されるため、対象を選べず、プレイヤーデータも残せません。
- **Java 版 26.1 より前**: エンダードラゴンの討伐状況は `level.dat` に保存されるため、「地形のみ」でエンドをリセットしても復活しません。「ワールド全体を作り直す」を使ってください。
- **Java 版 26.1 以降のプラグインサーバー**: ワールド全体を作り直しても、追加のワールドは残ります。ネザーとエンドの `paper-world.yml` は初期設定に戻ります。
- **プレイヤーデータを残した作り直し**: プレイヤーは以前と同じ座標に現れるため、新しい地形に埋まることがあります。
- シンボリックリンクを含むワールドと、新旧 2 つの保存形式が混在するワールドはリセットできません。

### テスト・承認・再利用

- **テスト画面 (`/admin/automation/test`, `/servers/[id]/automation/test`)**: 仮想のイベントやサーバー状態を指定し、発火するかと実行内容を副作用なしで確認できます（`POST /api/automations/{automation_id}/dry-run`, `POST /api/automations/dry-run/draft`）。次回の実行予定は `POST /api/automations/preview` で取得できます。
- **今すぐ実行 (`POST /api/automations/{automation_id}/run-now`)**: `bypass_conditions=true` を指定すると条件を無視します。承認と排他グループは適用されます。
- **実行前の承認 (`AutomationConfirmation`)**: 影響の大きい処理は、管理者の承認後に実行できます（`/api/automations/confirmations`）。30 分で期限切れになります。
- **複製・JSON 入出力・テンプレート**: 種別ごとのテンプレートから作成できます。JSON の形式バージョンは 2 で、v0.0.9 以前のファイル（形式バージョン 1）は取り込めません。

---

## 2. リソース指標・日次ロールアップ・プレイヤー統計・レポート

バックグラウンドループが継続的にメトリクスを収集・集約します:

- **リアルタイム収集 (`METRICS_INTERVAL_SECONDS=10`)**: ホストおよび各 Minecraft プロセスの CPU、メモリ、ディスク使用量、オンラインプレイヤー数を `ServerMetric` へ記録します（Android Termux では SELinux 制約に安全対応）。
- **ログ無汚染ハイブリッドプレイヤー監視と 16 種別ケイパビリティ制御 (`server_capabilities.py`, `server_protocol_ping.py`)**: 既定（`metrics_player_probe_mode="auto"`）では、Java 系サーバー／プロキシを TCP Server List Ping (SLP)、Bedrock 系サーバー／プロキシを UDP RakNet Unconnected Ping で照会し、入退室ログ追跡（`log_event_bridge.py`）と統合した共有インメモリスナップショットを `/status`・ダッシュボード `online_players` ウィジェット・`/api/players/{id}/*`・Discord スラッシュコマンドから参照します。`list` 対応ゲームサーバーでは、連続乖離またはオーファン回収直後のみ最短 5 分クールダウンで 1 回だけ RCON 優先 `list` 同期を行います。プロキシ群には `list` を一切送信せず、`mc_xbox_broadcast` 等の非待受補助アプリは CPU/RAM のみ収集して `collection_status="ok"` 扱い（`data_missing` 誤警告を防止）とします。また TPS/MSPT/エンティティ等の監視コマンドは RCON を優先し、stdin 経由時のみ `metrics_console_probe_interval_seconds`（既定 `60` 秒）で間引きます（コンソール生ログの隠蔽フィルタは行いません）。
- **ロールアップ集約・保持期間制御・エクスポート**: `metrics_downsample.rollup_loop` がサンプルを `MetricRollup`（`5m` / `1h` / `1d`）へ集約して過去ロールアップを整理し、別途日次ループ **`metrics_retention.retention_cleanup_loop`** が生の `ServerMetric` および `PlayerSessionHash` を `AppSetting["metrics_retention_days_default"]`（既定 `30` 日、サーバー個別設定も可。※`.env` の `METRICS_RETENTION_DAYS` とは自動連動しない）に従って整理します。時系列データは `GET /api/metrics/{server_id}/export`（CSV / JSON / XLSX）や `aggregate`, `baseline`, `forecast`, `anomalies`, `heatmap` エンドポイントで取得できます。
- **イベントマーカー・保存済みビュー**: ライフサイクルイベント（`ServerMetricEvent`）の可視化やカスタム分析画面構成（`SavedView`）の保存に対応します。
- **プライバシー配慮済み統計**: プレイヤーセッション記録はハッシュ化済み識別子（`PlayerSessionHash`）で集計します。
- **HTML・PDF レポート (`GET /api/metrics/{server_id}/report`, `.../report/pdf`, `/api/reports/{daily,weekly}/pdf`)**: サーバー別の HTML／印刷用・PDF レポートや日次・週次 PDF サマリーを出力できます。

---

## 3. 異常検知アラートルールとインシデント管理

`/alerts` および `/alerts/incidents` から異常監視を行います:

- **柔軟なルール定義 (`AlertRule`)**: 7 種のワンクリックプリセット（`high_cpu`, `high_memory`, `low_tps`, `low_disk`, `high_mspt`, `low_uptime`, `player_spike`）や指標・詳細項目のツールチップ付きで閾値条件と推奨是正アクションを定義でき、一時サイレンス設定（`/rules/{id}/silence`）および Dry-run 検証（`POST /api/alerts/rules/{id}/dry-run`, `POST /api/alerts/rules/dry-run`）を備えます。画面では内容を 1 文で表示します。「知らせる時間帯」は表示中のタイムゾーンで入力し、API には UTC の分（`start_minute` / `end_minute`）で保存します。
- **インシデントライフサイクル (`AlertIncident` / `AlertIncidentEntry`)**: 検知時にインシデントが起票され、時系列メモ・確認状態・解決履歴を一元管理できます。
- **再認証・承認付き是正アクション**: インシデント画面からの自動／手動復旧アクションは承認フロー（`/incidents/{id}/approve`）および直接実行（`/incidents/{id}/execute`）の両方で `X-Reauth-Token` 再認証と監査ログ記録を伴って安全に実行されます。

### クラッシュ解析と自動起動の遮断

サーバーが異常終了すると、今回の起動後に作られた `crash-reports/`、JVM の `hs_err_pid*.log`、コンソール出力の順に手がかりを探し、推定原因と、関与が疑われる Mod / プラグイン（最大 3 件）を記録します。解析はサーバー内で完結し、ログを外部へ送信しません。結果はサーバー画面、ログ画面、通知、Discord の `crash` イベントで確認できます。

| 候補の確度 | 根拠 |
|---|---|
| 高 | ローダーが名指しした、または最も内側の例外で最初に現れた Mod（`modid@version` や JAR 名で特定できるもの） |
| 中 | 外側の例外に現れた Mod、または最も内側の例外のクラスを含む JAR |
| 低 | Mixin の差し込み処理など、それ以外の一致 |

候補はログからの推定であり、原因とは限りません。Mod が自動で無効化されることはありません。メモリ不足では、発生箇所が原因を示さないため候補を表示しません。

次のいずれかに当てはまると、自動での起動・再起動を遮断します:

- 連続クラッシュ、または 30 分以内のクラッシュが「クラッシュ時の最大再起動回数」（既定 3 回）を超えた。
- Java のバージョン不一致、無効な JVM 引数、必須 Mod の不足など、再起動しても解消しない原因と判断した。
- 手動で起動した後、約 3 分間の安定を確認する前に再びクラッシュした。
- 自動再起動でプロセスを起動できなかった。

遮断中は、クラッシュ後の自動再起動、SectorTail 起動時の自動起動、オートメーションとバックアップの付随処理による起動・再起動を見送ります。オートメーションの実行履歴には見送った理由が残ります。画面や Discord からの手動起動は遮断中も可能で、起動すると遮断は解除されます。起動せずに解除する場合は、サーバー画面の「起動せずに遮断を解除」を使います。時間の経過では解除されません。

終了コードが 0 でも、直前にクラッシュレポートの保存が記録されていればクラッシュとして扱います。プレイヤーのチャットやコマンドは判定に使いません。

---

## 4. アプリ内通知・Discord 連携・SMTP メール通知

- **アプリ内通知 (`/notifications`)**: バックアップ完了、期限付き権限の失効予告（`GRANT_EXPIRY_NOTIFY_MINUTES=60`）、MFA リカバリーコード使用などのセキュリティ警告、アラート通知の既読／未読を一元管理します。
- **Discord Bot・Webhook 連携 (`/api/discord/...`, `/api/discord/credentials`, `/api/discord/placeholders`, `/api/discord/templates`, `/api/servers/{server_id}/discord/...`)**: `SECRET_KEY` で暗号化保管される接続情報（`DiscordCredentialSet`）を用い、サーバー別 Discord Bot を登録済みの Bot の接続情報（`minecraft_servers.discord_bot_credential_id`・`default_channel_id` フォールバック・削除時 HTTP `409 Conflict` ガード・無効化時自動停止・トークン更新時の稼働中 Bot 限定再起動）または従来の個別トークンへ紐づけて起動／停止できます。あわせてカスタマイズ可能な双方向チャット中継（`plain` / `embed` / `webhook_persona` の MC→Discord 方式・`2d`/`3d` アバター、Discord→MC 書式／色／Bedrock `tellraw|say`・`clean_content`/カスタム絵文字整形）および 6 イベント別通知制御（`start`, `stop`, `crash`, `restart`, `force_kill`, `backup`。`minecraft_servers.discord_config_json` に保存）、スラッシュコマンド応答（`/status`, `/players`, `/server`）、従来型 Webhook 通知疎通（`/webhook-test`）、および接続情報ごとのテスト送信（`POST .../credentials/{credential_id}/test`）を行えます。サーバーイベント・チャット中継・オートメーションの `discord_send`・アラート通知のすべてで単一パス 42 変数エンジン・安全既定の `allowed_mentions`（`{"parse": []}`）・イベント固有 `trigger_meta` 伝播（連続参加イベントは FIFO 直列実行）・多段 2D/3D アバター解決（揮発性プレイヤー識別キャッシュ・Floodgate UUID→XUID・Mojang／GeyserMC／`mcprofile.io`／HTTP 検証済み `mc-api.io`・`MHF_Steve` フォールバック、TTL キャッシュ付き）・空 Markdown 装飾 Embed フィールド除外・ローカル `server-icon.png` の `attachment://server-icon.png` multipart 添付・組み込み 17 プリセット・DB 保存型カスタムテンプレート（`DiscordMessageTemplate`）・項目別検索＆URL 自動絞り込み対応 `+ 変数` ピッカー（PC ポップオーバー／スマホ ボトムシート）・レスポンシブライブプレビュー（`DiscordResponsiveWorkspace`: PC 2 カラム追従、スマホ編集／プレビュータブ切替、全画面モーダル）を共有します。オートメーションの `discord_send` Bot タスクは Discord REST API v10（`POST /channels/{channel_id}/messages`）へ直接送信し、タスク側の `channel_id` 指定で接続情報に登録したチャンネル ID を上書きできるほか、HTTP `401` / `403` / `404` / `429` 等の詳細な失敗理由を `AutomationExecutionLog` 実行履歴へ記録します（Web UI と異なり Discord 向けメッセージテンプレートでは Unicode 絵文字を使用可能）。
- **SMTP メール・アラート Discord Embed・チャネルテスト (`/api/alerts/channels/test`, `/alerts`)**: `/alerts` 画面内のチャネル設定パネルから SMTP 設定（プリセット付き）および重要度色付きアラート Discord Embed テンプレート（`alert_discord_template_json`）を保存（`PATCH /api/settings`）し、`"email"` / `"webhook"` / `"discord"` のテスト送信を実行できます。
