# REST API・WebSocket プロトコル仕様 (`docs/ja/api-and-websocket.md`)

> **Language / 言語**: [English](../en/api-and-websocket.md) | **日本語**

SectorTail のバックエンドは、FastAPI 製の **42 ルーターモジュール**（`backend/routers/` 配下の `41` ファイル＋`backend/services/sftp_service.py` の `sftp_router`。 [backend/main.py](../../backend/main.py) 上で計 **44 個の `include_router` マウント** として登録）で REST API と WebSocket コンソールを提供します。

---

## 1. 登録ルーター構成一覧（44 マウント）

| 機能領域 | プレフィックス | ルーターモジュール |
|---|---|---|
| **認証・ユーザー・個人セキュリティ** | `/api/auth`, `/api/users`, `/api/security` | `auth`, `users_me`, `users`, `security` |
| **RBAC・グループ・権限委任** | `/api/roles`, `/api/groups`, `/api/delegation`, `/api/server-scope` | `roles`, `groups`, `delegation`, `server_scope` |
| **サーバー・Mod・ワールド** | `/api/servers` | `servers`, `server_tags`, `server_mods`, `server_mods_search`, `server_mods_updates`, `player_item_icons` |
| **コンソール・ファイル・転送・SFTP** | `/api/console`, `/api/files`, `/api/transfer`, `/api/sftp`, `/api/assets`, `/api/java` | `console`, `files`, `transfer`, `sftp_service.sftp_router`, `item_assets`, `java` |
| **バックアップ・インポート** | `/api/backup`, `/api/v1/import` | `backup`, `import_sessions`, `import_local` |
| **プレイヤー・Discord 連携** | `/api/players`, `/api/discord`, `/api/servers` | `players`, `discord_bot`, `discord_credentials`（2 マウント） |
| **スケジューラ・指標・レポート・アラート** | `/api/scheduler`, `/api/metrics`, `/api/metrics/views`, `/api/reports`, `/api/alerts` | `scheduler`, `metrics`, `metrics_admin`, `metrics_export`, `metrics_views`, `reports`（2 マウント）, `alerts` |
| **システム・ログ・監査・メタ情報** | `/api/health`, `/api/dashboard`, `/api/notifications`, `/api/settings`, `/api/system`, `/api/tasks`, `/api/audit`, `/api/admin/logs`, `/api/i18n`, `/api/licenses` | `main.py` (`/api/health`), `dashboard`, `notifications`, `settings`, `system`, `tasks`, `audit`, `admin_logs`, `i18n`, `licenses` |

---

## 2. 認証方式・CSRF 防御・高権限再認証 (`X-Reauth-Token`)

SectorTail はブラウザ向けの Cookie＋CSRF 認証と非ブラウザ向けの Bearer 認証を併用できます:

- **`HttpOnly` Cookie ＋ Double-Submit CSRF**:
  - `POST /api/auth/login`（フォーム形式 `OAuth2PasswordRequestForm`。TOTP 確認・初期設定時は `/api/auth/mfa/verify` や `/api/auth/mfa/bootstrap`）は `st_access_token`（`HttpOnly`, `SameSite=Lax`, 条件付き `Secure`）と JavaScript から読取可能な `st_csrf_token` Cookie を発行します。
  - Cookie で認証された状態変更リクエスト（`POST`, `PUT`, `PATCH`, `DELETE` のうちログイン等 CSRF 除外ルート以外）は、`CSRFMiddleware` によりヘッダー `X-CSRF-Token` と `st_csrf_token` の定数時間一致検証、および `Origin`/`Referer` 検証を受けます。
- **初回パスワード強制変更ゲート**: `must_change_password=true` のアカウントはパスワード変更（`POST /api/users/me/password`、および `/api/auth/me`・`/api/auth/logout`）以外の通常管理 API を利用できません。
- **ステップアップ再認証 (`X-Reauth-Token`)**: 重要エンドポイント（`POST/DELETE /api/settings/oauth-clients`, `POST /api/system/update/{apply,apply-zip,rollback}`, `DELETE /api/servers/{id}`, `POST /api/servers/{id}/{rcon/regenerate,force-kill}`, `DELETE /api/users/{id}`, `POST /api/users/{id}/mfa/force-reset`, コマンドhooks付バックアッププロファイル操作, アラートインシデントの `execute`/`approve`, `POST /api/security/sessions/revoke-all`）では `POST /api/security/reauth` が発行する短命トークン（`REAUTH_TOKEN_TTL_MINUTES=5`）を要求します。（※ユーザー自身の `POST /api/security/mfa/disable` は `X-Reauth-Token` ではなく JSON ボディ内のパスワード＋TOTP コードを直接検証します。）

---

## 3. ワンタイムチケット認証 WebSocket コンソールプロトコル

長期 JWT を URL クエリに露出させないため、2 段階チケット方式を採用しています:

1. **チケット発行**: 認証済みクライアント（`server.console.read` およびサーバースコープ検証）が `POST /api/console/{server_id}/ws-ticket` を呼び出し、`ws_ticket_service` から短命ワンタイムチケット（TTL 30 秒）を取得します。
2. **WebSocket 接続とフレーム仕様**: `WS /api/console/{server_id}/ws?ticket=<ticket>` へ接続すると、チケットを単回消費し、`is_allowed_origin` で Origin 検証を行った上で `{"type": "history", "messages": [...]}` や `{"type": "log", "message": "..."}` / `{"type": "server_stopped"}` を送信します。クライアントからの `{"type": "command", "command": "..."}` は `server.console.write` 権限を保持する場合のみ受理されます（クローズコード: `4001` 認証/チケット不正、`4003` Origin 拒否/`server.console.read` 不足/`must_change_password`、`4004` サーバー未稼働）。
3. **HTTP ポーリング自動フォールバック**: リバースプロキシ設定不足等で WebSocket Upgrade に失敗した場合、フロントエンドは自動的に `GET /api/console/{server_id}/logs` の定期取得と `POST /api/console/{server_id}/command` へ切り替わります。

`v0.0.1` においてコンソール以外の WebSocket チャネルは提供されていません。

---

## 4. レート制限・`i18n:` エラー・OpenAPI 公開制御

- **レート制限**: `slowapi` がログイン、MFA 検証、パスワード変更（`/api/users/me/password`）、`/api/security/*` MFA/再認証、ファイルダウンロードチケット発行、`/api/admin/logs/*`、メトリクスエクスポート（`/api/metrics/{server_id}/export`）、およびクライアントログ送信（`/api/system/client-logs`）を保護し、超過時は HTTP `429` を返します（`RateLimitExceeded`）。
- **翻訳可能エラーレスポンス**: 多くの業務エラーは `detail` に `i18n:` プレフィックス付きキー（例: `i18n:update.container.blocked_error`）を返し、フロントエンドでユーザー言語へ翻訳表示されます。
- **OpenAPI / Swagger UI 制御**: 本番環境（`APP_DEBUG=false`）では `/api/docs`・`/api/redoc`・`/openapi.json` はすべて無効化（`404`）されます。開発環境でのみ `APP_DEBUG=true` で有効化してください。
