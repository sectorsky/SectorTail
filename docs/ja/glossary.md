# 日英統制用語集・非翻訳識別子一覧 (`docs/ja/glossary.md`)

> **Language / 言語**: [English](../en/glossary.md) | **日本語**

本ページでは、日英ドキュメントおよび UI 文言における対訳の揺れを防ぐための統制用語集と、翻訳してはならない技術識別子（環境変数・識別子・トークン名等）を定義します。

---

## 1. 統制ドメイン用語集（英語 <-> 日本語）

| 英語用語 | 日本語標準用語 | 意味・文脈 |
|---|---|---|
| **Server Instance** | サーバーインスタンス | `SERVERS_DIR` 配下で `minecraft_servers` に登録された個別の Minecraft 実行単位 |
| **Orphan Server** | 孤立サーバー / 未管理サーバー | `SERVERS_DIR` 配下に実ディレクトリが存在するが DB 未登録のサーバー（`orphan` インポートで再取込可） |
| **Server Group** | サーバーグループ | 起動する順にまとめたサーバー（`server_groups`）。1 台が入れるのは 1 グループまで。権限を与えるユーザーのグループとは別のもの |
| **Single Source of Truth (SSOT)** | 単一情報源（正本 / SSOT） | 唯一の正規データソース（メタ情報は `data/app-info.json`、デザインは `globals.css` ＋ `DESIGN.{md,ja.md}`） |
| **Health Gate** | ヘルスゲート | 監視スーパーバイザーによる `/api/system/health`（`status=ok` かつ `ready=true`）の到達検証機構（Docker 軽量確認用 `/api/health` とは別） |
| **Step-Up Re-Authentication** | ステップアップ再認証（高危険操作再認証） | 重要操作時に `X-Reauth-Token` で要求される一時的な追加パスワード／MFA 確認 |
| **Scoped RBAC** | サーバースコープ付 RBAC | `RoleServerScope` により特定サーバーのみへ権限範囲を限定したアクセス制御 |
| **Delegation Rule** | 権限委任ルール | 委任可能な権限と有効期限上限を制約する管理ルール（`DelegationRule`） |
| **Backup Profile** | バックアッププロファイル | 世代数・暗号化・保存先順序・優先度を定義したバックアップ設定単位。画面では「バックアップ設定」（定期実行は `AutomationProfile` と連携） |
| **Local (backups)** | ローカル | SectorTail が動いている端末。バックアップの画面と文書で「この PC」の代わりに使い、最初に出てくる場所で説明する |
| **Relay Source** | 中継元 | 直接書き込みで最初に保存する場所。残りの保存先へは、ここから送る |
| **Held Backup** | 一時保管中のバックアップ | どの保存先にも送れず、ローカルに残した最新の 1 回分（`local_state=held`） |
| **Discord Connection** | Discord の接続情報 | 名前を付けて登録した Webhook の URL または Bot のトークン（`DiscordCredentialSet`） |
| **Automation** | オートメーション | トリガー・条件・アクションで構成する自動化の単位。スケジュールまたはイベントをきっかけに実行する（v0.0.9 以前の名称はスケジューラー） |
| **World Reset Reservation** | ワールドリセットの予約 | 次の起動直前に実行するリセット（`WorldResetJob` の `pending`）。1 サーバー 1 件 |
| **Dry-Run Simulator** | Dry-run シミュレータ | 副作用を起こさずに オートメーション／アラートの挙動を事前予測する機構 |
| **Clean Sync** | クリーン同期 | 保護対象ユーザーデータを除外したまま管理コード群のみを安全に同期更新する方式 |
| **HTTP Polling Fallback** | HTTP ポーリングフォールバック | コンソールや共有イベント WebSocket の Upgrade 不可環境で自動的に REST ポーリングへ切り替わる継続動作 |
| **Passkey / WebAuthn** | パスキー / WebAuthn | パスワードレスログイン・MFA・ステップアップ再認証用に `user_passkeys` へ登録する FIDO2 資格情報 |
| **OIDC / OAuth2 SSO** | OIDC / OAuth2 SSO ログイン | 外部 `sso_providers` によるユーザー認証連携（バックアップ保存先 OAuth 資格情報とは分離） |
| **Datapack** | データパック | `<world_dir>/datapacks/` 配下に配置し `pack.mcmeta` を検証して管理するワールド拡張 `.zip` |
| **UPnP / NAT-PMP / PCP** | UPnP / NAT-PMP / PCP ポート開放 | リース自動更新付き RFC 1918 LAN ルーター自動ポート開放機構（`ServerPortMapping`） |
| **Tunnel Endpoint** | トンネルエンドポイント | `TunnelEndpoint` と `data/tunnels/` で管理される外部公開プロキシ（`playit.gg`, `cloudflared`, `frpc`） |
| **Realtime Event Bus** | 共有リアルタイムイベントバス | 通知・タスク状態・アラート・指標を単一接続で配信する `WS /api/events/ws` チャネル群 |
| **Custom Language Pack** | カスタム言語パック | 標準の `en_US.json` / `ja_JP.json` 以外にユーザーが `data/lang/` へ追加配置した翻訳 JSON |

---

## 2. 非翻訳技術識別子一覧（原文表記を厳守）

以下の技術識別子は英語・日本語いずれの文書でもカタカナ化や意訳を行わず、正確な綴りをそのまま維持します:

- **環境変数キー・保護ディレクトリ**: `APP_HOST`, `APP_PORT`, `FRONTEND_HOST`, `FRONTEND_PORT`, `APP_DEBUG`, `SECRET_KEY`, `PROXY_TRUSTED_HOSTS`, `COOKIE_SECURE_MODE`, `WEBAUTHN_RP_ID`, `WEBAUTHN_RP_NAME`, `WEBAUTHN_ORIGINS`, `ADMIN_RECOVERY_TRIGGER_ENABLED`, `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES`, `CORS_ORIGINS`, `DATABASE_URL`, `SERVERS_DIR`, `BACKUP_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `BACKUP_ALLOW_PRIVATE_NETWORK`, `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS`, `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS`, `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS`, `SFTP_ENABLED`, `SFTP_HOST`, `SFTP_PORT`, `SECTOR_TAIL_CONTAINER`, `LOG_LEVEL`, `NEXT_PUBLIC_LOG_LEVEL`, `data/tunnels/`, `RESET_ADMIN_REQUEST`, `admin_recovery_password.txt`。
- **HTTP ヘッダー・Cookie・API パス・終了コード**: `st_access_token`, `st_csrf_token`, `X-CSRF-Token`, `X-Reauth-Token`, `POST /api/servers/{server_id}/download/cancel`, `i18n:` プレフィックス、終了コード `42`、HTTP `409`。
- **CLI スクリプト・監査チェッカー**: `install-ubuntu-service.sh`, `deploy/sectortail.service`, `recover-admin.sh`, `recover-admin.bat`, `setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, `start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`, `rollback.sh`, `rollback.bat`, `scripts/check_docs_sync.py`, `scripts/check_comments.py`, `scripts/check_spdx.py`, `scripts/check_i18n.py`, `scripts/check_design.py`, `scripts/check_config.py`, `scripts/check_app_info_sync.py`。
- **UI デザイントークン・共通クラス**: `.card-puffy`, `.btn-puffy`, `.btn-puffy-pink`, `.btn-puffy-danger`, `.btn-puffy-green`, `.btn-puffy-violet`, `.btn-puffy-dark`, `.status-dot`, `.loading-dot`, `.custom-scrollbar`, `bg-gradient-dark`, `dream-neon-pink`, `dream-neon-blue`, `dream-neon-purple`, `dream-neon-green`, `dream-neon-yellow`。
