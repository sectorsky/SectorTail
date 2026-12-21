# SectorTail v0.0.7 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.7`** は、全 16 サーバー種別ケイパビリティ集中管理とログ無汚染 SLP/RakNet 監視、Bedrock および全コアのアップグレード解決統一、統合版・Java 版のプレイヤー参加/退出検知（2000 行リングバッファ停止不具合を含む）修正、Discord Bot REST API v10 化＋資格情報テスト送信＋条件バイパス即時実行、42 変数統合 Discord エンジン（2D/3D アバター・ローカル `server-icon.png` 添付・組み込み 17 種＋DB カスタムテンプレート `DiscordMessageTemplate` / 44 番目の ORM モデル）、画面横断ツールチップ／プリセット整備、項目別 `+ 変数` ポータルピッカー、レスポンシブ Discord ライブプレビュー、およびスケジューラタスク編集レイアウト改善を **Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的対応）** 向けに提供するリリースです:

- **対象正本（[`data/app-info.json`](../../../data/app-info.json)）**: `name="SectorTail"`, `version="0.0.7"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較基準**: `origin/main`（`v0.0.6` ベースライン）→ `dev`（`v0.0.7` リリース候補）。
- **アップグレード境界**: すでに **`v0.0.6`** を運用中の環境は Web UI **`/admin/update`**（オンライン／手動 ZIP）から直接更新できます。**`v0.0.4`〜`v0.0.5`（Ubuntu `systemd` `/opt/sectortail`・Android Termux `start-termux-prod.sh`・グローバル `NODE_ENV=production`）** および旧版 **`v0.0.1`〜`v0.0.3`（全 OS 共通）** は一度だけ CLI／インストーラ／Docker で更新して `v0.0.7` へ移行してください。

---

## 2. 実装済み技術変更点

### 2.1 集中監視・プロトコル Ping・コアアップグレード信頼性向上
1. **16 種別ケイパビリティ管理とログ無汚染ハイブリッド監視（[`server_capabilities.py`](../../../backend/services/server_capabilities.py), [`server_protocol_ping.py`](../../../backend/services/server_protocol_ping.py), [`metrics_service.py`](../../../backend/services/metrics_service.py), [`metrics_probe.py`](../../../backend/services/metrics_probe.py)）**:
   - Python 標準ライブラリ実装の Java SLP (TCP) / Bedrock RakNet Unconnected Ping (UDP) と入退室ログ追跡を組み合わせ、共有インメモリスナップショットで配信するよう刷新しました。
   - 管理者設定 `metrics_player_probe_mode`（`auto` / `log_only` / `console_list`）および `metrics_console_probe_interval_seconds`（既定 `60` 秒）、`GET /api/players/{server_id}/online?refresh=true`、プロキシ／`mc_xbox_broadcast` への `list` 送信抑止、最短 5 分間隔の RCON 優先乖離補正を追加しました。
2. **Bedrock および全コアのアップグレード解決共通化（[`server_download.py`](../../../backend/services/server_download.py), [`server_upgrade.py`](../../../backend/services/server_upgrade.py), [`routers/servers.py`](../../../backend/routers/servers.py)）**:
   - Mojang 公式リンク API 主系（`Bedrock-OSS` フォールバック）＋安定版/プレビュー版切替を備えた `resolve_bedrock_download_target` / `normalize_bedrock_version` を新規作成・プレビュー・アップグレード間で共通化し、非 4 セグメント指定時の警告ログ付き最新フォールバック（手動 URL の SSRF 検証は維持）、作成/DL/更新時の `mc_version` DB 永続化、設定保護と実行バイナリ `.bak` ロールバック、`geyser_standalone` の `target_build` 名修正、アップグレード通信タイムアウト 10 分延長、4 セグメント `compareMcVersions` を実装しました。
   - `/mc-versions` マウント競合解消、最新版導入済みバナー＋**再インストール（修復）** モード、および開発環境限定 `/_next/static/:path*` の `Cache-Control: no-store, must-revalidate` を追加しました。

### 2.2 プレイヤー参加/退出検知およびスケジューラ Discord Bot REST 配信
1. **厳格ログパーサーとリングバッファカーソル修正（[`log_event_bridge.py`](../../../backend/services/scheduler_engine/log_event_bridge.py), [`state_tracker.py`](../../../backend/services/scheduler_engine/state_tracker.py), [`condition_eval.py`](../../../backend/services/scheduler_engine/condition_eval.py)）**:
   - 統合版 `Player connected:` / `Player Spawned:`（120 秒重複抑止）/ `Player disconnected:` および Java 各サーバーの公式ヘッダ厳格検証（ANSI/`§` 除去・チャット偽装ブロック）を追加し、単調増加 `total_lines` カーソルで 2000 行到達後の停止バグを解消。二重条件評価の排除（`skip_conditions=True`）、連番イベント消費による連続参加取りこぼし防止、`player.specific_player` 評価を実装しました。
2. **Discord REST API v10 化・テスト送信・条件バイパス即時実行（[`task_handler_discord.py`](../../../backend/services/scheduler_engine/task_handler_discord.py), [`discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`routers/scheduler.py`](../../../backend/routers/scheduler.py)）**:
   - 一時 Gateway 接続を廃止して `httpx` による Discord REST API v10（`POST /channels/{channel_id}/messages`）へ統一し、Bot トークン正規化、タスク側 `channel_id` の優先、17〜20 桁 Snowflake 検証、HTTP `401`/`403`/`404`/`429`/タイムアウト分類、`POST .../discord/credentials/{id}/test`（監査ログ `DISCORD_CREDENTIAL_TEST`）、`run-now` の `bypass_conditions`、`skipped` 履歴保存、`send_command` → `command` 正規化、`countdown_restart` Cron（`0 5 * * *`）整合を実施しました。

### 2.3 統合 Discord エンジン・カスタムテンプレート・レスポンシブ運用 UX
1. **42 変数エンジン・アバター・ローカルアイコン添付・テンプレート基盤（[`discord_placeholder_service.py`](../../../backend/services/discord_placeholder_service.py), [`discord_avatar_service.py`](../../../backend/services/discord_avatar_service.py), [`discord_delivery_service.py`](../../../backend/services/discord_delivery_service.py), [`discord_template_catalog.py`](../../../backend/services/discord_template_catalog.py), [`discord_templates.py`](../../../backend/routers/discord_templates.py)）**:
   - 安全既定 `allowed_mentions`（`{"parse": []}`）付き単一パス 42 変数展開、2D/3D プレイヤーアバター（`mc-heads.net`＋Mojang／GeyserMC 照会・上限付き TTL キャッシュ）、ローカル `server-icon.png` の multipart `attachment://server-icon.png` 添付、組み込み 17 プリセット、および DB 保存型テンプレート（`DiscordMessageTemplate` / `discord_message_templates`）を追加しました。
   - サーバー別双方向チャット中継（`plain`/`embed`/`webhook_persona`・Discord→MC フォーマット/色/`tellraw|say`）・6 イベント個別通知制御（`minecraft_servers.discord_config_json`）、および重要度色付きアラート Embed（`alert_discord_template_json`）を統合しました。
2. **画面横断ヒント／プリセット・項目別変数ピッカー・レスポンシブプレビュー・スケジューラ刷新**:
   - スケジューラ・アラート・セキュリティ（WebAuthn/SSO）・ネットワーク（トンネル/UPnP）・バックアップ（モジュール分割）・サーバー／管理設定・Java 早見表へ実用ツールチップ／案内カード／プリセットを整備しました。
   - 全 4 Discord 編集画面を `DiscordPlaceholderInsertButton` / `DiscordPlaceholderPicker`（PC ポップオーバー／スマホ ボトムシート、検索・日英説明/サンプル・URL 欄自動絞り込み・カーソル挿入・1 タップ閉鎖）および `DiscordResponsiveWorkspace`（PC 2 カラム固定追従／スマホ編集・プレビュータブ切替＋全画面モーダル）へ統一し、狭幅 `DiscordMessagePreview` の折り返しを最適化しました。
   - スケジューラタスク編集を上部ヘッダー付き全幅折りたたみカード（複数時は先頭のみ展開＋1 行要約＋一括開閉）、`tasks` タブ全幅化、コンパクト項目 2 カラム配置、重複旧 `template` 選択の非表示化、単一枠 `TaskCommonMetaEditor`、レスポンシブ `ConditionRow`、`SchedulerProfileCard` のタスク要約チップへ刷新しました。

---

## 3. 主な対象リポジトリ成果物一覧

| コンポーネント / 領域 | 操作 | `v0.0.7` における役割 |
|---|---|---|
| [`server_capabilities.py`](../../../backend/services/server_capabilities.py), [`server_protocol_ping.py`](../../../backend/services/server_protocol_ping.py), [`metrics_service.py`](../../../backend/services/metrics_service.py), [`metrics_probe.py`](../../../backend/services/metrics_probe.py) | 新規 / 変更 | 16 種別定義、標準ライブラリ SLP/RakNet Ping、ハイブリッド監視、プロキシ/`mc_xbox_broadcast` 抑止 |
| [`server_download.py`](../../../backend/services/server_download.py), [`server_upgrade.py`](../../../backend/services/server_upgrade.py), [`routers/servers.py`](../../../backend/routers/servers.py) | 変更 | Bedrock 解決共通化とチャンネル切替、非 4 セグメント安全フォールバック、`.bak` 設定/バイナリ復旧 |
| `backend/services/scheduler_engine/*`, [`discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`routers/scheduler.py`](../../../backend/routers/scheduler.py) | 変更 | 統合版/Java 入退室検知、2000 行カーソル修正、Discord REST v10、テスト送信、`bypass_conditions`、`send_command` 別名 |
| `discord_{placeholder,avatar,delivery}_service.py`, [`discord_template_catalog.py`](../../../backend/services/discord_template_catalog.py), [`discord_templates.py`](../../../backend/routers/discord_templates.py), [`models.py`](../../../backend/models.py) | 新規 / 変更 | 42 変数エンジン、2D/3D アバター、`attachment://server-icon.png`、組み込み 17 種＋カスタム `DiscordMessageTemplate`（44 モデル目） |
| `frontend/src/components/{discord,scheduler,alerts,backup,network,security,server,admin}/**` | 新規 / 変更 | 項目別 `+ 変数` ピッカー、`DiscordResponsiveWorkspace`、スマホプレビュー、スケジューラ折りたたみ刷新、横断ヒント/プリセット |
| [`data/app-info.json`](../../../data/app-info.json)＋同期マニフェスト＋日英ガイド＋`docs/release/v0.0.7/*` | 新規 / 変更 | `0.0.7` SSOT 更新、`CHANGELOG` 確定、常設ガイド更新、6 ペア `v0.0.7` リリース監査文書群 |
