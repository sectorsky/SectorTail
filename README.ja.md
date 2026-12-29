<p align="center">
  <img src="frontend/public/images/logo.svg" alt="SectorTail ロゴ" width="120" />
</p>

# SectorTail

<p align="center">
  <strong>Minecraft Java Edition &amp; Bedrock Edition 対応 セルフホスト型統合管理コントロールパネル</strong>
</p>

<p align="center">
  <a href="https://github.com/sectorsky/SectorTail/releases"><img src="https://img.shields.io/badge/Version-0.0.16-85C1FF?style=flat-square" alt="バージョン 0.0.16" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPL--3.0--or--later-FF85A1?style=flat-square" alt="ライセンス GPL-3.0-or-later" /></a>
  <a href="#対応環境動作要件"><img src="https://img.shields.io/badge/OS-Ubuntu%20%7C%20Windows%20%7C%20Docker%20%7C%20Termux-CDB4DB?style=flat-square" alt="対応 OS" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-BDE0FE?style=flat-square" alt="Python 3.11+" /></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-20.9%2B-B9F0C0?style=flat-square" alt="Node.js 20.9+" /></a>
  <a href="https://nextjs.org/"><img src="https://img.shields.io/badge/Next.js-16-CDB4DB?style=flat-square" alt="Next.js 16" /></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-Backend-85FFCA?style=flat-square" alt="FastAPI バックエンド" /></a>
  <a href="https://github.com/sponsors/sectorsky"><img src="https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-FF85A1?style=flat-square&logo=githubsponsors&logoColor=white" alt="GitHub Sponsors で支援する" /></a>
</p>

> **Language / 言語**: [English (README.md)](README.md) | **日本語**

<p align="center">
  <a href="#プロジェクト概要"><strong>概要</strong></a> ·
  <a href="#主な機能"><strong>主な機能</strong></a> ·
  <a href="#実際のアプリ画面uiデザイン"><strong>画面プレビュー</strong></a> ·
  <a href="#システム構成図"><strong>システム構成</strong></a> ·
  <a href="#インストール初期セットアップ"><strong>クイックスタート</strong></a> ·
  <a href="#停止再起動更新ロールバック"><strong>停止・更新</strong></a> ·
  <a href="#基本的な使い方"><strong>基本的な使い方</strong></a> ·
  <a href="#ドキュメント案内"><strong>ドキュメント</strong></a> ·
  <a href="#faqサポート情報"><strong>FAQ</strong></a>
</p>

---

## プロジェクト概要

**SectorTail** は、Minecraft（**Java Edition / Bedrock Edition**）のサーバー構築から日常運用までをブラウザひとつで完結できる、セルフホスト型の統合管理コントロールパネルです。

- **サーバーの管理をこれひとつで**: `Vanilla`・`Paper`・`Fabric`・`Forge`・`Bedrock`・プロキシなど **全 16 種類のサーバー** に対応。ライブコンソール、安全なファイル／データパック管理、Modrinth・CurseForge・Hangar・SpigotMC からの Mod / プラグイン導入まで一貫して操作できます。
- **公開・バックアップ・自動化を標準装備**: UPnP / NAT-PMP 自動ポート開放や外部トンネル（`playit.gg`・`cloudflared`・`frpc`）、**10 種類の保存先** に対応した暗号化バックアップ、時刻やイベントで動くオートメーション、指標レポート、アラート、Discord / SMTP 通知を備えています。
- **堅牢なセキュリティとチーム運用**: Passkeys、OIDC SSO、TOTP MFA、サーバー単位の細粒度 RBAC、操作監査ログ、内蔵 SFTP（既定ループバック）で安全に複数人運用できます。
- **はじめてでも迷わない画面**: 3 つの質問に答えるだけでサーバーを作成できます。自動再起動と自動バックアップは最初から選ばれていて、友達に送る接続先もコピーするだけです。細かい調整は「くわしい設定」からすべて行えます。
- **親しみやすいパステル PWA UI**: ゆめかわ調の Daydream ライト／Twilight ダークテーマと日英バイリンガル UI に対応し、PWA としても快適に扱えます。

共通の FastAPI ＋ Next.js ＋ SQLite WAL 構成により、**Ubuntu / Linux**、**Windows 10/11**、**Docker**、**Android Termux（実験的対応）** のいずれでも同じ操作感で動作します。

---

## 主な機能

| 領域 | `v0.0.16` 検証済み機能 |
|---|---|
| **サーバー構築・エディション** | 6 カテゴリ **16 種類のサーバー種別**（`Official`, `Mod`, `Plugin`, `Proxy`, `Crossplay`, `Hybrid`）に対応。3 つの質問で終わる作成、EULA 同意、複製、タグ分類、順番に起動・停止できる **サーバーグループ**、Java ランタイム自動判定/取得、`server.properties` 編集、クラッシュの原因推定と連続クラッシュ時の自動起動の遮断 |
| **コンソール・ファイル・通信露出** | ワンタイムチケット認証コンソール／共有リアルタイムイベント WebSocket（HTTP ポーリング自動フォールバック付）、停止中 `latest.log` 末尾表示、数十万ファイル・数百 GB を送れて途中から再開できるアップロード、`resolve_within` パス隔離、アーカイブ圧縮（`zip`, `tar.gz`）＆展開（`zip`, `tar.gz`, `tgz`, `7z`, `rar`）、ダウンロードチケット、ワールド初期化と ZIP 入出力、UPnP/NAT-PMP/PCP ポート開放、マネージド `playit.gg` / `cloudflared` / `frpc` トンネル |
| **プレイヤー・カタログ・データパック** | オンライン／オフラインプレイヤー一覧、ホワイトリスト／OP／BAN（停止時はサーバー JSON へ原子的に書込）、**Modrinth / CurseForge / Hangar / SpigotMC** 検索・導入・更新確認、専用 **データパック** UI（`world/datapacks/` アップロード・Modrinth 導入・`.disabled` 切替・オンライン `/reload`）、インベントリ 3D アイソメトリック描画 |
| **バックアップ・インポート** | **10 種類の保存先**（`local`, `s3`, `google_drive`, `onedrive`, `dropbox`, `ftp`, `ftps`, `sftp`, `smb`, `webdav`）、ローカルに残さず別の場所だけに保存する設定、`STENC1` AES-256-GCM 暗号化、プレビュー/復元、途中から再開できる **4 種のインポート方式**（`archive`, `folder`, `directory`, `orphan`。数十万ファイルのフォルダに対応） |
| **自動化・テレメトリ・通知** | 時刻・イベントをきっかけに複数アクションを実行するオートメーション（条件・テスト・承認付き。サーバー、サーバーグループ、全体の単位で管理）、定期的なワールドリセット（事前バックアップと失敗時の復元付き）、共有イベントバス経由リアルタイム指標配信と `5m`/`1h`/`1d` ロールアップ、アラートルール（Dry-run シミュレータ付）・インシデント承認、PDF/構造化レポート、Discord Bot / Webhook、SMTP メール送信 |
| **セキュリティ・Passkeys・SSO・RBAC** | Argon2id（`argon2-cffi`）、JWT（`joserfc`）、`HttpOnly` Cookie ＋ CSRF（`X-CSRF-Token`）、初回管理者ランダムパスワード＋強制変更、**Passkeys / WebAuthn**、**ユーザーログイン用 OIDC/OAuth2 SSO**（バックアップ OAuth と分離）、TOTP MFA＋リカバリーコード、再認証（`X-Reauth-Token`）、サーバースコープ付 RBAC / 権限委任、監査ログ、ループバック既定の内蔵 SFTP |
| **UI・PWA・運用** | Next.js 16 App Router PWA（`@serwist/next`）、Daydream ライト／Twilight ダークテーマ、利用者ごとに並べ替えられるホームとサーバーの概要、下部タブバーを備えたスマホ表示、`.env` の設定の多くを再起動なしで変えられ検索もできる全体の設定、日英 UI（`en_US` / `ja_JP`）＋カスタム言語パック保護、ヘルスゲート付起動スーパーバイザー、`.sha256` 検証済アップデート、オフライン CLI ロールバック |

### 対応サーバー種別（全 16 種類）

| カテゴリ | 対応サーバーソフトウェア | 主な特徴・注記 |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | 公式 Java 版 JAR および Bedrock Dedicated Server（`bedrock` は Android Termux 非対応） |
| **Mod** | `forge`, `neoforge`, `fabric` | インストーラ自動実行、Modrinth / CurseForge 経由の Mod・データパック管理 |
| **Plugin** | `paper`, `purpur`, `folia` | 高性能プラグインサーバー・マルチスレッド領域分散フォーク（Modrinth / Hangar / SpigotMC 対応） |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Java / Bedrock ネットワークプロキシ（ワールド非保持サーバー） |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | スタンドアロン Geyser ブリッジおよび Bedrock コンソール接続補助ツール |
| **Hybrid** | `youer` | Forge + Paper 互換ハイブリッドサーバー環境 |

> [!NOTE]
> **環境別の注意事項 (`v0.0.16`)**: Passkeys / WebAuthn は HTTPS または `localhost` 環境が必要、UPnP / NAT-PMP / PCP は CGNAT 配下を除く対応ルーターが必要（利用不可時は内蔵 `playit.gg` / `cloudflared` / `frpc` トンネルを利用）、CurseForge 検索には API キー（画面で登録するか `CURSEFORGE_API_KEY` に設定）が必要です。詳細な環境制約は [ユーザーガイド](docs/ja/user-guide.md#既知の制約とロードマップ) をご確認ください。

---

## 実際のアプリ画面・UIデザイン

SectorTail は Tailwind CSS v4 トークンと Framer Motion による微細アニメーションを用いた、ゆめかわ調のパステルデザイン（ライト: Daydream / ダーク: Twilight）を採用しています。

- 全デザイントークンおよび `frontend/public/images/` 配下の一次創作 SVG 26 種・PNG アイコン 15 種の詳細は [DESIGN.ja.md](DESIGN.ja.md)（[English](DESIGN.md)）と [docs/design-tokens.json](docs/design-tokens.json) をご参照ください。
- 以下の画面スクリーンショットはすべて隔離された合成デモ環境から実写撮影しています（`docs/assets/screenshots/` 配下に格納され、配布更新 ZIP からは自動除外されます）。

| ホーム（Daydream ライト） | ホーム（Twilight ダーク） |
|---|---|
| ![SectorTail ホーム（ライトテーマ）](docs/assets/screenshots/dashboard-light.png) | ![SectorTail ホーム（ダークテーマ）](docs/assets/screenshots/dashboard-dark.png) |

| コンソール（ダーク） | オートメーション（ライト） | 分析（ダーク） |
|---|---|---|
| ![SectorTail コンソール](docs/assets/screenshots/console-dark.png) | ![SectorTail オートメーション](docs/assets/screenshots/automation-light.png) | ![SectorTail 分析](docs/assets/screenshots/analytics-dark.png) |

---

## システム構成図

```mermaid
flowchart LR
    User["ブラウザ / PWA"] -->|"HTTP & 既定の同一オリジン WS (/api/* プロキシ + Cookie/CSRF)"| Next["Next.js フロントエンド (ポート 3000)"]
    User -.->|"任意の直接 WS/API (NEXT_PUBLIC_WS_URL / NEXT_PUBLIC_API_URL)"| API["FastAPI バックエンド (ポート 11443)"]
    Next -->|"/api/* プロキシ転送"| API
    API --> DB["SQLite WAL (48 ORM モデル)"]
    API --> MC["Minecraft Java & Bedrock プロセス群 (16 種)"]
    API --> SFTP["統合 SFTP (任意 / ポート 2222 / 既定 OFF)"]
    API --> Net["UPnP / NAT-PMP / トンネル (playit, cloudflared, frpc)"]
    API --> Backup["10 種の保存先 (Local, S3, GDrive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV)"]
```

- **同一オリジンプロキシ統合（既定）**: ポート `FRONTEND_PORT=3000` の Next.js が `/api/*` 通信（`NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` 未設定時はコンソール WebSocket `WS /api/console/{server_id}/ws?ticket=...` および共有リアルタイムイベント WebSocket `WS /api/events/ws?ticket=...` を含む）をポート `APP_PORT=11443` の FastAPI バックエンドへ透過転送します。
- **自動ポーリングフォールバックと任意直結指定**: リバースプロキシ等で WebSocket アップグレードが通らない場合は、コンソールおよび共有イベントバスの双方が自動的に HTTP ポーリングへフォールバックします。`NEXT_PUBLIC_WS_URL`（または `NEXT_PUBLIC_API_URL`）を明示指定した場合のみ直結ポート `11443` 等へ接続します。

---

## 対応環境・動作要件

| プラットフォーム | サポート水準 | 初期構築ツール | 本番起動スクリプト / 構成 | プラットフォーム特性・制約 |
|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | **完全対応**<br>`Full` | `install-ubuntu-service.sh`（推奨 `systemd`）または `setup-ubuntu.sh` | `sectortail.service`（`sectortail` ユーザー）または `start-ubuntu-prod.sh` | 専用非特権ユーザー `sectortail` 分離、単一ハードニング済み `systemd` ユニット（`deploy/sectortail.service`）、`p7zip-full`、全 `psutil` 指標 |
| **Windows 10 / 11** | **完全対応**<br>`Full` | `setup-windows.ps1` | `start-windows-prod.bat` | ネイティブ PowerShell / バッチ監視ループ、Win32 Job によるプロセスツリー管理 |
| **Docker / Compose** | **完全対応**<br>`Full` | `docker compose up -d --build` | 非 root コンテナ (`tini` + `deploy/docker-entrypoint.sh`) | `data/`, `servers/`, `backups/`, `logs/`, `java_runtimes/` 永続マウント。更新は `--build`（または独自レジストリ `pull`） |
| **Android Termux** | **実験的対応**<br>`Experimental` | `setup-termux.sh` | `start-termux-prod.sh` | `backend/requirements-termux.txt` と `pkg` OpenJDK（`21`, `23`, `24`, `25`）/ `7zip` を利用。Bedrock および Adoptium 自動取得は非対応。SELinux 制約により PID CPU 指標に制限あり |

### 動作要件

| 項目 | 要件 | 補足 |
|---|---|---|
| **Python** | `3.11+` | ルート統一 `.venv`（`backend/requirements.txt`、Termux は `backend/requirements-termux.txt`） |
| **Node.js** | `20.9+` | `frontend/` の Next.js 16 が要求する導入下限。CI では `20.18` と `22` を検証し、Docker は `22` を同梱 |
| **Java / OpenJDK** | `8` / `11` / `17` / `21` / `25` | Linux/Windows は自動検出・Adoptium 取得対応、Android Termux は `pkg` で導入 |
| **アーカイブ・DB** | `p7zip-full` / `7zip`、同梱 SQLite | WAL モードおよび外部キー制約を自動有効化（`DATABASE_URL` でパス変更可） |
| **利用ポート** | `3000/tcp`（UI・プロキシ済 API/WS） | 任意で `11443/tcp`（直結上書き指定時）、`2222/tcp`（`SFTP_ENABLED=true` 時のみ） |

---

## インストール・初期セットアップ

### 方法 A: Docker Compose（セルフホスト推奨）

```bash
git clone https://github.com/sectorsky/SectorTail.git
cd SectorTail
# 推奨: 先に安全な SECRET_KEY を生成（または .env.example の仮値のままコピーしない）
# （仮の SECRET_KEY がルート .env に残ると data/.env の自動生成が上書きされ起動拒否されます）
python3 scripts/init_env.py
docker compose up -d --build
```

> [!TIP]
> **コンテナ起動時の `SECRET_KEY` 自動生成**: `.env.example` を `.env` にコピーして使う場合は、必ず `docker compose up -d --build` 実行前に `SECRET_KEY=change-me-to-a-random-secret-key-at-least-32-chars` を 32 文字以上の乱数へ書き換えるか、該当行を削除してください。有効な `SECRET_KEY` が上書きされておらず `./data` が書込可能であれば、`deploy/docker-entrypoint.sh` が安全な鍵を `data/.env` へ自動生成します。`docker compose logs sectortail` または `data/initial_admin_password.txt` で初期 `admin` パスワードを確認し、`http://localhost:3000` を開いてください。

### 方法 B: 各 OS ネイティブ環境での構築と起動

| OS 環境 | 1. ランタイム・`.env` 構築 | 2. 本番スーパーバイザー起動 |
|---|---|---|
| **Ubuntu / Linux (`systemd` 推奨)** | `sudo bash install-ubuntu-service.sh` | `sectortail.service` により自動常駐（`/opt/sectortail`, `sectortail` ユーザー） |
| **Ubuntu / Linux (フォアグラウンド)** | `bash setup-ubuntu.sh` | `bash start-ubuntu-prod.sh` |
| **Windows 10 / 11** | `PowerShell -ExecutionPolicy Bypass -File setup-windows.ps1` | `start-windows-prod.bat` |
| **Android Termux** | `bash setup-termux.sh` | `bash start-termux-prod.sh` |

> [!CAUTION]
> **初回管理者パスワードと本番セキュリティ要件**
> データベース新規作成時、ユーザー名 `admin` の高エントロピーランダムパスワードが生成され、`data/initial_admin_password.txt`（`DATA_DIR` 配下、パーミッション `0600`）へ保存されると共に起動出力へ通知されます。初回ログイン時は `/security` 画面へ誘導され、**パスワード変更が完了するまで** 他の管理操作や SFTP 認証はロックされます（変更完了時に `data/initial_admin_password.txt` は自動削除されます）。本番モード（`APP_DEBUG=false`）は、既定または脆弱な `SECRET_KEY` やワイルドカード `CORS_ORIGINS` を指定すると安全のため起動を拒否します。

> [!NOTE]
> **LAN ファイアウォールとポート構成**: `3000/tcp` を開放すると Web UI、プロキシ済み REST API、および既定の同一オリジン WebSocket コンソールが利用できます。`11443/tcp` は `NEXT_PUBLIC_WS_URL` や `NEXT_PUBLIC_API_URL` で直結接続を指定する場合にのみ必要です（WebSocket ヘッダ透過可能なリバースプロキシや自動 HTTP ポーリング時は追加ポート開放不要）。`2222/tcp` は `SFTP_ENABLED=true` を有効にした場合のみ必要です。

---

## 停止・再起動・更新・ロールバック

### 停止・再起動の方法

| 導入形態 | 安全な停止方法 | 再起動 | 補足 |
|---|---|---|---|
| **Docker Compose** | `docker compose stop`（またはコンテナ削除を伴う `docker compose down`） | `docker compose restart` | `stop_grace_period: 90s` でワールド保存を待機。データ保持のため `-v` は付けない |
| **Ubuntu (スーパーバイザー)** | 実行ターミナルで `Ctrl+C`（またはスーパーバイザーへ `SIGTERM`） | `bash start-ubuntu-prod.sh` を再実行 | バックエンド／フロントエンドを順次停止し PID ファイルを自動削除 |
| **Ubuntu (`systemd`)** | `sudo systemctl stop sectortail.service` | `sudo systemctl restart sectortail.service` | 常駐解除は `sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall` |
| **Ubuntu (開発 `tmux`)** | `tmux kill-session -t sectortail-backend && tmux kill-session -t sectortail-frontend` | `bash start-ubuntu-dev.sh` を再実行 | `nohup` 起動時は `logs/server/{backend,frontend}.pid` 宛てに `kill` |
| **Windows 10 / 11** | `start-windows-prod.bat` のコンソール画面で `Ctrl+C` | `start-windows-prod.bat` を再実行 | `taskkill /T` により子プロセス群を含め安全終了 |
| **Android Termux** | 実行中の Termux セッションで `Ctrl+C` | `bash start-termux-prod.sh` を再実行 | `INT` / `TERM` トラップで両プロセスをクリーンアップ |

> [!NOTE]
> **稼働中 Minecraft サーバーの保護停止**: SectorTail バックエンドの終了時には `stop_managed_servers_on_shutdown()` が実行され、管理下の稼働中サーバーへ停止コマンドを送ってワールド保存・ソケット解放・DB 状態の `stopped` 更新を自動的に行います。計画メンテナンス時は事前に Web UI からサーバーを停止しておくことを推奨します。

### アップデート・緊急ロールバック方法

| 環境 / 方式 | アップデート手順 | ロールバック / 復旧方法 | 詳細ガイド |
|---|---|---|---|
| **ネイティブ環境（オンライン更新）** | 管理画面 `/admin/update` から実行（`.sha256` / `SHA256SUMS.txt` 検証後、`start-*-prod` や `systemd` 下で終了コード `42` により自動再起動） | `/admin/update` から前世代を選択するか CLI ロールバックを実行 | [更新とロールバック](docs/ja/updating-and-rollback.md)<br>`updating-and-rollback.md` |
| **ネイティブ環境（手動 ZIP 更新）** | `SectorTail-v<version>.zip` と `.sha256` を入手・照合後、`/admin/update` からアップロード | `bash rollback.sh`（Linux/Termux）または `rollback.bat`（Windows） | [更新とロールバック](docs/ja/updating-and-rollback.md)<br>`updating-and-rollback.md` |
| **Docker Compose** | ローカルビルド: `git pull && docker compose up -d --build`（独自レジストリ: `docker compose pull && docker compose up -d`） | 前バージョンの Git タグ／イメージに戻して `up -d --build`（または `up -d`） | [デプロイガイド](docs/ja/deployment.md)<br>`deployment.md` |

計画メンテナンス時の手順、サービス登録解除、OS・媒体別アンインストール手順、`git pull` による手動更新、`rollback.sh` / `rollback.bat` の全オプション（`--list`, `--no-db`, `--backup-id`）、およびホスト操作による管理者緊急回復（`recover-admin.sh` / `recover-admin.bat`）は [導入・初回セットアップ](docs/ja/getting-started.md#6-停止再起動アップデート方法)、[運用・保守ガイド](docs/ja/operations.md)、[更新とロールバック](docs/ja/updating-and-rollback.md)、[アンインストール手順ガイド](docs/ja/uninstalling.md)、および [管理者緊急回復ガイド](docs/ja/admin-recovery.md) をご覧ください。

---

## 基本的な使い方

1. **初回ログインとパスワード更新**: `data/initial_admin_password.txt` のパスワードで `admin` ログインし、`/security` の案内に従って新パスワードを設定（任意で TOTP MFA とリカバリーコードを登録）します。
2. **サーバーの新規作成またはインポート**: **Create Server** ウィザード（16 種別・Java 選択・EULA 同意）から構築するか、`archive` / `folder` / `directory` / `orphan` の 4 モードで既存サーバーを取り込みます。
3. **コンソール・ファイル・プレイヤー・Mod 管理**: ライブコンソール操作、`server.properties` 編集、安全境界付きファイル操作・アーカイブ圧縮展開、ワールド初期化／ZIP 転送、プレイヤー権限／インベントリ確認、Modrinth / CurseForge 導入を行います。
4. **バックアップ・自動化・通知の設定**: `BackupProfile` で最大 10 種の保存先と暗号化を設定し、`AutomationProfile` による自動実行、メトリクス異常検知アラート、Discord / SMTP 通知を連携します。
5. **安全更新とオフラインロールバック**: ネイティブ運用では `.sha256` 検証付きオンライン更新（`/admin/update`）や `rollback.sh` / `rollback.bat` による復旧を、Docker 環境ではイメージ再ビルドによる更新を実施します。

---

## ドキュメント案内

全正式ドキュメントの最新一覧とステータスは [`docs/ja/index.md`](docs/ja/index.md)（[English](docs/en/index.md)）をご参照ください:

| 対象読者 / ロール | 推奨閲覧ルート |
|---|---|
| **利用者 (End Users)** | [ドキュメント総合案内](docs/ja/index.md) -> [導入・初回セットアップ](docs/ja/getting-started.md) -> [ユーザーガイド](docs/ja/user-guide.md) -> [インポートとバックアップ](docs/ja/import-and-backup.md) -> [自動化と監視](docs/ja/automation-and-monitoring.md) -> [更新とロールバック](docs/ja/updating-and-rollback.md) |
| **構築・初期設定担当者** | [導入・初回セットアップ](docs/ja/getting-started.md) -> [環境変数と設定リファレンス](docs/ja/configuration.md) -> [デプロイガイド](docs/ja/deployment.md) -> [更新とロールバック](docs/ja/updating-and-rollback.md) -> [アンインストール手順](docs/ja/uninstalling.md) -> [`.env.example`](.env.example) |
| **運用・保守担当者** | [デプロイガイド](docs/ja/deployment.md) -> [運用・ログ・SFTP・DB保守](docs/ja/operations.md) -> [更新とロールバック](docs/ja/updating-and-rollback.md) -> [アンインストール手順](docs/ja/uninstalling.md) -> [管理者緊急回復](docs/ja/admin-recovery.md) -> [セキュリティ設計モデル](docs/ja/security-model.md) -> [トラブルシューティング・FAQ](docs/ja/troubleshooting-and-faq.md) |
| **開発者 (Developers)** | [システムアーキテクチャ](docs/ja/architecture.md) -> [開発ガイド](docs/ja/development.md) -> [API・WebSocket 仕様](docs/ja/api-and-websocket.md) -> [データベース設計](docs/ja/database.md) -> [UI デザインガイドライン](DESIGN.ja.md) -> [テストとライセンス](docs/ja/testing-and-licensing.md) |
| **AI コーディングエージェント** | [AGENTS.ja.md](AGENTS.ja.md) ([English](AGENTS.md)) -> [backend/AGENTS.ja.md](backend/AGENTS.ja.md) / [frontend/AGENTS.ja.md](frontend/AGENTS.ja.md) -> [用語集](docs/ja/glossary.md) |
| **貢献者・リリース担当者** | [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) -> [CODE_OF_CONDUCT.ja.md](CODE_OF_CONDUCT.ja.md) -> [SECURITY.ja.md](SECURITY.ja.md) -> [リリース作業ガイド](docs/ja/release-guide.md) -> [リリースチェックリスト (v0.0.16)](docs/release/v0.0.16/RELEASE_CHECKLIST.ja.md) / [最終リリース監査 (v0.0.16)](docs/release/v0.0.16/FINAL_RELEASE_AUDIT.ja.md) -> [ドキュメント総合案内](docs/ja/index.md) -> [CHANGELOG.ja.md](CHANGELOG.ja.md) |

---

## 開発・コントリビューション

ローカル開発スクリプト（`start-ubuntu-dev.sh`, `start-windows-dev.bat`, `start-termux-dev.sh`）に加え、pytest・Vitest・Playwright および 7 種の静的監査スクリプトによる継続的検証を提供しています:

```bash
ruff check backend scripts && .venv/bin/python -m pytest -W default backend/tests
python3 scripts/check_docs_sync.py --strict --require-full-tree && python3 scripts/check_i18n.py
(cd frontend && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js)
```

[GitHub Issues](https://github.com/sectorsky/SectorTail/issues) でのバグ報告・UX 提案・設計議論を歓迎します。著作権一元管理とクリーンルーム実装方針に基づき、外部からのコード Pull Request は直接マージを行わない運用となっています。詳細は [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md)、[CODE_OF_CONDUCT.ja.md](CODE_OF_CONDUCT.ja.md)、[開発ガイド](docs/ja/development.md)、および [テストとライセンス](docs/ja/testing-and-licensing.md) をご覧ください。

---

## コミュニティ・Issue について

作者（**SectorSky**）は日本人であり、普段は日本語でやり取りしています。また、**GitHub の運用についてはまだ初心者**です。

- **不具合報告・機能提案などの Issue は、言語を問わず大歓迎です！** バグの報告、気づいた挙動の共有、新機能や使い勝手の改善提案など、お気軽に [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) へお寄せください。
- **対応言語と返信について**: 日本語以外の言語で投稿された Issue も翻訳ツールを使って内容を確認し、できる限り投稿いただいた言語または英語で精一杯返信します。日本語以外の返信は翻訳ツールを活用するため、表現が少し不自然になる場合がありますのであらかじめご了承ください。
- **GitHub 運用についてのお願い**: GitHub の操作やラベル管理・リポジトリ運用にまだ不慣れな点があるため、手続きや進行にぎこちない場面があるかもしれませんが、温かく見守っていただけると嬉しいです。
- **コントリビュート・セキュリティ報告**: Pull Request に関する方針は [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md) をご覧ください。セキュリティ脆弱性は公開 Issue には投稿せず、[SECURITY.ja.md](SECURITY.ja.md) に従って非公開でご報告ください。

---

## 貢献者・支援者への謝辞

SectorTail の改善と継続的な開発を支えてくださる皆さまへの感謝を込めて、アプリ内の **貢献者・支援者ページ**（`/contributors`、外出しデータ: [`data/contributors.json`](data/contributors.json)）および関連ドキュメントにお名前を明記します。

- **GitHub Sponsors**: 継続的な開発へのご支援は [GitHub Sponsors（`https://github.com/sponsors/sectorsky`）](https://github.com/sponsors/sectorsky) またはアプリ内の **支援・寄付ページ**（`/support`、外出しデータ: [`data/support.json`](data/support.json)）から行えます。
- **採用された Issue の投稿者**: [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) にてお寄せいただき、採用された不具合報告・機能提案・UX 改善案の投稿者のお名前を掲載します。
- **ご寄付・ご支援をいただいた方**: プロジェクトへご寄付・ご支援をいただいた方のお名前も掲載します。
- **表記方法と匿名・非掲載希望（オプトアウト）**: 掲載は GitHub ユーザー名またはご希望の表示名で行います。匿名でのご協力や非掲載を希望される場合（および掲載後の削除依頼）は、事前・事後を問わずお申し出いただければ速やかに対応します。

---

## セキュリティ報告

**セキュリティ上の脆弱性を公開の Issues・Discussions・Pull Requests に投稿しないでください。**  
脆弱性の報告は GitHub リポジトリ画面の **Security -> Advisories -> Report a vulnerability** より非公開で行ってください。手順および防御境界の詳細は [SECURITY.ja.md](SECURITY.ja.md)（[English](SECURITY.md)）と [セキュリティ設計モデル](docs/ja/security-model.md) に記載しています。

---

## ライセンス・著作権

- **ライセンス**: SectorTail は **GNU General Public License v3.0 以降 (`GPL-3.0-or-later`)** のもとで公開されています。[LICENSE](LICENSE)、[NOTICE](NOTICE)、[`data/license/node-licenses.json`](data/license/node-licenses.json)、および [`data/license/python-licenses.json`](data/license/python-licenses.json) をご確認ください。
- **キャラクター画像**: [`frontend/public/images/cast/`](frontend/public/images/cast/) の画像は GPL の対象外です。SectorTail を改変せずに使う範囲で利用できます。詳細は[利用条件](frontend/public/images/cast/LICENSE.ja.md)を参照してください。
- **著作権表記**: Copyright © 2026 SectorSky.

> [!IMPORTANT]
> **非公式ツールに関する免責事項 (Official Minecraft Disclaimer)**
> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.**
> （本ツールは Minecraft の公式製品ではなく、Mojang AB および Microsoft Corporation の承認・関連付けは一切ありません。）
>
> **第三者商標について**: Minecraft は Mojang Synergies AB / Microsoft Corporation の商標です。Java および OpenJDK は Oracle およびその関連会社の商標です。Forge、NeoForge、Fabric、Paper、Purpur、Folia、Velocity、BungeeCord、WaterdogPE、ViaProxy、Geyser、Youer、Modrinth、CurseForge、Discord、Docker、Linux、Ubuntu、Windows、Android はそれぞれの権利者の商標または登録商標です。

---

## FAQ・サポート情報

- **初回管理者パスワードはどこで確認できますか?** `data/initial_admin_password.txt`（および初回起動時の標準出力）を確認してください。`/security` で新しいパスワードに変更すると、同ファイルは自動削除されます。
- **コンソールやリアルタイム更新が「ポーリングモード」に切り替わるのはなぜですか?** ポート `3000` 経由（または HTTPS リバースプロキシ配下）で `/api/console/{server_id}/ws` や `/api/events/ws` への `Upgrade` / `Connection` WebSocket ヘッダ転送が有効でない場合、画面は自動的に HTTP ポーリングへフォールバックします。[デプロイガイド](docs/ja/deployment.md) の Nginx / Caddy 設定例をご参照ください。
- **ローカルバックアップ先の追加ディレクトリがエラーで拒否されます。** パストラバーサル防止のため、`BACKUP_DIR` 以外のローカルパスを使う場合は `.env` の `BACKUP_ALLOWED_LOCAL_ROOTS` に明示指定する必要があります。
- **`SECRET_KEY` を変更するとどうなりますか?** `SECRET_KEY` をローテーションすると既存の全 JWT セッションが失効し、暗号化保存済みのバックアップ用 OAuth 資格情報・Discord Bot/Webhook 設定・RCON パスワード・SMTP パスワード・バックアップ暗号化パスワード・TOTP シークレットが復号できなくなるため、再設定手順を含め [運用・ログ・SFTP・DB保守](docs/ja/operations.md) に従って計画的に実施してください。

その他の事例・解決策は [トラブルシューティング・FAQ](docs/ja/troubleshooting-and-faq.md) および [GitHub Issues](https://github.com/sectorsky/SectorTail/issues) をご確認ください。
