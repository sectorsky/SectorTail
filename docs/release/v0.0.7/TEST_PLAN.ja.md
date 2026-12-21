# SectorTail v0.0.7 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的と証跡ポリシー

本テスト計画書は **SectorTail `v0.0.7`** の自動および手動検証ゲートを定義します。すべての記述は、実際にコマンド実行して確認した証跡（`[Verified]`）と、Windows CI ランナー・Docker デーモンビルド・Android Termux 実機・外部 Discord／Mojang／GeyserMC 通信・実稼働 `/opt/sectortail` 更新・タグ push 後の GitHub Actions リリース実行（`[Unverified]` / `[Human]`）を厳格に区別します。

---

## 2. `v0.0.7` で追加・更新された自動テスト範囲

### 2.1 バックエンドテスト群（`backend/tests/`）
1. **[`test_protocol_ping_and_capabilities.py`](../../../backend/tests/test_protocol_ping_and_capabilities.py)**（`6` 件）: 全 16 種別ケイパビリティ定義、Java SLP (TCP) / Bedrock RakNet Unconnected Ping (UDP) 解析、プロキシ／`mc_xbox_broadcast` への `list` 送信抑止、クールダウン付き乖離補正を検証。
2. **[`test_bedrock_and_core_upgrade.py`](../../../backend/tests/test_bedrock_and_core_upgrade.py)**（`4` 件）: Mojang 公式リンク API 解決、安定版/プレビュー版チャンネル切替、非 4 セグメント指定時の警告ログ付き安全フォールバック、`mc_version` DB 永続化、設定保護および `.bak` 実行バイナリ復旧を検証。
3. **[`test_scheduler_player_join_and_discord_bot.py`](../../../backend/tests/test_scheduler_player_join_and_discord_bot.py)**（`5` 件）: 統合版/Java 入退室ログ解析、ANSI/`§` 除去、チャット偽装ブロック、2000 行リングバッファ継続、`edge="rising"` 単一評価、Discord REST API v10 配信、トークン正規化、チャンネル上書き優先順位、HTTP エラー分類を検証。
4. **[`test_scheduler_v2_complete.py`](../../../backend/tests/test_scheduler_v2_complete.py)**（`14` 件）: `bypass_conditions`、`skipped` 履歴永続化、`send_command` → `command` 正規化、`countdown_restart` Cron 整合を追加検証。
5. **[`test_discord_placeholders_and_delivery.py`](../../../backend/tests/test_discord_placeholders_and_delivery.py)**（`5` 件）: 単一パス 42 変数展開、安全既定 `allowed_mentions`、2D/3D アバター URL＋上限付きキャッシュ、ローカル `server-icon.png` multipart `attachment://server-icon.png`、SSRF ガードを検証。
6. **[`test_discord_chat_relay_events_and_templates.py`](../../../backend/tests/test_discord_chat_relay_events_and_templates.py)**（`4` 件）: `discord_config_json` チャット中継（`plain`/`embed`/`webhook_persona`）、6 イベント通知個別制御、アラート Embed 配信、組み込み 17 プリセットおよび DB カスタムテンプレート CRUD（`DiscordMessageTemplate`）を検証。
7. **[`test_console_websocket.py`](../../../backend/tests/test_console_websocket.py)**（`3` 件）・**[`test_cpu_quota_and_discord.py`](../../../backend/tests/test_cpu_quota_and_discord.py)**（`5` 件）: 共有プレゼンスキャッシュと REST 配信仕様へアサーションを更新。

### 2.2 フロントエンド単体テスト群（`frontend/src/__tests__/`）
1. **[`DiscordPlaceholdersTemplatesAndPreview.test.tsx`](../../../frontend/src/__tests__/DiscordPlaceholdersTemplatesAndPreview.test.tsx)**（`8` 件）: 項目別 `+ 変数` ポータルピッカーの検索、URL 欄自動絞り込み、カーソル位置挿入、テンプレート上書き確認、ライブメッセージ／Embed プレビューを検証。
2. **[`NonDiscordTipsAndPresets.test.tsx`](../../../frontend/src/__tests__/NonDiscordTipsAndPresets.test.tsx)**（`6` 件）: スケジューラ・アラート・セキュリティ・ネットワーク・バックアップ・サーバー／管理・Java 設定のツールチップ／プリセット／案内カードを検証。
3. **[`SchedulerTaskLayoutAndResponsiveUx.test.tsx`](../../../frontend/src/__tests__/SchedulerTaskLayoutAndResponsiveUx.test.tsx)**（`5` 件）: 折りたたみタスクカード、1 行要約、一括開閉、旧 `template` 選択非表示化、`DiscordResponsiveWorkspace` タブ／全画面プレビュー、`SchedulerProfileCard` 要約チップを検証。

---

## 3. リリース前必須検証マトリクス

| ゲート区分 | 実行コマンド | 必須判定基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期・冪等性** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`, `version=0.0.7`, 9 対象一致・再実行差分 0 | 全環境 |
| **バックエンド Lint・クリーンテスト** | `ruff check backend scripts`, `.venv` Python, クリーンルーム Python `3.12` `pytest -W default backend/tests` | Exit `0`, 全バックエンドテスト通過 | Linux / Windows CI |
| **Python 脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`, `No known vulnerabilities found` | 全環境 |
| **静的規約・標準ライブラリ検査** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | 全 Exit `0`, `77` 日英ペア・リンク破損 0・片側差分 0 | リポジトリ全体 |
| **シェル構文・Compose** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **フロントエンド CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`, High/Critical CVE `0`, ライセンスエラー/警告 `0` | Linux / Windows CI |
| **アーカイブドライラン** | `services.update_archive.build_release_archive` で `SectorTail-v0.0.7.zip` を生成 | ルート接頭辞 `SectorTail-v0.0.7/`、`version=0.0.7`、`backend/tests/`・`docs/release/` 除外 | Linux / Windows |

---

## 4. 実環境・リリース後の未検証境界

- 実 Docker デーモン上でのフルイメージビルド（`docker build -t sectortail:ci-test .`。ローカル未起動時は GitHub Actions `security-and-container` で検証）。
- Windows CI 実機（`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `setup-windows.ps1`, `start-windows-*.bat`）および Android Termux 実機（`setup-termux.sh`, `start-termux-prod.sh`）。
- 外部 Mojang Bedrock ダウンロード API、`mc-heads.net` / GeyserMC アバター取得、実 Discord Bot / Webhook 通信、ステージング `/admin/update`（`v0.0.6` → `v0.0.7`）、およびタグ `v0.0.7` での `.github/workflows/release.yml` 5 アセット公開。
