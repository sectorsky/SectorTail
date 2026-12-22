# SectorTail v0.0.9 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.9 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.9`** では、**Bedrock Dedicated Server**・**Java 9 エディション**・**主要 4 プロキシ**における Discord 動的プレースホルダー空白化不具合（全 42 種 Discord 変数・6 種 Discord→MC 変数・スケジューラ変数の総点検含む）を解消し、従来の個別トークン後方互換性を維持した**サーバー別 Discord Bot 資格情報セット参照連携**を導入するとともに、**Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的対応）** 向けの CI セキュリティ監査（`jsdom` → `happy-dom` 置換、`minimatch` オーバーライド、上流未修正 `Pillow` `CVE-2026-137940` 暫定除外）を整備しました:

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.9"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較ベース**: `origin/main`（`v0.0.8` 基準）→ `dev`（`v0.0.9` リリース候補）。
- **アップグレード境界**: **`v0.0.8`** 稼働環境は Web UI `/admin/update` から直接更新できます（オンライン時は `happy-dom`/`minimatch` のため `npm ci --include=dev` が自動実行され、`minecraft_servers.discord_bot_credential_id` の冪等マイグレーションが起動時に適用されます。閉域網／オフライン環境は事前に npm キャッシュをご用意ください）。**`v0.0.1`〜`v0.0.7`** 環境では旧 `apply_clean_sync()` 除外不具合を回避するため、一度だけ CLI／インストーラ／Docker 更新が必要です。

---

## 2. 実装した技術変更

### 2.1 動的プレースホルダー伝播および全エディション総点検
1. **`trigger_meta` 一貫伝播と FIFO 直列化 ([`condition_eval.py`](../../../backend/services/scheduler_engine/condition_eval.py), [`legacy_resource_monitor.py`](../../../backend/services/scheduler_engine/legacy_resource_monitor.py), [`scheduler_service.py`](../../../backend/services/scheduler_service.py), [`task_executor.py`](../../../backend/services/scheduler_engine/task_executor.py), [`task_handler_discord.py`](../../../backend/services/scheduler_engine/task_handler_discord.py))**:
   - 条件評価・承認待機・タスク実行・Discord 配信までイベント固有の `trigger_meta` を一貫伝播。最古の未消費イベントから 1 tick 最大 16 件排出し、`queue_if_running=True` 時は最初の `await` 前にプロファイル別 FIFO `asyncio.Lock` を先行取得して `aiosqlite` 順序逆転を排除しました。
   - `profile.schedule_type`・未存在の `tracker.get_recent_events()`・[`discord_placeholder_service.py`](../../../backend/services/discord_placeholder_service.py) 循環 import を解消し、`run_profile_tasks` 呼出の `inspect.signature` 後方互換性を維持しました。
2. **統合版・Java 版・プロキシログ解析と多段識別／アバター解決 ([`state_tracker.py`](../../../backend/services/scheduler_engine/state_tracker.py), [`log_event_bridge.py`](../../../backend/services/scheduler_engine/log_event_bridge.py), [`bedrock_players.py`](../../../backend/services/bedrock_players.py), [`discord_avatar_service.py`](../../../backend/services/discord_avatar_service.py))**:
   - 上限付き揮発キャッシュ `_player_identities`（512 件/サーバー LRU）と `_detected_versions` を追加。統合版 `NO LOG FILE! - `・ミリ秒区切り・`pfid`・`xuid: 0`・`Version:` 行、Java `UUID of player`（Floodgate UUID→XUID）・Geyser ドット/空白名・Folia ヘッダ（なりすまし防止維持）、Velocity / BungeeCord / Geyser Standalone / WaterdogPE 入退室（5 秒重複抑止）、および `player.ban`/`player.whitelist_reject` 正規表現を強化しました。
   - 純粋 BDS 向けの多段 XUID・アバター解決（トラッカーキャッシュ → JSON → ログ逆スキャン → GeyserMC → `mcprofile.io`/許可済み Gamerpic → HTTP 200 `image/*` 検証済み `mc-api.io` FACE/HEAD → `MHF_Steve`）を実装しました。
3. **全 42+6 変数・配信・プレビュー修正 ([`metrics_service.py`](../../../backend/services/metrics_service.py), [`server_properties.py`](../../../backend/services/server_properties.py), [`backup_runtime.py`](../../../backend/services/backup_runtime.py), [`minecraft.py`](../../../backend/services/minecraft.py), [`discord_delivery_service.py`](../../../backend/services/discord_delivery_service.py), [`discord_service.py`](../../../backend/services/discord_service.py), [`alert_service.py`](../../../backend/services/alert_service.py), [`alert_notify.py`](../../../backend/services/alert_notify.py), [`dry_run_simulator.py`](../../../backend/services/scheduler_engine/dry_run_simulator.py))**:
   - `_LATEST_METRICS` キー整合、0 人時の過去 `player_presence` 混入防止、`read_server_max_players_for_type`、バックアップ名／サイズおよびクラッシュ `detail` 伝播、Discord→MC `clean_content`/カスタム絵文字整形、空 Markdown 装飾 Embed フィールド除外、`resolve_tz` 統一、60 秒未満 `uptime` 整形、およびフロントエンド `bedrock_version` ライブプレビュー反映を行いました。

### 2.2 サーバー別 Discord Bot 資格情報セット連携
- NULL 許可・インデックス付き `minecraft_servers.discord_bot_credential_id`（[`models.py`](../../../backend/models.py), [`database.py`](../../../backend/database.py)）、統一リゾルバ `resolve_server_bot_auth` / `validate_bot_credential_for_server`（[`discord_credentials.py`](../../../backend/services/discord_credentials.py)）、`default_channel_id` フォールバック、参照中削除時 HTTP `409 Conflict` ガード（`in_use_by_servers`）、無効化時自動停止、トークン更新時の稼働中 Bot 限定再起動、[`routers/servers.py`](../../../backend/routers/servers.py) `switched_to_cred` による旧個別トークン消去、クローン時クリア、およびダッシュボード集計（[`dashboard_ops_builders.py`](../../../backend/services/dashboard_ops_builders.py)）を実装しました。
- [`DiscordBotTokenSourceField.tsx`](../../../frontend/src/components/discord/DiscordBotTokenSourceField.tsx) と [`useBotCredentialOptions.ts`](../../../frontend/src/hooks/useBotCredentialOptions.ts) をサーバー別設定および新規作成モーダル（作成時はグローバル Bot セット限定）へ統合し、[`DiscordCredentialsPanel.tsx`](../../../frontend/src/components/discord/DiscordCredentialsPanel.tsx) に「使用中」バッジと日英 i18n キーを追加しました。

### 2.3 セキュリティ監査・依存関係整備
- High 脆弱性 `parse5`（`GHSA-wp8c-jm64-5g84`）を除去するため、[`frontend/package.json`](../../../frontend/package.json)・[`frontend/vitest.config.ts`](../../../frontend/vitest.config.ts)・[`frontend/vitest.setup.ts`](../../../frontend/vitest.setup.ts) にて `jsdom` を `happy-dom@^21.0.4`（MIT、Node `>=20.0.0`、純増減 `-30` パッケージ、収録 Node ライセンス `557` 件）へ置換しました。
- `minimatch@^11.0.0` オーバーライド（`11.0.21`）により Low 脆弱性 `GHSA-3924-r96c-gp9w` を解消しました。
- 上流修正版未公開の `Pillow 13.0.0` `CVE-2026-137940`（`fix_versions: []`、SectorTail 未使用の `PIL.ImageMath` 経路）に対し、[`ci.yml`](../../../.github/workflows/ci.yml) の `pip-audit` に注釈付き `--ignore-vuln` を暫定追加しました。

---

## 3. 対象リポジトリ成果物サマリー

| 対象領域 | 種別 | `v0.0.9` での役割 |
|---|---|---|
| スケジューラ・ログブリッジ・アバター・プレースホルダー・アラート各サービス | 変更 | `trigger_meta` 伝播、FIFO 先行ロック、統合版/Java/プロキシ解析、純粋 BDS アバター、42+6 変数修正 |
| `models.py`, `database.py`, `schemas.py`, `discord_credentials.py`, `routers/{servers,discord_credentials,discord_bot}.py`, `discord_service.py` | 変更 | Bot 資格情報セット参照連携、409 削除保護、ライフサイクル連動、旧トークン後方互換 |
| `DiscordBotTokenSourceField.tsx`, `useBotCredentialOptions.ts`, 設定/作成 UI, `data/lang/{en_US,ja_JP}.json`, `i18nFallbacks.ts` | 新規 / 変更 | モード切替 UI、パネル展開導線、使用中バッジ、`bedrock_version` プレビュー、日英 i18n 同期 |
| `frontend/package.json`, `package-lock.json`, `vitest.config.ts`, `vitest.setup.ts`, `data/license/node-licenses.json`, `.github/workflows/ci.yml` | 新規 / 変更 | `happy-dom` 移行、`minimatch` オーバーライド、Node ライセンス `557` 件、`Pillow` CVE 暫定除外 |
| `test_v009_discord_placeholders_and_credentials.py`, `DiscordBotTokenSourceAndSettings.test.tsx`, `test_system_update.py` | 新規 / 変更 | プレースホルダー/資格情報 E2E 検証および `v0.0.8`→`v0.0.9` 更新・移行・復元回帰テスト |
| `data/app-info.json`＋同期マニフェスト＋日英文書＋`docs/release/v0.0.9/*` | 新規 / 変更 | `0.0.9` SSOT 更新、`CHANGELOG` 昇格、更新手順案内、6 ペア `v0.0.9` リリース文書 |
