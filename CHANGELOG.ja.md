# 変更履歴 (`CHANGELOG.ja.md`)

> **Language / 言語**: [English (CHANGELOG.md)](CHANGELOG.md) | **日本語**

**SectorTail** における主な変更点を本ファイルに記録します。  
形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に準拠し、バージョン番号の正本は [data/app-info.json](data/app-info.json) に従います。GitHub Releases 公開・リリースノート整備の手順は [リリース作業ガイド](docs/ja/release-guide.md) を参照してください。

---

## [Unreleased]

- `v0.0.2` 以降の将来拡張や要望事項は [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) にて管理します。

---

## [0.0.2] - 2026-12-10

### 追加 (Added)
- **Ubuntu 最小権限 `systemd` インストーラ (`install-ubuntu-service.sh`)**: ログインシェルを持たない専用システムユーザー `sectortail` 配下に `/opt/sectortail` を構築する冪等スクリプトを新設。`/var/cache/sectortail` (`0750`) の事前作成、`ProtectHome=yes` 境界とユーザーホーム内ツールチェーン（`nvm` / `pyenv` 等）および `1024` 未満特権ポートの事前検証、拡張子なしバイナリの `+x` を維持する `--fix-permissions`、旧プロセス停止確認と WAL 整合コピーを伴う `--migrate-from`、および `--uninstall` / `--remove-user` に対応。
- **単一ハードニング済み `systemd` ユニット (`deploy/sectortail.service`)**: `User=sectortail`、`Group=sectortail`、`UMask=0027`、`KillMode=mixed`、`TimeoutStopSec=120`、`LimitNOFILE=65536`、`ProtectSystem=strict`、`ProtectHome=yes`、`PrivateTmp=yes`、`NoNewPrivileges=yes`、空 `CapabilityBoundingSet=`、`CacheDirectory=sectortail`、および `EnvironmentFile=` より前に配置した `Environment=` 既定値を定義。

### 変更 (Changed)
- **Ubuntu 起動／ロールバックおよび SQLite ファイル権限保護の強化**: 旧 `sectortail-backend.service` と `sectortail-frontend.service` を `deploy/sectortail.service` へ統合し、`start-ubuntu-prod.sh --install-systemd` はホーム配下実行時に `/opt/sectortail` 導入へ安全委譲するよう改善。`rollback.sh` へ `systemd` 稼働中ガードと無限再帰防止付き権限降格を追加し、`backend/database.py` で POSIX 環境の SQLite DB/WAL/SHM ファイル（`sector_tail.db*`）を `0600` に制限、`startup_supervisor.py` の非コンテナ停止待機上限を `45s` に拡大、`update_archive.py` / `rollback_update.py` のクリーン同期に `deploy/*.service` を追加。

---

## [0.0.1] - 2026-11-27

### 追加・新規公開 (Added)
- **マルチエディション Minecraft サーバー管理**: 6 カテゴリ **16 種類のサーバーソフトウェア**（`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`）の作成・起動・停止・再起動・複製・削除を統合提供。
- **リアルタイムコンソール・共有イベントバス・ファイル・データパック・プレイヤー管理**: ワンタイムチケット式 WebSocket コンソールに加え、アプリ全体の通知・タスク/状態遷移・ダッシュボード/アラート・指標を配信する共有イベント WebSocket（`WS /api/events/ws`、HTTP ポーリング自動フォールバック付）、`server.properties` エディタ、`resolve_within` 境界付きファイルマネージャー、アーカイブ圧縮（`zip` / `tar.gz`）＆展開（`zip` / `tar.gz` / `tgz` / `7z` / `rar`）、ワールド初期化と ZIP 入出力、専用 **データパック** 管理 UI（`world/datapacks/` 導入・Modrinth 導入・`.disabled` 切替・オンライン `/reload`）、プレイヤー／権限管理、**Modrinth・CurseForge・Hangar・SpigotMC** 連携検索・導入・更新確認、インベントリ 3D アイソメトリックアイテム描画。
- **自動ポート開放および 3 方式トンネリング連携**: UPnP IGD / NAT-PMP / PCP によるルーター自動ポートマッピング＆リース自動更新・ゲートウェイ診断、および `playit.gg`・Cloudflare (`cloudflared`)・FRP (`frpc`) 外部トンネル統合管理（SHA-256 検証済みバイナリの保護ディレクトリ `data/tunnels/` 導入対応）。
- **バックアップおよびサーバーインポート基盤**: 10 種類の保存先（`local`, `google_drive`, `s3`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`）、暗号化バックアップ・プレビュー・復元、および 4 モードのサーバーインポート（`archive`, `folder`, `directory`, `orphan`）。
- **自動化・テレメトリ・アラート・通知**: 次回実行評価と確認ゲート付き多段 Cron スケジューラ、リアルタイム指標配信と日次ロールアップ、アラートルール（Dry-run シミュレータ付）およびインシデント承認管理、PDF レポート出力、Discord Bot / Webhook、SMTP メール送信。
- **セキュリティ・Passkeys・OIDC SSO・RBAC・内蔵 SFTP**: `argon2-cffi` ハッシュ、`joserfc` JWT、`HttpOnly` 認証 Cookie ＋ CSRF 検証（`X-CSRF-Token`）、初回ランダム管理者パスワードの生成と強制変更フロー（`/security`）、**Passkeys / WebAuthn**（パスワードレス認証・MFA 検証・再認証を `cbor_minimal` ＋ `cryptography` で実装）、**ユーザーログイン用 OIDC/OAuth2 SSO**（PKCE S256・HKDF 署名 state・バックアップ OAuth との分離・JIT 既定 OFF）、TOTP MFA＋ワンタイムリカバリーコード、再認証（`X-Reauth-Token`）、サーバースコープ付 RBAC・権限委任、構造化監査ログ、およびループバック既定の統合 SFTP（既定 OFF）。
- **クロスプラットフォーム・Docker・安全更新基盤**: Ubuntu（`setup-ubuntu.sh`, `start-ubuntu-prod.sh --install-systemd`）、Windows（`setup-windows.ps1`）、Docker / Docker Compose（`Dockerfile`, `docker-compose.yml`, 非 root `deploy/docker-entrypoint.sh`）、Android Termux 実験的対応（`setup-termux.sh`）、SHA-256 検証付き更新、CycloneDX 1.6 SBOM 生成、およびオフライン CLI ロールバック（`rollback.sh` / `rollback.bat`）。
- **ゆめかわ調パステル UI・日英対応・文書体系**: Tailwind CSS v4 ライト／ダーク UI、Next.js 16 `@serwist/next` PWA、`en_US` / `ja_JP` 翻訳とカスタム言語パック保護、`GPL-3.0-or-later` ライセンス整備（`LICENSE`, `NOTICE`, サードパーティ帰属 JSON）、および完全な日英ドキュメント体系（`docs/en/`, `docs/ja/`）。
