# SectorTail ユーザーガイド (`docs/ja/user-guide.md`)

> **Language / 言語**: [English](../en/user-guide.md) | **日本語**

本ガイドでは、**16 種類の対応 Minecraft サーバー種別** をはじめ、リアルタイムコンソール、ファイル・Mod/プラグイン・プレイヤー・ワールド管理、テーマ切替、PWA 利用までの日常操作を解説します。

---

## 1. ダッシュボードと対応 16 サーバー種別

**ダッシュボード**（`/dashboard`）および **サーバー一覧**（`/servers`）から、保有権限に応じたサーバー作成・起動・停止・強制停止・再起動・複製・タグ分類・削除を実行できます。

| カテゴリ | サーバー種別識別子 | 補足 |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | Mojang 公式 Java 版および Bedrock Dedicated Server（Bedrock は Android Termux 非対応） |
| **Mod** | `forge`, `neoforge`, `fabric` | インストーラ自動実行＋Modrinth / CurseForge からの Mod 検索・更新に対応 |
| **Plugin** | `paper`, `purpur`, `folia` | 高性能 Bukkit/Paper/Folia サーバー群（`plugins/` フォルダへ自動振り分け） |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Java / Bedrock 向けネットワークプロキシ（ワールド非保持のためワールド初期化機能は無効化） |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | スタンドアロン Geyser ブリッジおよび Bedrock / Xbox 接続補助サーバー |
| **Hybrid** | `youer` | Forge + Paper 互換ハイブリッドランタイム |

- **Minecraft EULA 同意**: モジャン（Mojang）EULA の同意が必要な Java Edition サーバーでは、初回起動前に確認プロンプトを表示し、ユーザー承認後に `eula.txt` へ反映します。
- **Java ランタイム管理 (`/admin/java`・サーバー設定)**: 導入済み Java の検出、対象 Minecraft バージョンに必要な Java メジャーバージョンの判定、および対応 OS での `JAVA_DIR`（`java_runtimes/`）配下への Eclipse Adoptium ランタイム取得に対応します（Termux はシステム `pkg` OpenJDK を利用）。

---

## 2. リアルタイムコンソール・コマンド・ログ表示

`/servers/[id]/console` および `/servers/[id]/logs` からインスタンスのリアルタイム入出力を操作します:

- **ワンタイムチケット認証 WebSocket**: ブラウザは `POST /api/console/{server_id}/ws-ticket` で短命チケットを取得した上で、既定では同一オリジン（`NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` 設定時は直結ポート `11443` 等）の `WS /api/console/{server_id}/ws?ticket=...` に接続します。
- **HTTP ポーリング自動フォールバック**: ネットワーク構成やプロキシ設定により WebSocket アップグレード（`Upgrade` ヘッダー）や接続が遮断された環境でも、画面は自動的に HTTP ログポーリングへ切り替わり操作性を維持します。
- **停止時ログ表示**: 停止中の Java サーバーでは `latest.log` 末尾を表示し、Bedrock ではリアルタイム専用動作である旨を明示します。
- **インスタンス別ログ分離**: 各サーバーの出力は `logs/instances/<server_id>.log` に分離保存され、管理システムのシステムログには混入しません。

---

## 3. サーバー設定・ワールド管理・ファイルマネージャー

`/servers/[id]/settings` および `/servers/[id]/files` で以下の操作が可能です:

- **`server.properties`・起動パラメータ**: ポート、難易度、MOTD（Minecraft カラープレビュー付）、メモリ上限（`-Xms`/`-Xmx`）、検証済み JVM 引数、クラッシュ時自動再起動を設定します。
- **ファイルマネージャー**: 一覧閲覧、UTF-8 テキスト編集、アップロード、移動/改名/コピー/削除、`.zip` / `.tar.gz` 圧縮および `.zip` / `.tar.gz` / `.tgz` / `.7z` / `.rar` 展開（ZipSlip・Symlink・展開容量攻撃を遮断）、単体ファイルの短命ワンタイムチケット経由ダウンロード（`POST /api/files/{server_id}/download-ticket`）および `POST /api/files/{server_id}/batch-download` 直接ストリーミングに対応します。すべてのパスは `resolve_within` によりサーバー配下に隔離されます。
- **サーバー間ファイル転送**: `/files` 画面（`/api/transfer/...`）から管理中の別サーバーへワールドや設定、JAR を直接コピー・移動できます。
- **ワールド・ディメンション操作**: 停止状態のサーバーにおいてディメンションリセット（エディションに応じた Overworld / Nether / End）やワールド ZIP のインポート／エクスポートを行えます。

---

## 4. プレイヤー・3D アイテム描画・Mod / プラグイン

- **プレイヤー管理 (`/servers/[id]/players`)**: オンライン一覧確認、Kick、ホワイトリスト／Allowlist、OP 権限、BAN/解除を管理します。停止中の設定変更も JSON ファイルへ原子的に反映されます。
- **3D アイテム・インベントリ描画**: 対応するプレイヤー詳細画面では `/api/assets` およびプレイヤーアイコン API 経由でブロック／アイテムを 3D 描画します。
- **Mod・プラグイン・Modpack (`/servers/[id]/mods`)**: **Modrinth** および **CurseForge**（`CURSEFORGE_API_KEY` 設定時）を検索し、種別に応じた `mods/` または `plugins/` へ自動配置、SSRF 許可リスト・容量上限・ZipSlip/Symlink・起動スクリプト保護を適用した Modpack 導入、および更新チェック・適用（Modrinth 更新照合時は SHA-1 ハッシュ照合）を行えます。

---

## 5. 個人セキュリティ・外観テーマ・PWA / 多言語

- **個人セキュリティ (`/security`)**: パスワード変更、TOTP 認証アプリを用いた MFA 設定（`otpauth://`）、リカバリーコードの確認・再発行、および自身のアクティブセッション確認・失効を実行できます。
- **ライト／ダークテーマ**: ヘッダーのトグルで「白昼の夢（Light）」と「トワイライト（Dark）」を即時切替でき、OS の `prefers-reduced-motion` 設定も尊重します。
- **PWA（Progressive Web App）導入**: `localhost` または HTTPS 配信環境でブラウザからアプリとしてホーム画面・デスクトップに追加できます（`@serwist/next` ＋ `~offline` フォールバック対応）。
- **日英切り替えとカスタム言語保護**: 個人設定またはシステム全体設定から `en_US` と `ja_JP` を即座に切り替え可能で、`data/lang/*.json` にユーザーが独自配置した追加言語ファイルはシステム更新時も保護されます。

---

<a id="既知の制約とロードマップ"></a>
## 6. 既知の制約とロードマップ

以下の機能は **SectorTail v0.0.1 には含まれておらず**、今後のバージョンでの拡張検討対象です:

- **Passkeys / WebAuthn 認証**（v0.0.1 はパスワード ＋ TOTP MFA ＋ リカバリーコードに対応）
- **ユーザーログイン用 OAuth / OIDC SSO**（v0.0.1 の OAuth 連携は Google Drive・OneDrive・Dropbox バックアップ保存先認証専用）
- **自動 UPnP / NAT-PMP ポート開放・トンネリング機能**（ルーター開放やリバースプロキシを手動構成してください）
- **Hangar および SpigotMC カタログ連携**（v0.0.1 は Modrinth と CurseForge に対応）
- **専用データパック管理 UI**（現在はファイルマネージャー経由で `world/datapacks/` を直接管理してください）
- **コンソール以外のリアルタイム WebSocket 通知チャネル**（ダッシュボード・通知・指標はポーリングおよびリアクティブ再取得で更新されます）
