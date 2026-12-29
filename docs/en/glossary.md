# Bilingual Glossary & Invariant Identifiers (`docs/en/glossary.md`)

> **Language / 言語**: **English** | [日本語](../ja/glossary.md)

This glossary standardizes English and Japanese terminology across documentation and UI copy, and lists immutable code/config identifiers that must never be localized.

---

## 1. Controlled Domain Terminology (EN <-> JA)

| English Term | Japanese Standard Term | Context & Meaning |
|---|---|---|
| **Server Instance** | サーバーインスタンス | Managed Minecraft runtime registered in `minecraft_servers` under `SERVERS_DIR` |
| **Orphan Server** | 孤立サーバー / 未管理サーバー | Existing directory inside `SERVERS_DIR` without an active DB record, re-adoptable via `orphan` import |
| **Server Group** | サーバーグループ | Servers kept together in one starting order (`server_groups`). A server belongs to one at most. Not to be confused with a user group, which grants permissions |
| **Single Source of Truth (SSOT)** | 単一情報源 (正本 / SSOT) | Authoritative origin files (`data/app-info.json` for metadata, `globals.css` + `DESIGN.{md,ja.md}` for tokens) |
| **Health Gate** | ヘルスゲート | Supervisor poll of `/api/system/health` (`status=ok` and `ready=true`) before routing production traffic (distinct from Docker's lightweight `/api/health`) |
| **Step-Up Re-Authentication** | ステップアップ再認証 (高危険操作再認証) | Temporary password/MFA proof required (`X-Reauth-Token`) before sensitive actions |
| **Scoped RBAC** | サーバースコープ付 RBAC | Role/group permissions restricted to specific `RoleServerScope` targets |
| **Delegation Rule** | 権限委任ルール | Upper-bounded administrative delegation governing assignable roles/grants (`DelegationRule`) |
| **Backup Profile** | バックアッププロファイル | Named retention, encryption, and multi-destination order/priority policy (paired with `AutomationProfile` for automatic runs). Shown as "Backup settings" in the UI |
| **Local (backups)** | ローカル | The device running SectorTail. Used on backup screens and in the documents, and explained where it first appears |
| **Relay Source** | 中継元 | With direct writing, the destination that is saved to first and then supplies the others |
| **Held Backup** | 一時保管中のバックアップ | The latest backup, kept locally because it could not be sent anywhere (`local_state=held`) |
| **Discord Connection** | Discord の接続情報 | A webhook URL or bot token saved under a name (`DiscordCredentialSet`) |
| **Automation** | オートメーション | Unit of automatic work made of a trigger, conditions, and actions, started by a schedule or an event (called Scheduler up to v0.0.9) |
| **World Reset Reservation** | ワールドリセットの予約 | A reset to run right before the next start (`pending` in `WorldResetJob`). One per server |
| **Dry-Run Simulator** | Dry-run シミュレータ | Side-effect-free prediction check for automations or alert rules |
| **Clean Sync** | クリーン同期 | Controlled update synchronization updating managed code dirs without touching protected user directories |
| **HTTP Polling Fallback** | HTTP ポーリングフォールバック | Automatic UI switch to REST polling when console or shared event WebSocket upgrades are unavailable |
| **Passkey / WebAuthn** | パスキー / WebAuthn | FIDO2 / WebAuthn credential registered in `user_passkeys` for passwordless sign-in, MFA, and step-up reauth |
| **OIDC / OAuth2 SSO** | OIDC / OAuth2 SSO ログイン | User sign-in integration via external `sso_providers` (isolated from backup storage OAuth secrets) |
| **Datapack** | データパック | World-scoped `.zip` mechanic extension under `<world_dir>/datapacks/` validated via `pack.mcmeta` |
| **UPnP / NAT-PMP / PCP** | UPnP / NAT-PMP / PCP ポート開放 | Automatic RFC 1918 LAN router port forwarding (`ServerPortMapping`) with lease renewal |
| **Tunnel Endpoint** | トンネルエンドポイント | Managed external proxy (`playit.gg`, `cloudflared`, `frpc`) supervised via `TunnelEndpoint` and `data/tunnels/` |
| **Realtime Event Bus** | 共有リアルタイムイベントバス | Shared single-tab `WS /api/events/ws` channel pushing notifications, task status, alerts, and metrics |
| **Custom Language Pack** | カスタム言語パック | User-added JSON files under `data/lang/` outside built-in `en_US.json` / `ja_JP.json` |

---

## 2. Immutable Technical Identifiers (Do Not Translate)

Keep the following exact tokens untranslated across English and Japanese docs, error references, and UI helpers:

- **Environment Variables & Protected Dirs**: `APP_HOST`, `APP_PORT`, `FRONTEND_HOST`, `FRONTEND_PORT`, `APP_DEBUG`, `SECRET_KEY`, `PROXY_TRUSTED_HOSTS`, `COOKIE_SECURE_MODE`, `WEBAUTHN_RP_ID`, `WEBAUTHN_RP_NAME`, `WEBAUTHN_ORIGINS`, `ADMIN_RECOVERY_TRIGGER_ENABLED`, `ADMIN_RECOVERY_TEMP_PASSWORD_TTL_MINUTES`, `CORS_ORIGINS`, `DATABASE_URL`, `SERVERS_DIR`, `BACKUP_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `BACKUP_ALLOW_PRIVATE_NETWORK`, `SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS`, `SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS`, `SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS`, `SFTP_ENABLED`, `SFTP_HOST`, `SFTP_PORT`, `SECTOR_TAIL_CONTAINER`, `LOG_LEVEL`, `NEXT_PUBLIC_LOG_LEVEL`, `data/tunnels/`, `RESET_ADMIN_REQUEST`, `admin_recovery_password.txt`.
- **Headers, Cookies, API Paths & Status Codes**: `st_access_token`, `st_csrf_token`, `X-CSRF-Token`, `X-Reauth-Token`, `POST /api/servers/{server_id}/download/cancel`, `i18n:` prefix, exit code `42`, HTTP `409`.
- **CLI Scripts & Checkers**: `install-ubuntu-service.sh`, `deploy/sectortail.service`, `recover-admin.sh`, `recover-admin.bat`, `setup-ubuntu.sh`, `setup-windows.ps1`, `setup-termux.sh`, `start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`, `rollback.sh`, `rollback.bat`, `scripts/check_docs_sync.py`, `scripts/check_comments.py`, `scripts/check_spdx.py`, `scripts/check_i18n.py`, `scripts/check_design.py`, `scripts/check_config.py`, `scripts/check_app_info_sync.py`.
- **UI Design Token & Utility Classes**: `.card-puffy`, `.btn-puffy`, `.btn-puffy-pink`, `.btn-puffy-danger`, `.btn-puffy-green`, `.btn-puffy-violet`, `.btn-puffy-dark`, `.status-dot`, `.loading-dot`, `.custom-scrollbar`, `bg-gradient-dark`, `dream-neon-pink`, `dream-neon-blue`, `dream-neon-purple`, `dream-neon-green`, `dream-neon-yellow`.
