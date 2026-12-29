# セキュリティ設計モデル・本番強化チェックリスト (`docs/ja/security-model.md`)

> **Language / 言語**: [English](../en/security-model.md) | **日本語**

SectorTail はホスト上の Minecraft サーバープロセス、アーカイブファイル、外部連携資格情報、およびネットワークポートを扱うため、多層防御と最小権限の原則に基づいた安全設計を採用しています。

---

## 1. 信頼境界モデル (Trust Boundaries)

- **外部リバースプロキシ -> Next.js (`3000`) / FastAPI (`11443`)**: パブリック公開時は Nginx / Caddy で TLS を終端し、`PROXY_TRUSTED_HOSTS` に一致するプロキシの `X-Forwarded-Proto` / `X-Forwarded-For` と `CORSMiddleware` / `is_allowed_origin` でオリジンを検証します。
- **ブラウザ -> バックエンド認証セッション**: `localStorage` に JWT を置かず、`HttpOnly` 認証 Cookie（`st_access_token`）と `X-CSRF-Token` Double-Submit 検証を組み合わせて XSS によるトークン窃取と CSRF を同時に防御します。
- **コントロールプレーン -> Minecraft プロセス**: 各サーバーは `SERVERS_DIR` 配下に隔離され、JVM 引数検証と独立した出力ログ（`logs/instances/<server_id>.log`）で実行されます。Ubuntu の `systemd` 本番構成では、プロセスツリー全体がログイン不可の専用システムユーザー `sectortail` 配下（`User=sectortail`, `Group=sectortail`, `NoNewPrivileges=yes`, 空 `CapabilityBoundingSet=`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `KillMode=mixed`, `LimitNOFILE=65536`）で稼働し、管理下サーバー・MOD・トンネルプロセスを一般ログインユーザーや `root` から分離します。
- **コントロールプレーン -> 外部バックアップ・Mod API**: 外部接続時は SSRF IP 遮断および HMAC バインド済み OAuth state 検証を通過させます。

---

## 2. 認証・セッション管理・認可制御

- **パスワードハッシュと署名暗号**: パスワードは **Argon2id**（`argon2-cffi`）、JWT は **`joserfc`**（`HS256`/`HS384`/`HS512`）を使用します。本番モード（`APP_DEBUG=false`）では脆弱または既定プレースホルダーの `SECRET_KEY` での起動を拒否します（`validate_runtime_security`）。
- **初回管理者ランダムパスワード**: DB 初回作成時は `admin` に高エントロピーなランダムパスワードを発行して `data/initial_admin_password.txt`（権限 `0600`）へ保存し、`/security` で変更するまで（`must_change_password=true`）一般管理 API および SFTP ログインをロックします。
- **MFA とリカバリーコード**: `/api/security/mfa/setup` から TOTP 認証アプリ連携を設定可能で、同一タイムステップ再利用防止（`mfa_last_used_step`）、`mfa_pending` JWT の単回利用検証（`_CONSUMED_MFA_PENDING`）、および使い切りリカバリーコードを備えます。管理者によるユーザー単位の MFA ポリシー設定（`User.mfa_policy`: `required` / `optional` / `disabled`、`PUT /api/users/{user_id}/mfa/policy`）も利用可能です。
- **Passkeys / WebAuthn (`webauthn_service.py`, `cbor_minimal.py`)**: Pure-Python CBOR/COSE ＋ `cryptography` により ES256 (`-7`)・RS256 (`-257`)・EdDSA (`-8`) 署名を検証し、単回チャレンジ消費、RP ID・Origin 照合（`WEBAUTHN_RP_ID`, `WEBAUTHN_ORIGINS`）、`sign_count` 単調増加検査、`must_change_password`・`LoginLockout` 適用に加え、Passkey による第 2 要素 MFA および `X-Reauth-Token` 再認証を提供します。
- **ユーザーログイン用 OIDC / OAuth2 SSO (`sso_service.py`)**: 管理者が登録する外部プロバイダ（`sso_providers`、クラウドバックアップ用 `oauth_client_secrets` とは完全分離）で HTTPS/ループバック Issuer 検証、PKCE S256＋HKDF 署名 `state`、OIDC `id_token` の `alg` ホワイトリスト（`alg=none` や対称鍵混同を拒否）、リダイレクト URI のクエリ・フラグメント拒否、`jit_provisioning=false` 既定、`must_change_password` 強制、および管理者設定変更時の `X-Reauth-Token` を強制します。
- **DB 永続ロックアウト (`LoginLockout`)**: HTTP `/api/auth/*`・SFTP パスワード・SFTP MFA の試行失敗を `(username, ip_address)` 単位で DB に永続記録し、再起動を跨いだブルートフォース耐性を確保します（`/api/auth/mfa/verify`・`/api/auth/passkeys/*`・`/api/auth/sso/*` はレート制限と監査・通知ログで保護されます）。
- **セッション追跡と再認証 (`X-Reauth-Token`)**: `UserSession` で発行セッションを管理し個別／一括失効（`/api/security/sessions`）を行えるほか、高危険操作では短命再認証トークン（`X-Reauth-Token`）を要求します。
- **スコープ付き RBAC と権限委任**: 詳細権限 `Permission`、`Role`、`Usergroup`、`RoleServerScope`、期限付き権限（`UserPermissionGrant` / `GroupPermissionGrant`）、および上限付き委任ルール（`DelegationRule`）により操作対象を限定し、重要操作は `audit_logs` と `logs/audit/operations_YYYY-MM-DD.log` に記録します。
- **委任の境界 (`delegation_service.py`)**: 非管理者によるロールや権限の付与・剥奪は、1 つの有効な委任ルールにロール（または権限）とサーバーの両方が収まり、かつ本人がその権限を対象サーバーで保持している場合だけ許可します。複数ルールの範囲は組み合わせません。グループのメンバー変更では、グループのロールと個別権限にも同じ検証を行います。`admin` への変更は管理者だけが行え、パスワードと MFA のリセットは、対象ユーザーの全権限を実行者も保持している場合に限ります。
- **ホスト信頼境界による管理者緊急回復**: パスワード／MFA／Passkey 紛失やロックアウトからの緊急復旧は未認証 Web API を設けず（ログイン画面のヘルプモーダルは完全な静的案内のみ）、OS ホスト上の `recover-admin.sh` / `recover-admin.bat`（TTY `getpass` 入力・平文 CLI 引数禁止・POSIX UID／WAL `0600` 保護・複数インスタンス曖昧さ検知）または起動時ワンショット `RESET_ADMIN_REQUEST`（既定 30 分失効の `0600` 一時パスワード発行）で実行され、既存 `UserSession`・`token_invalid_before`・接続中 Console/Events WebSocket を即座に失効させます（[管理者緊急回復ガイド](admin-recovery.md)）。

---

## 3. ファイル・アーカイブ・SSRF・JVM・SFTP 防御対策

| 攻撃対象面 | 実装されている防御策 |
|---|---|
| **パストラバーサル・Symlink** | ファイル操作・バックアップ・インポート・ログ取得すべてで `resolve_within`（`Path.resolve()` ＋ `relative_to()`）による境界検証を実施し、`ensure_no_symlink_ancestors` およびアーカイブ展開処理で Symlink を拒否。ローカルバックアップ先は `BACKUP_DIR` と `BACKUP_ALLOWED_LOCAL_ROOTS` に限定。取り込みではサーバー名も検証し、`SERVERS_DIR` の外と、受信中のファイルを置く `.import-staging` への配置を拒否 |
| **他サーバーのバックアップ・保存済み認証情報 (`backup_scope.py`)** | 他の登録済みサーバーの `BACKUP_DIR/<サーバー ID>` は、管理者を含めて保存先に使用不可。非管理者が設定できるのは自サーバーの領域だけで、管理者が設定した共有ルートでは記録済みのコピーのみ参照可能。伏せ字の秘密情報は、保存時と同じ種別・ホスト・ポートに限り再利用 |
| **設定から外れた保存先の接続情報 (`backup_connections.py`)** | その場所にしかないバックアップがある間だけ、暗号化して保持し、なくなると削除。API と画面には名前・種別・件数だけを返す。画面からすぐに削除することもでき、操作は監査ログに記録 |
| **別の場所から取り出したアーカイブ (`backup_fetch.py`)** | 記録済みの SHA-256 と一致しなければ、サーバーを止める前に復元を中止。一時ファイルは `BACKUP_DIR` の中に置き、最後に使ってから 30 分後と起動時に削除。展開にはローカルのアーカイブと同じ検査を適用 |
| **起動ファイルの改変 (`path_safety.py`)** | `run.sh`・`user_jvm_args.txt` などの判定は、`.`／`..` の正規化、Windows の末尾ドットと代替データストリームの除去、シンボリックリンク解決の後に実施。非管理者は、起動ファイルを含むフォルダの削除・移動・複製も不可。非管理者の復元では、SectorTail が作成したバックアップと SHA-256 が一致しないアーカイブの起動ファイルを除外 |
| **ファイルのアップロード (`file_upload_service.py`, `file_placement.py`)** | 作成・受信・配置のたびに `server.file.write` を確認し、配置の直前にも本人の権限を確かめる。他人のアップロードは操作できない。送り先の中のリンクの先、別の種類のものがある名前、SectorTail の作業フォルダには書き込まず、書き込む直前にもフォルダがリンクに置き換えられていないかを確認する。起動ファイルは管理者以外を拒否。稼働中のサーバーを停止してから配置する場合は `server.lifecycle.stop` も必要。1 回の送信ごとに、件数・容量・置き換えた数・先頭の名前を監査ログに記録 |
| **アーカイブ攻撃 (ZipSlip / Bomb)** | 展開前に `..`・ドライブ指定・Symlink・ハードリンクを検出し、エントリ数（`1000000`）、圧縮率（`100倍`）、展開サイズ（`IMPORT_MAX_EXTRACT_BYTES` / 更新時 `2 GiB`）を強制制限 |
| **SSRF (外部ストレージ / Mod・Datapack / OAuth / カタログ)** | 外部ストレージ・Webhook 通信では名前解決結果の RFC1918 プライベート IP 接続を既定で拒否し（`BACKUP_ALLOW_PRIVATE_NETWORK=false`）、ループバック（`127.0.0.0/8`, `::1`）・メタデータ（`169.254.0.0/16`）・CGNAT（`100.64.0.0/10`）は設定を問わず常時遮断。Mod・Modpack・Datapack 取得（`mod_download_guard.py`）は HTTPS・信頼済み CDN 許可リスト（`modrinth.com`・`curseforge.com`・`hangarcdn.papermc.io`・`api.spiget.org` 等）・フェイルクローズ DNS/IP 検査を強制。OAuth/SSO の `state` は HKDF 導出 HMAC 署名で改ざん防止 |
| **データパック隔離 (`datapack_service.py`)** | `resolve_within` で `<world_dir>/datapacks/` 配下へ厳格隔離した上で、展開前 ZipSlip・Symlink/ハードリンク・圧縮率/サイズ上限および `pack.mcmeta` 構造を検証。稼働中サーバーへの `/reload` 実行時は `server.console.write` を確認 |
| **ワールドの消去 (`world_reset/`)** | 対象は `level-name` と実在するフォルダから判別し、パスの手入力は受け付けない。サーバーフォルダの外、シンボリックリンク、判別できない構成では何も消去せずに中止。自動リセットの設定・有効化・即時実行・承認には `server.settings.write` と `X-Reauth-Token` が必要。予約、取り消し、成功、失敗を監査ログに記録 |
| **サーバーグループ (`server_group_service.py`)** | 変更には、変更前と変更後の全サーバー、および移動元のグループの全サーバーに対する `server.update` が必要。見る権限のないサーバーは名前を返さず、存在することだけを示す。作成・変更・削除を監査ログに記録。操作の対象は、対応する `server.lifecycle.*` を持つサーバーに限る。通知は、グループの全サーバーを見られる人だけに届く |
| **グループのオートメーション (`automation_scope.py`)** | 他者の設定を通じて権限のないサーバーを操作できないよう、全メンバーに対する権限を要求する。オートメーションのあるグループへサーバーを加えるときも同じ。グループ外のサーバー、ワールドのリセット、スクリプト、複製、個別の起動・停止は API で拒否し、実行の直前にもメンバーを確認する |
| **UPnP LAN 境界・トンネル実行隔離** | `upnp_service.py` はゲートウェイ探索・制御先を RFC 1918 LAN 範囲のみに制限し、XML DOCTYPE/外部実体展開を拒否。`tunnel_binary_service.py` / `tunnel_manager.py` は導入および起動設定変更に `X-Reauth-Token` を必須化し、公式 GitHub Release バイナリを SHA-256 検証後に保護領域 `data/tunnels/bin/` へ配置、`frpc.toml`/`cloudflared` 設定は `0600` で `data/tunnels/runtime/` へ書き出し非シェルで起動 |
| **自宅の IP アドレスの取得と表示 (`public_ip_service.py`)** | 管理者がポート開放の案内を開き、ルーターから分からない場合だけ問い合わせる（`POST /api/network/public-address`）。宛先は固定の HTTPS 2 件で、リダイレクトと環境変数のプロキシを使わず、4 秒・64 バイトで打ち切り、グローバル IPv4 アドレス 1 つだけの応答を受け付ける。結果はメモリに 10 分だけ保持し、データベース・ログ・監査ログに残さない。画面では求められるまで伏せる。管理者はオフにできる |
| **`server.properties` の改ざん (`server_properties.py`)** | 設定 API では `rcon.password` を返さず、変更も受け付けない（再生成には `X-Reauth-Token` が必要）。キー名は前後の空白を除いて判定し、Java が別のキーとして解釈し得る文字（空白・`=`・`:`・`\`・制御文字、先頭の `#`・`!`）を拒否。値の改行と NULL 文字を除去し、Java 版では行継続になる末尾の `\` をエスケープ |
| **コマンド・JVM インジェクション** | カスタム JVM 引数に対する禁止フラグ検査（`FORBIDDEN_JVM_ARG_PREFIXES` および `@argfile` 拒否）と管理者限定の保護起動ファイル制御を実施し、インポート時の Unix `0755` 実行権限付与は `data/config/executable_allowlist.default.json` に従い管理（ユーザー入力のシェル展開なし） |
| **アプリ上で変更する設定** | 画面で変更できるのは、`core/setting_registry.py` で分類した設定だけ。秘密の値、SFTP の公開、プライベートネットワークへのバックアップ、ログインの維持時間、HSTS は、管理者と `X-Reauth-Token` が必要。キーは暗号化して保存し、応答では伏せ、監査ログにも残さない。起動・保存先・オリジン・プロキシ・Cookie・更新の入手元は `.env` に残し、セッションを盗まれても変更できないようにする |
| **内蔵 SFTP (`SFTP_ENABLED=false`)** | 既定では無効化かつ `127.0.0.1` バインドで自動生成の `0600` `ssh-ed25519` ホスト鍵（`data/sftp_host_key`）を使用。`must_change_password` 遮断、DB ロックアウト、TOTP MFA、サーバー単位ファイルスコープ（`build_sftp_server_scopes`）を強制 |
| **Web セキュリティヘッダー・WS 認可・ログ保護** | セキュリティヘッダー（Next.js 側 `nosniff`・`X-Frame-Options: DENY`・CSP・`Cache-Control: no-store, must-revalidate`、FastAPI 側 条件付き `HSTS`・`Permissions-Policy`）、ワンタイムチケット（DL 60 秒／WS 30 秒）、`Origin` 検証、正規表現マスク（`***MASKED***`）を適用。コンソール WS および共有イベントバス `/api/events/ws` はチャネル単位 RBAC・サーバースコープ強制と、失効／無効化セッションのハートビート時即時遮断（`4001`）を実行 |

---

## 4. 本番環境セキュリティ強化チェックリスト

1. `.env` の `SECRET_KEY` に 32 文字以上の強固な乱数を設定し、`APP_DEBUG=false` で稼働させること。
2. 初回ログイン直後に `/security` で管理者パスワードを変更し、TOTP MFA を有効化すること。
3. Nginx / Caddy 等の HTTPS（WebSocket Upgrade 対応）リバースプロキシ背後に配置し、`PROXY_TRUSTED_HOSTS`・`COOKIE_SECURE_MODE=auto`（または `true`）・正確な `CORS_ORIGINS`（`*` 禁止）を設定すること。
4. 不要時は、SFTP と家庭や社内のネットワークへのバックアップ（`SFTP_ENABLED`、`BACKUP_ALLOW_PRIVATE_NETWORK`。`.env` と画面の両方）をオフのまま維持し、`BACKUP_ALLOWED_LOCAL_ROOTS` は必要最小限に留めること。
5. Ubuntu 等の POSIX 本番環境では専用非特権ユーザー分離（`install-ubuntu-service.sh` による `sectortail` アカウント、`UMask=0027`、`.env`・`data/initial_admin_password.txt`・`data/sftp_host_key`・`data/sector_tail.db*` の `0600` 徹底、`ProtectHome=yes` による `/home` 遮断）を維持すること。
6. 定期的に SQLite `.backup` 検証を行い、脆弱性発見時の連絡窓口は [SECURITY.ja.md](../../SECURITY.ja.md) に従うこと。
