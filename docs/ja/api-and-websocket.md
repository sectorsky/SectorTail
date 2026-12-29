# REST API・WebSocket プロトコル仕様 (`docs/ja/api-and-websocket.md`)

> **Language / 言語**: [English](../en/api-and-websocket.md) | **日本語**

SectorTail のバックエンドは、FastAPI 製の **52 ルーターモジュール**（`backend/routers/` 配下の `51` ファイル＋`backend/services/sftp_service.py` の `sftp_router`。 [backend/main.py](../../backend/main.py) 上で計 **60 個の `include_router` マウント** として登録）で REST API と WebSocket（サーバーコンソールおよび共有イベントバス）を提供します。

---

## 1. 登録ルーター構成一覧（60 マウント）

| 機能領域 | プレフィックス | ルーターモジュール |
|---|---|---|
| **認証・Passkeys・SSO・個人セキュリティ** | `/api/auth`, `/api/auth/passkeys`, `/api/auth/sso`, `/api/users`, `/api/security`, `/api/security/passkeys`, `/api/security/webauthn`, `/api/security/sso`, `/api/admin/sso` | `auth`, `passkeys`（3 マウント）, `sso`（3 マウント）, `users_me`, `users`, `security` |
| **RBAC・グループ・権限委任** | `/api/roles`, `/api/groups`, `/api/delegation`, `/api/server-scope` | `roles`, `groups`, `delegation`, `server_scope` |
| **サーバー・Mod・データパック・ワールド** | `/api/servers`, `/api/server-groups` | `servers`, `server_groups`, `server_tags`, `server_mods`, `server_mods_search`, `server_mods_updates`, `datapacks`, `world_resets`, `player_item_icons` |
| **ネットワーク・UPnP・トンネリング** | `/api/network`, `/api/servers` | `network`（`network_router` ＋ `server_network_router`） |
| **コンソール・イベント・ファイル・転送・SFTP** | `/api/console`, `/api/events`, `/api/files`, `/api/transfer`, `/api/sftp`, `/api/assets`, `/api/java` | `console`, `events`, `files`, `file_uploads`, `transfer`, `sftp_service.sftp_router`, `item_assets`, `java` |
| **バックアップ・インポート** | `/api/backup`, `/api/v1/import` | `backup`, `import_sessions`, `import_local` |
| **プレイヤー・Discord 連携** | `/api/players`, `/api/discord`, `/api/servers` | `players`, `discord_bot`, `discord_credentials`（2 マウント。CRUD ＋ `POST .../credentials/{credential_id}/test`）, `discord_templates`（2 マウント。`/placeholders` ＋ グローバル／サーバー別 `/templates` CRUD） |
| **オートメーション・指標・レポート・アラート** | `/api/automations`, `/api/metrics`, `/api/metrics/views`, `/api/reports`, `/api/alerts` | `automations`（`POST .../run-now` `bypass_conditions` 対応）, `metrics`, `metrics_admin`, `metrics_export`, `metrics_views`, `reports`（2 マウント）, `alerts` |
| **システム・ログ・監査・メタ情報** | `/api/health`, `/api/dashboard`, `/api/notifications`, `/api/settings`, `/api/system`, `/api/tasks`, `/api/audit`, `/api/admin/logs`, `/api/i18n`, `/api/licenses`, `/api/community` | `main.py` (`/api/health`), `dashboard`, `notifications`, `settings`, `system`, `tasks`, `audit`, `admin_logs`, `i18n`, `licenses`, `community` |

**サーバーグループ API（`server_groups`）**: `GET /api/server-groups` は、見られるサーバーが 1 台以上あるグループを返します。`POST /api/server-groups` と `PUT /api/server-groups/{id}` は、`name`、起動する順の `server_ids`、`ready_timeout_seconds`（30〜3600）を受け取ります。`PUT` には現在の `revision` も必要で、ほかの人が先に変更していた場合は `409` を返します。`DELETE /api/server-groups/{id}` はグループを削除し、サーバーは残します。変更には、変更前と変更後の全サーバー、および移動元のグループの全サーバーに対する `server.update` が必要です。`POST /api/server-groups/{id}/{start|stop|restart}` は操作をバックグラウンドで始め、`202` を返します。`/resume` は、失敗または中止した起動の残りを起動し、`/cancel` は次のサーバーへ進む前に終わらせます。`server.lifecycle.{start,stop,restart}` のないサーバーは対象から外れます。進み具合は、グループの `run` に見られるサーバーの分だけ含まれます。別の操作が使用中のサーバーを起動・停止しようとすると `409` を返します。`GET` の `automations` には、グループのオートメーションの件数が入ります（閲覧できない場合は `null`）。`DELETE` はそのオートメーションも削除するため、確認した件数を `?automations=N` で指定し、実際と異なる場合は `409` を返します。オートメーションのあるグループへサーバーを加えるには、そのサーバーに対する `server.automation.write` と、使われているアクションの権限も必要です。`/api/automations` の一覧・作成・取り込み・`/executions`・`/confirmations` は、`server_id` の代わりに `group_id` を受け取ります。

**取り込みのアップロード API（`import_sessions`、`server.create` 権限）**:

- `POST /api/v1/import/sessions` に `import_type="folder"`、`folder_name`、`total_files`、`total_bytes` を渡して作成します。圧縮ファイルでは `import_type="archive"`、`file_name`、`total_bytes` を渡します。使用中の名前には番号が付きます。
- `POST /api/v1/import/sessions/{id}/files` は、一覧を 1 回 2,000 件まで登録します。本文は `scan`（一覧ごとの任意の ID）、`files`（`[パス, サイズ, 更新日時（秒）]` の配列）、`empty_dirs`、`final` です。応答の `files` は `[ファイル ID, 受信済みバイト数]` を同じ順に返します。新しい `scan` で登録し直すと再開になり、サイズと更新日時が同じファイルは受信済みの内容を引き継ぎます。圧縮ファイルは 1 件だけの一覧として登録し、サイズが違えば `409`（`IMPORT_SOURCE_CHANGED`）を返して受信済みの内容を残します。
- `PUT /api/v1/import/sessions/{id}/batch` の本文は、4 バイトのヘッダー長（ビッグエンディアン）、JSON ヘッダー `[[ファイル ID, 位置, 長さ], ...]`、同じ順のデータです。1 回に 500 個・`IMPORT_CHUNK_SIZE_BYTES` までで、同じ内容を再送しても結果は変わりません。位置が受信済みより先なら `409`（`IMPORT_CHUNK_ORDER`、`params.expected`）、空き容量が足りなければ `507` を返します。この端末で保存できないファイルは `failed` に入ります。
- `POST /api/v1/import/sessions/{id}/skip` は、受信できていないファイル（`file_ids`）を除外します。
- `PUT /api/v1/import/sessions/{id}/compare` は、`batch` と同じ形式でファイルの一部を受け取り、受信済みの内容と異なるファイルの ID を `differing` で返します。続きを送る前の確認に使います。`?discard=true` を付けると、異なるファイルを最初から受信し直します。
- `GET /api/v1/import/sessions/{id}` は件数と容量だけを返し、一覧は含みません。`config.attention` がある場合は受信済みのデータを残したまま止まっています。`PATCH` で `jar_file` や `target_server_name` を選ぶか、原因を取り除いてから、もう一度 `commit` してください。`kept` は、残っているデータの量と削除予定の日時です。
- `mc_version` と `java_version` は、空にするか省略すると、ファイルから判定した値を使います。
- `manifest` や圧縮ファイルを `PUT .../chunks` で順に送る従来の方法も使えます。

**ファイルのアップロード API（`file_uploads`、`server.file.write` 権限）**:

- `POST /api/files/{server_id}/uploads` に `path`（送り先のフォルダ）、`total_files`、`total_bytes` を渡して作成します。`GET` は、自分の終わっていないアップロードの一覧を返します。
- 以降は `/api/files/{server_id}/uploads/{id}` の下で、取り込みと同じ形式の `POST .../files`、`PUT .../batch`、`PUT .../compare`、`POST .../skip` を使います。すべて受信すると自動で配置します。応答の `upload.status` は、配置が終わると `completed`、まだなら `processing` です。
- 一覧の最後のページを登録したときに、同じ名前のファイルや送れないファイルがあると、`review` に件数と名前（100 件まで）が入ります。`POST .../conflicts` に `policy`（`overwrite`・`skip`・`keep_both`）を渡すと続けられます。応答の `left_out` は、送る必要のないファイルの ID です。
- `upload.attention` がある場合は、受信済みのデータを残したまま配置を待っています。`POST .../place` でもう一度配置します。`UPLOAD_SERVER_RUNNING`（稼働中のサーバーのワールドを置き換える）では `mode` に `stop`（`server.lifecycle.stop` 権限が必要）か `now`、`UPLOAD_CONFLICT`（送っている間に同じ名前のファイルができた）では `POST .../conflicts` を使います。
- `DELETE` は取り消します。送り先は変わりません。
- `POST /api/files/{server_id}/upload` は、1 ファイルを 1 回の通信で送る従来の方法です（2 GiB まで）。失敗しても、既存のファイルは変わりません。

**クラッシュ解析 API（`servers`）**:

- `GET /api/servers/{server_id}/crashes?limit=10`: クラッシュ履歴と遮断の状態（`server.console.read`）。
- `GET /api/servers/{server_id}/logs/analysis?log_id=...`: 指定したログの解析結果（`server.console.read`）。
- `POST /api/servers/{server_id}/crash-guard/reset`: 起動せずに遮断を解除（`server.lifecycle.start`）。
- サーバー情報の `crash_guard_state` は `closed`（通常）、`half_open`（手動起動後の確認中）、`open`（遮断中）のいずれかです。

**ワールドリセット API（`world_resets`）**:

- `GET /api/servers/{server_id}/world/reset-targets`: 自動リセットで選べる次元と追加ワールド（`server.settings.read`）。
- `GET /api/servers/{server_id}/world/reset-jobs`: 予約中・実行中のリセット、次回の予定、最近の結果（`server.settings.read`。予定の表示には `server.automation.read` も必要）。
- `DELETE /api/servers/{server_id}?delete_files=true`: 登録を外して `{"removing_files": true}` を返し、フォルダは裏で削除します。結果は通知で確認できます。再起動で途切れた削除は、起動後に続けます。
- `DELETE /api/servers/{server_id}/world/reset-jobs/active`: 予約の取り消し（`server.settings.write`）。実行中は `409`、予約がなければ `404` を返します。
- 予約があるサーバーに `start`・`restart` を要求すると、`{"background": true}` を返し、リセットと起動を続行します。結果は通知で確認できます。停止したサーバーの接続だけがポートに残っている場合も同じ応答を返し、ポートが空いてから起動します。この場合は、起動できなかったときだけ通知します。ほかのアプリがポートを使用中なら `409` を返します。
- `world_reset` を含むオートメーションの作成、更新、複製、取り込み、有効化、即時実行、承認には `X-Reauth-Token` が必要です。即時実行は `{"status": "queued"}` を返します。

**画面表示用の値**:

- `GET /api/servers` の `online_players`: 稼働中のサーバーの参加人数。収集済みの値を返し、`server.lifecycle.read` がない場合や不明な場合は `null` です。
- `GET /api/servers/{server_id}/status` の `backup_running`: バックアップの実行中は `true`（`server.lifecycle.read`）。

**バックアップ (`/api/backup/{server_id}`)**:

- 復元・プレビュー・ダウンロード・削除では、`path` の代わりに `backup_id` を指定できます。両方ある場合は `backup_id` を優先します。別の場所にしかないバックアップの `path` は、ローカルにあった場合の位置を示し、ファイルは存在しません。
- `GET .../list` の `local_state`: `kept`（ローカルにある）、`none`（別の場所だけ）、`held`（送れなかったため一時保管中）。
- `POST .../restore-plan`: 復元の方式（`normal`・`direct`・`impossible`）と、必要な容量、空き容量を返します。`direct` の復元には、`options` の `direct: true` が必要です。
- `POST .../fetch`・`POST .../fetch-state`: 別の場所にあるファイルを一時的にローカルへ取り出し、進み具合を返します。
- `POST .../held/{backup_id}/resend`・`DELETE .../held/{backup_id}`: 一時保管中のバックアップを送り直す、または破棄します。
- `GET .../connections`・`DELETE .../connections/{connection_id}`: 保持している接続情報の一覧と削除。秘密の値は返しません。
- `DELETE .../restore-state`: 途中で止まった復元の印を消し、サーバーの起動を許可します。
- `GET /api/dashboard/overview?widgets=...&digest_since=...`: `away_digest`（指定時刻からの記録。過去 7 日以内、省略時は 24 時間前から）と `next_steps`（次にするとよいこと）を含みます。閲覧権限のない項目は `null` になるか、含まれません。

---

## 2. 認証方式・CSRF 防御・高権限再認証 (`X-Reauth-Token`)

SectorTail はブラウザ向けの Cookie＋CSRF 認証と非ブラウザ向けの Bearer 認証を併用できます:

- **`HttpOnly` Cookie ＋ Double-Submit CSRF**:
  - `POST /api/auth/login`（フォーム形式 `OAuth2PasswordRequestForm`。TOTP／Passkey／SSO 時は `/api/auth/mfa/verify`・`/api/auth/mfa/bootstrap`・`/api/auth/passkeys/{login,mfa}/*`・`/api/auth/sso/{slug}/authorize` ＋ `/api/auth/sso/exchange`）は `st_access_token`（`HttpOnly`, `SameSite=Lax`, 条件付き `Secure`）と JavaScript から読取可能な `st_csrf_token` Cookie を発行します。
  - Cookie で認証された状態変更リクエスト（`POST`, `PUT`, `PATCH`, `DELETE` のうちログイン等 CSRF 除外ルート以外）は、`CSRFMiddleware` によりヘッダー `X-CSRF-Token` と `st_csrf_token` の定数時間一致検証、および `Origin`/`Referer` 検証を受けます。
- **表示設定**: `/api/auth/me` は `ui_preferences` を返し、`PATCH /api/users/me/ui-preferences` で `advanced_open`・`dismissed_guides`・`home_seen_at` を個別に更新できます。アカウントに保存するため、すべての端末で共有されます。
- **初回パスワード強制変更ゲート**: `must_change_password=true` のアカウントはパスワード変更（`POST /api/users/me/password`、および `/api/auth/me`・`/api/auth/logout`）以外の通常管理 API を利用できません。
- **`.env` と共通の設定 (`/api/settings/runtime`)**: `GET`（`menu.settings.read`）は、各設定の現在の値 `value`、初期値 `initial`、`initial_from_env`、`changed`、`protected`、範囲を返します。秘密の値は伏せます。`PATCH`（`menu.settings.write`）は `{"values": {"BACKUP_MAX_COUNT": 20}, "reset": ["METRICS_INTERVAL_SECONDS"]}` を受け取り、すべて検証してから保存し、すぐに反映します。不明な名前、`.env` だけの設定、範囲外の値には `400` を返します。`GET /api/settings/env` は、`.env` でだけ変えられる設定を理由とともに返し、大半の値は伏せます。
- **ステップアップ再認証 (`X-Reauth-Token`)**: 重要エンドポイント（`POST/DELETE /api/settings/oauth-clients`, 保護された設定を含む `PATCH /api/settings/runtime`, `POST/PUT/DELETE /api/admin/sso/providers*`, `POST /api/network/binaries/{provider}/install`, `POST/PUT/DELETE /api/network/tunnels*`, `POST /api/system/update/{apply,apply-zip,rollback}`, `DELETE /api/servers/{id}`, `POST /api/servers/{id}/{rcon/regenerate,force-kill}`, `DELETE /api/users/{id}`, `POST /api/users/{id}/mfa/force-reset`, コマンドhooks付バックアッププロファイル操作, アラートインシデントの `execute`/`approve`, `POST /api/security/sessions/revoke-all`）では `POST /api/security/reauth` または `POST /api/security/passkeys/reauth/verify` が発行する短命トークン（`REAUTH_TOKEN_TTL_MINUTES=5`）を要求します。（※ユーザー自身の `POST /api/security/mfa/disable` は `X-Reauth-Token` ではなく JSON ボディ内のパスワード＋TOTP コードを直接検証します。）

---

## 3. ワンタイムチケット認証 WebSocket（コンソール ＆ 共有イベントバス）

長期 JWT を URL クエリに露出させないため、コンソール・共有イベント双方で 2 段階チケット方式（`ws_ticket_service`, TTL 30 秒）を採用しています:

1. **ライブサーバーコンソール (`WS /api/console/{server_id}/ws?ticket=<ticket>`)**:
   - `POST /api/console/{server_id}/ws-ticket`（`server.console.read` およびサーバースコープ検証）でチケットを取得後、`is_allowed_origin` で Origin 検証を経て `{"type": "history", ...}` / `{"type": "log", ...}` / `{"type": "server_stopped"}` を受信します。`server.console.write` 保有時のみ `{"type": "command", "command": "..."}` が受理されます（クローズコード `4001`, `4003`, `4004`）。WS Upgrade 不可時は `GET /api/console/{server_id}/logs` ＋ `POST /api/console/{server_id}/command` へ自動フォールバックします。
2. **共有リアルタイムイベントバス (`WS /api/events/ws?ticket=<ticket>`)**:
   - 認証済みブラウザ（`must_change_password=false` 必須）は `POST /api/events/ws-ticket` で取得したチケットでタブあたり 1 本の接続を確立し（`RealtimeContext`）、4 チャネル（`notifications`, `tasks_lifecycle`, `dashboard_alerts`, `metrics`）に対して `subscribe` / `unsubscribe` / `ping` を送受信します。
   - サーバーはユーザーの RBAC 権限と `RoleServerScope` に基づいてフィルタリングされた JSON エンベロープ（`{"type": "event", "channel": "...", "event": "...", "server_id": "...|null", "ts": "...", "data": {...}}`）を配信し、ハートビート間隔ごとにセッション失効と `user.is_active` を再検証して失効時は `4001` で即時切断します。WS 不可時は既存 HTTP ポーリングへ無音フォールバックします。

---

## 4. レート制限・`i18n:` エラー・OpenAPI 公開制御

- **レート制限**: `slowapi` がログイン、MFA 検証、パスワード変更（`/api/users/me/password`）、`/api/security/*` MFA/再認証、ファイルダウンロードチケット発行、`/api/admin/logs/*`、メトリクスエクスポート（`/api/metrics/{server_id}/export`）、およびクライアントログ送信（`/api/system/client-logs`）を保護し、超過時は HTTP `429` を返します（`RateLimitExceeded`）。
- **ダウンロードジョブ制御・重複ガード・通知削除 API**: `POST /api/servers/{server_id}/download-jar`（`admin`、該当サーバーの `server.update`、またはスコープ内 `server.create` 保有者が実行可能）は残存 `.part` 一時ファイルの掃除と同一サーバーの過去失敗／キャンセル通知の整理を行ったうえでダウンロードを開始し、既に進行中の場合は HTTP `409`（`i18n:api.servers.download_already_running`）を返します。`POST /api/servers/{server_id}/download/cancel` は稼働中ジョブとサブプロセスを中断して通知を即座に `cancelled` へ修復します。また終了済み通知整理向けに `DELETE /api/notifications/{notification_id}` および `DELETE /api/notifications`（`menu.notifications.read` 保有者のうち管理者または自分宛て通知所有者のみ許可、実行中・キャンセル中は `409` 保護、セキュリティ通知非対象）を提供します。
- **Bedrock チャンネル解決・プレビュー・アップグレード・プレイヤー明示同期 API**: `GET /api/servers/bedrock-version?channel=stable|preview` は Mojang 公式リンク API（障害時は `Bedrock-OSS/BDS-Versions` フォールバック）から正規バージョンおよび URL を返却します。`GET|POST /api/servers/download-preview` は `bedrock_channel` を受け付け、`POST /api/servers/{server_id}/upgrade` は任意の `bedrock_manual_url` / `bedrock_channel` を受理（Bedrock 自動最新時は `target_version=""` 可）しつつ、稼働中プロセスや進行中ダウンロードとの競合を遮断します。非 4 セグメントの Bedrock バージョン指定時は警告ログを記録して選択チャンネルの最新版へ安全にフォールバックし（手動 URL の SSRF 検証は厳格維持）、解決済みの 4 セグメントバージョンは新規作成・ダウンロード時とアップグレード時の双方で `minecraft_servers.mc_version` へ永続化されます。`GET /api/players/{server_id}/online` は通常時は共有キャッシュ／ログ追跡値を返し、`refresh=true` 指定時のみ対応ゲームサーバーに対して RCON 優先 `list` 同期を実行します。
- **翻訳可能エラーレスポンス**: 多くの業務エラーは `detail` に `i18n:` プレフィックス付きキー（例: `i18n:update.container.blocked_error`）を返し、フロントエンドでユーザー言語へ翻訳表示されます。
- **Discord プレースホルダー・テンプレート・Bot 資格情報連携・アラートチャネルテスト API**: `GET /api/discord/placeholders` で 42 種の動的変数定義を返却し、`/api/discord/templates` および `/api/servers/{server_id}/discord/templates` で組み込み 17 プリセットとカスタムテンプレート（`DiscordMessageTemplate`）の CRUD を提供します。`POST /api/servers`（グローバル `bot` 限定）および `PATCH /api/servers/{server_id}`（グローバルまたは同一サーバー `bot`）は `discord_bot_credential_id`（更新時は `clear_discord_bot_token` も対応）と `discord_config`（`discord_config_json`）を保存し、`DiscordCredentialSet` 応答は `linked_server_count` / `linked_server_names` を返却、参照中の削除は HTTP `409 Conflict`（`i18n:discord_cred.error.in_use_by_servers`）で保護されます。また `POST /api/alerts/channels/test` は `"email"` / `"webhook"` に加えて `"discord"`（重要度色付き Embed 送信）に対応します。
- **OpenAPI / Swagger UI 制御**: 本番環境（`APP_DEBUG=false`）では `/api/docs`・`/api/redoc`・`/openapi.json` はすべて無効化（`404`）されます。開発環境でのみ `APP_DEBUG=true` で有効化してください。
