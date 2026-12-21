# SectorTail v0.0.7 リスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリクス

| リスク ID | カテゴリ | 重要度 | 発生可能性 | 軽減策 / 管理統制 | 状態 |
|---|---|---|---|---|---|
| **R-07-01** | 外部 API・Discord メンション・SSRF | **高** | 低 | 安全既定 `allowed_mentions`（`{"parse": []}`）、Webhook／手動 URL への SSRF 検証、Mojang／GeyserMC 照会の上限付き TTL キャッシュ、およびアバター／アイコンの非致命フォールバック（`mc-heads.net` / `attachment://server-icon.png`）を徹底 | 軽減済み（`test_discord_placeholders_and_delivery.py`） |
| **R-07-02** | 監視・SLP/RakNet フォールバックと乖離 | **中** | 低 | 標準ライブラリ Java SLP / RakNet Ping が入退室ログ追跡へ安全に縮退し、プロキシ／`mc_xbox_broadcast` への `list` 送信を禁止、乖離補正は最短 5 分間隔の RCON 優先 `list` に制限（`metrics_player_probe_mode` で切替可能） | 軽減済み（`test_protocol_ping_and_capabilities.py`） |
| **R-07-03** | 更新・Bedrock 版数解決と設定消失 | **高** | 低 | Mojang 公式リンク API 共通解決（`Bedrock-OSS` フォールバック）、非 4 セグメント時の警告ログ付き最新フォールバック（手動 URL の SSRF 検証は維持）、設定ファイル保護および `.bak` 実行バイナリ復旧を実装 | 軽減済み（`test_bedrock_and_core_upgrade.py`） |
| **R-07-04** | DB・新規 ORM テーブルと JSON 列 | **中** | 低 | 冪等な `_run_migrations` により `discord_message_templates`（44 モデル目）を作成し、`minecraft_servers.discord_config_json` / `alert_discord_template_json` を安全な NULL／既定値解析付きで追加 | 軽減済み（クリーンルーム・移行テスト済み） |
| **R-07-05** | 更新境界・外部 CI／実機ランタイム | **中** | 不明 | `v0.0.6` からは Web UI `/admin/update` で直接更新可能。`v0.0.1`〜`v0.0.5`（`systemd` / Termux / `NODE_ENV=production`）は引き続き初回 CLI／インストーラ更新が必要。Windows CI・Termux・実 Docker ビルド・外部 Discord／Mojang 通信は CI・実機検証まで `[Unverified]` | 文書化済み（CI まで `[Unverified]`） |

---

## 2. 詳細リスク分析とロールバック保護

### R-07-01: 外部アバター照会・メンション注入・ローカルアイコン公開境界
- **リスク**: プレイヤー名やチャット文字列を展開する動的プレースホルダーが意図しない `@everyone`/`@here` メンションを誘発する恐れや、Webhook URL 経由の内部通信リスク、外部 Mojang／GeyserMC／`mc-heads.net` 遅延時の送信停滞リスクがあります。
- **軽減策**: `discord_delivery_service.py` が既定で `{"parse": []}` を強制し、Webhook URL へ SSRF 検証を実施。アバター照会には上限付き TTL キャッシュとフォールバックを適用し、ローカル `server-icon.png` は公開ホスト露出不要の multipart `attachment://server-icon.png` 添付で送信します。

### R-07-02・R-07-03: ハイブリッド監視と Bedrock チャンネル解決
- **リスク**: ゲームポート遮断環境や非標準コアでは人数取得欠落やコンソールスパムが生じる恐れがあり、Mojang 配布 API や版数体系の変動で Bedrock 更新失敗や設定上書きが起きる懸念があります。
- **軽減策**: SLP/RakNet 照会を入退室ログ追跡および最短 5 分間隔の RCON 優先乖離補正と組み合わせ、`metrics_player_probe_mode`（`auto` / `log_only` / `console_list`）で運用環境へ適応可能としました。Bedrock 更新も新規作成と単一リゾルバを共有し、`server.properties`/`allowlist.json`/`permissions.json` の保護と `.bak` 自動ロールバックを維持します。

### R-07-04・R-07-05: スキーマ互換性とリリース後ロールバック
- **ロールバック方針**: `.github/workflows/release.yml` が SHA-256 検証済みの `SectorTail-v0.0.7.zip` ＋ `.sha256` ＋ `SHA256SUMS.txt` を公開します。ネイティブ環境は `/admin/update` ロールバックまたは `bash rollback.sh`（Windows は `rollback.bat`）で DB スナップショットを含め復元でき、Docker 環境は旧タグ ＋ `docker compose up -d --build` で切り戻せます。
