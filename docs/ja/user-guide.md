# SectorTail ユーザーガイド (`docs/ja/user-guide.md`)

> **Language / 言語**: [English](../en/user-guide.md) | **日本語**

本ガイドでは、**16 種類の対応 Minecraft サーバー種別** をはじめ、リアルタイムコンソール、ファイル・Mod/プラグイン・プレイヤー・ワールド管理、テーマ切替、PWA 利用までの日常操作を解説します。

---

## 1. 画面の見方と対応 16 サーバー種別

### 画面の見方

行き先は、どの端末でも次の 5 つです。PC では左側、スマホでは画面の下に並びます。

| 行き先 | できること |
|---|---|
| **ホーム** (`/dashboard`) | サーバーの状態と、対応が必要なことを確認します |
| **サーバー** (`/servers`) | サーバーを追加・取り込み・起動・停止します |
| **お知らせ** (`/notifications`) | 届いた通知、トラブルの記録、通知ルールをタブで切り替えます |
| **分析** (`/analytics`) | 参加人数や負荷の移り変わりを見ます |
| **設定** (`/settings`) | 自分の設定、全サーバー共通、ユーザーと権限、システム、記録とログを色分けしてまとめた入口です。権限のある項目だけを表示します |

- サーバーを開くと、名前・状態・起動と停止のボタンが上部に固定されます。その下のタブで、コンソール・プレイヤー・バックアップなどへ直接移動できます。スマホでは、現在の画面名のボタンを押すと一覧が開きます。再起動や強制停止は「…」の中にあります。
- サーバー一覧の「…」から、**検索・絞り込み**（名前・状態・カテゴリ・タグ）と **まとめて操作**（複数サーバーの起動・停止・再起動）を開けます。
- 多くの人が変更しない項目は「くわしい設定」に折りたたまれています。閉じていても、中にある項目の名前は表示されます。設定画面の **くわしい設定をいつも開く** をオンにすると、すべての端末で最初から開いた状態になります。
- **Ctrl+K**（Mac は ⌘K）で、画面名やサーバー名から直接移動できます。`v0.0.11` までの画面名でも検索できます。

| `v0.0.11` までの名前 | 現在の名前 |
|---|---|
| ダッシュボード | ホーム |
| サーバー管理 | サーバー |
| 分析・メトリクス | 分析 |
| アラート設定 | お知らせ → 通知ルール |
| インシデント履歴 | お知らせ → トラブルの記録 |
| アクセス制御 (RBAC) | 設定 → ユーザーと権限 |
| ファイル管理 | サーバー → 「…」→ ファイル管理 |

### サーバーの種別と準備

**ホーム**（`/dashboard`）および **サーバー一覧**（`/servers`）から、保有権限に応じたサーバー作成・起動・停止・強制停止・再起動・複製・タグ分類・削除を実行できます。

| カテゴリ | サーバー種別識別子 | 補足 |
|---|---|---|
| **Official** | `vanilla`, `bedrock` | Mojang 公式 Java 版および Bedrock Dedicated Server（Bedrock は Android Termux 非対応） |
| **Mod** | `forge`, `neoforge`, `fabric` | インストーラ自動実行＋Modrinth / CurseForge からの Mod・データパック取得・更新に対応 |
| **Plugin** | `paper`, `purpur`, `folia` | 高性能 Bukkit/Paper/Folia サーバー群（`plugins/` 振り分け＋Hangar / SpigotMC カタログ対応） |
| **Proxy** | `velocity`, `bungeecord`, `waterdogpe`, `viaproxy` | Java / Bedrock 向けネットワークプロキシ（ワールド非保持のためワールド初期化機能は無効化） |
| **Crossplay** | `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast` | スタンドアロン Geyser ブリッジおよび Bedrock / Xbox 接続補助サーバー |
| **Hybrid** | `youer` | Forge + Paper 互換ハイブリッドランタイム |

- **Minecraft EULA 同意**: モジャン（Mojang）EULA の同意が必要な Java Edition サーバーでは、初回起動前に確認プロンプトを表示し、ユーザー承認後に `eula.txt` へ反映します。
- **耐障害サーバーダウンロード・キャンセル・再試行・通知整理**: 全 16 サーバー種別の取得処理は HTTP/2 優先・IPv4/HTTP/1.1 フォールバックおよび設定可能な接続／無進捗／全体タイムアウト（`SERVER_DOWNLOAD_*`）を備えています。ダウンロード中はお知らせおよびサーバーカードの双方から即座にキャンセルでき、未完了のサーバーカード上にはワンクリック **ダウンロードを再試行** ボタンが表示されます（失敗通知カードでも詳細展開なしで即 **再試行** 可能）。再試行時は残存 `.part` 一時ファイルを安全掃除しつつ過去の失敗通知を自動整理し、再起動を跨いで残存した `server` / `backup` / `restore` 通知も起動時に `failed` へ修復されます。ホームの「ステータス＆要確認」の失敗通知は **確認済み**（既読化）または再試行で即座に解消でき、終了済み通知は管理者または自分宛て通知の所有者がお知らせから個別削除・一括クリアできます。
- **Java ランタイム管理 (`/admin/java`・サーバー設定)**: 導入済み Java の検出、対象 Minecraft バージョンに必要な Java メジャーバージョンの判定、および対応 OS での `JAVA_DIR`（`java_runtimes/`）配下への Eclipse Adoptium ランタイム取得に対応します（Termux はシステム `pkg` OpenJDK を利用）。

---

## 2. リアルタイムコンソール・コマンド・共有イベント更新

`/servers/[id]/console` および `/servers/[id]/logs` からインスタンスのリアルタイム入出力を操作します:

- **ワンタイムチケット認証 WebSocket**: ブラウザは `POST /api/console/{server_id}/ws-ticket` で短命チケットを取得した上で、既定では同一オリジン（`NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` 設定時は直結ポート `11443` 等）の `WS /api/console/{server_id}/ws?ticket=...` に接続します。
- **共有リアルタイムイベントバス (`/api/events/ws`)**: 認証済み画面ではホーム・通知ベル・タスク進捗・アラートインシデント・サーバー/ホスト指標が 1 本の共有 WebSocket 接続（`POST /api/events/ws-ticket` -> `WS /api/events/ws?ticket=...`）を購読し、過剰なソケット増殖なしに即時反映を行います。
- **HTTP ポーリング自動フォールバック**: ネットワーク構成やプロキシ設定により WebSocket アップグレード（`Upgrade` ヘッダー）や接続が遮断された環境でも、コンソールおよび共有イベントバスの双方が自動的に HTTP ポーリングへ切り替わり操作性を維持します。
- **停止時ログ表示**: 停止中の Java サーバーでは `latest.log` 末尾を表示し、Bedrock ではリアルタイム専用動作である旨を明示します。
- **クラッシュの確認**: サーバーがクラッシュすると、サーバー画面に推定原因、関与が疑われる Mod / プラグイン、対処方法を表示します。ログ画面でも、選択したクラッシュレポートの解析結果を確認できます。クラッシュを繰り返すサーバーは自動での起動を止めます（詳細は [オートメーションと監視](automation-and-monitoring.md) を参照）。
- **インスタンス別ログ分離**: 各サーバーの出力は `logs/instances/<server_id>.log` に分離保存され、管理システムのシステムログには混入しません。

---

## 3. サーバー設定・外部公開・ワールド・ファイル管理

`/servers/[id]/settings`、`/admin/network`、および `/servers/[id]/files` で以下の操作が可能です:

- **`server.properties`・起動パラメータ**: ポート、難易度、MOTD（Minecraft カラープレビュー・上書き確認付きスターターテンプレート付）、よく使う `server.properties` キーチップ、メモリ上限（`-Xms`/`-Xmx`）、ランタイム GC プリセット（`proxy_lightweight` 含む）、検証済み JVM 引数、保持日数ピル、クラッシュ時自動再起動を設定します。
- **Discord カスタマイズ・テンプレート・Bot 資格情報連携・運用ヒント (`/servers/[id]/settings` 連携タブ, サーバー新規作成モーダル, `/admin/automation`, `/alerts`, `/admin/java`, `/admin/security`, `/admin/network`, バックアップ)**: サーバー別 Discord Bot は管理対象の **Bot 資格情報セット** 参照（`default_channel_id` フォールバック・使用中バッジ・削除保護・未作成時のパネル展開導線付き。新規作成時はグローバル Bot セットのみ選択可）と従来の個別トークン直接入力を切り替えられます。各入力欄（`embed_fields` や Discord→MC 形式含む）横の **`+ 変数`** ボタン（PC ポップオーバー／スマホ ボトムシート、キーワード検索・日英説明／サンプル表示・URL 欄の自動優先絞り込み対応）、上書き確認付きテンプレートライブラリ（組み込み／カスタム）、およびレスポンシブ単一パスライブプレビュー（PC は 2 カラム追従、スマホは編集／プレビュータブ切替、オートメーション内は全画面プレビュー対応）を使って、双方向チャット中継（`plain` / `embed` / `webhook_persona`・2D/3D アバター・Discord→MC 書式／色／Bedrock `tellraw|say`）およびイベント別通知を編集できます。オートメーションでも全幅折りたたみタスクカード（1 行要約・一括開閉）・2 カラム整理・一覧カードのタスク要約チップを提供します。あわせてオートメーション・アラート・セキュリティ（WebAuthn / SSO）・ネットワーク（トンネル / UPnP）・バックアップ（WebDAV / S3 / FTP-SFTP / パス / フック）・ログ管理・Java LTS 早見表（`/admin/java`）の各画面でインラインツールチップと 1 クリックプリセットを利用できます。
- **外部公開・トンネリング (`/servers/[id]/settings`・`/admin/network`)**: サーバーごとの **UPnP / NAT-PMP / PCP** 自動ポートマッピング（リース自動更新・ゲートウェイ／CGNAT 診断付）、および SHA-256 検証済み公式バイナリを `data/tunnels/bin/` へ導入して管理する 3 方式トンネル（`playit.gg`・Cloudflare `cloudflared`・FRP `frpc`、操作は `X-Reauth-Token` 必須）を構成できます。
- **ファイルマネージャー**: 一覧閲覧、UTF-8 テキスト編集、アップロード、移動/改名/コピー/削除、`.zip` / `.tar.gz` 圧縮および `.zip` / `.tar.gz` / `.tgz` / `.7z` / `.rar` 展開（ZipSlip・Symlink・展開容量攻撃を遮断）、単体ファイルの短命ワンタイムチケット経由ダウンロード（`POST /api/files/{server_id}/download-ticket`）および `POST /api/files/{server_id}/batch-download` 直接ストリーミングに対応します。すべてのパスは `resolve_within` によりサーバー配下に隔離されます。
- **サーバー間ファイル転送**: `/files` 画面（`/api/transfer/...`）から管理中の別サーバーへワールドや設定、JAR を直接コピー・移動できます。
- **ワールド・ディメンション操作**: 停止状態のサーバーにおいてディメンションリセット（エディションに応じた Overworld / Nether / End）やワールド ZIP のインポート／エクスポートを行えます。リセットは同じシード値で地形だけを作り直し、事前のバックアップから復元できます。
- **自動ワールドリセット**: 毎月・毎週などの周期で、予定時刻または次の起動直前にワールドをリセットできます。ワールド管理画面から設定し、予約の確認と取り消しもできます。詳細は [自動化ガイド](automation-and-monitoring.md#自動ワールドリセットworld_reset) を参照してください。

---

## 4. プレイヤー・3D アイテム描画・Mod / プラグイン・データパック

- **既存データ保持バージョン／サーバーコア更新 (`/servers/[id]/settings`)**: 停止中のサーバーに対して安全なインプレース更新を実行できます。Bedrock Dedicated Server では Mojang 公式 API から取得した**安定版**／**プレビュー版**の自動選択または**手動 URL 指定**に対応し、既存の `server.properties`・`allowlist.json`・`permissions.json` を保護しつつ実行バイナリを `.bak` へ退避します（ダウンロード URL プレビューが正常解決するまで実行ボタンは無効化されます）。すでに選択中・最新バージョンが導入済みの場合はその旨の案内バナーを表示し、設定ファイルを保持したまま上書き修復できる**再インストール（修復）**ボタンへ切り替わります。
- **プレイヤー管理 (`/servers/[id]/players`)**: オンライン一覧確認、Kick、ホワイトリスト／Allowlist、OP 権限、BAN/解除を管理します。自動更新はコンソールログを汚さない共有キャッシュ（Ping＋入退室ログ）を参照し、手動の**更新**ボタン押下時のみ対応ゲームサーバーに対してライブ `list` 同期を行います。停止中の設定変更も JSON ファイルへ原子的に反映されます。
- **3D アイテム・インベントリ描画**: 対応するプレイヤー詳細画面では `/api/assets` およびプレイヤーアイコン API 経由でブロック／アイテムを 3D 描画します。
- **Mod・プラグイン・Modpack (`/servers/[id]/mods`)**: **Modrinth**、**CurseForge**（`CURSEFORGE_API_KEY` 設定時）、**Hangar**（PaperMC / Velocity / Waterfall プラグイン）、および **SpigotMC**（Spiget リソース）を検索し、種別に応じた `mods/` または `plugins/` へ自動配置、SSRF 許可リスト・容量上限・ZipSlip/Symlink・起動スクリプト保護を適用した Modpack 導入、および更新チェック・適用（Modrinth 更新照合時は SHA-1 ハッシュ照合）を行えます。
- **専用データパック管理 (`/servers/[id]/mods` -> データパックタブ)**: `<world_dir>/datapacks/` 配下を対象に、`pack.mcmeta` メタ情報・対応フォーマット表示、`.zip` アップロード、Modrinth からのデータパック検索・導入、`.disabled` 切替・削除、および稼働中サーバーへの確認モーダル付きオンライン `/reload` 適用を提供します。

---

## 5. 個人セキュリティ・Passkeys・SSO・外観テーマ・PWA / 多言語

- **個人セキュリティ (`/security`)・管理者ポリシー (`/admin/security`)**: パスワード変更に加え、**Passkeys / WebAuthn** 登録によるパスワードレスログイン・MFA 検証・再認証、外部 **OIDC / OAuth2 SSO** アカウント紐付け（管理者は `/admin/security` で OIDC Discovery・PKCE S256 付きプロバイダを登録可能、バックアップ用 OAuth 資格情報とは完全分離）、TOTP 認証アプリを用いた MFA 設定（`otpauth://`）、リカバリーコードの確認・再発行、アクティブセッション確認・失効を実行できます。
- **ライト／ダークテーマ**: ヘッダーのトグルで「白昼の夢（Light）」と「トワイライト（Dark）」を即時切替でき、OS の `prefers-reduced-motion` 設定も尊重します。
- **PWA（Progressive Web App）導入**: `localhost` または HTTPS 配信環境でブラウザからアプリとしてホーム画面・デスクトップに追加できます（`@serwist/next` ＋ `~offline` フォールバック対応）。
- **日英切り替えとカスタム言語保護**: 個人設定またはシステム全体設定から `en_US` と `ja_JP` を即座に切り替え可能で、`data/lang/*.json` にユーザーが独自配置した追加言語ファイルはシステム更新時も保護されます。

---

<a id="既知の制約とロードマップ"></a>
## 6. 既知の制約とロードマップ

**SectorTail v0.0.11** における環境・運用上の主な制約は以下のとおりです:

- **Passkeys / WebAuthn の実行要件**: ブラウザ標準の WebAuthn API は HTTPS（または `localhost` / `127.0.0.1`）でのみ動作します。リバースプロキシ配下で公開する場合は `WEBAUTHN_RP_ID` と `WEBAUTHN_ORIGINS`（または `/admin/security`）を公開ドメインと一致させてください。
- **UPnP / NAT-PMP / PCP のネットワーク要件**: ルーター側で UPnP IGD または NAT-PMP/PCP が有効であり CGNAT や二重ルーター配下でない環境が必要です（Docker コンテナから SSDP マルチキャスト探索を行う場合は `--network host` が必要）。利用できない環境では `/admin/network` の内蔵 **トンネリング**（`playit.gg`・`cloudflared`・`frpc`）をご利用ください。
- **CurseForge API キー**: CurseForge 検索・導入には任意の `CURSEFORGE_API_KEY` 設定が必要です（Modrinth・Hangar・SpigotMC はキー不要で利用できます）。
- **Android Termux（実験的対応）の制限**: Mojang Bedrock Dedicated Server および Eclipse Adoptium 自動取得は非対応であり（`pkg` OpenJDK を使用）、Android SELinux 制約により一部プロセス CPU 指標が制限されます。
- **未強制の予約済み環境変数**: `IMPORT_MAX_SESSIONS` および `IMPORT_UPLOAD_RATE_LIMIT_BYTES` は設定値検証のみ実施され、`v0.0.11` では同時実行数・帯域のハード制限は適用されません。
