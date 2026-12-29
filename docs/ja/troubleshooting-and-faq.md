# トラブルシューティング・よくある質問 (`docs/ja/troubleshooting-and-faq.md`)

> **Language / 言語**: [English](../en/troubleshooting-and-faq.md) | **日本語**

本ページでは、起動エラー、リバースプロキシ、WebSocket 接続、認証 Cookie、Java ランタイム、バックアップ制限、および Windows / Termux 固有の代表的な疑問と解決策をまとめています。

---

## 1. 起動とヘルスゲートに関する問題

### 本番起動時に `SECRET_KEY` エラーで停止する
- **症状**: `CRITICAL SECURITY ERROR: Weak or default SECRET_KEY detected in production mode!` が出力されバックエンドが起動しない。
- **対処**: `.env` の `SECRET_KEY` を 32 文字以上かつ 8 種類以上の文字を含む強力なランダム文字列へ変更し（初回構築時であれば `python3 scripts/init_env.py` を利用可能）、`CORS_ORIGINS` にワイルドカード `*` が含まれていないことを確認してください。

### 初回管理者アカウントのパスワードが分からない
- **症状**: 初回ログイン画面で `admin` のパスワードが分からない。
- **対処**: 初回 DB 作成時に `DATA_DIR` 配下（既定: `data/initial_admin_password.txt`）へパーミッション `0600` で自動保存されたファイル、またはコンテナ起動ログ（`docker compose logs sectortail`）を確認してください。ログイン後 `/security` で新しいパスワードに変更すると同ファイルは自動削除されます。

### 「SectorTail につながりません」が画面を覆う

SectorTail が停止しているか、再起動中か、ネットワークがつながっていません。下の画面は、開いていたウィンドウや入力中の内容も含めてそのまま残り、つながるとすぐに戻ります。アップロードは自動で続きます。

### サーバーが自動で起動・再起動しない

クラッシュを繰り返すと、自動での起動・再起動が止まります。サーバー画面に表示される推定原因に対処してから、手動で起動してください。条件と解除方法は [オートメーションと監視](automation-and-monitoring.md) の「クラッシュ解析と自動起動の遮断」を参照してください。

---

## 2. リバースプロキシ・WebSocket・Cookie の問題

### コンソールやリアルタイム画面が「HTTP ポーリングモード」に切り替わる
- **原因**: `WS /api/console/{server_id}/ws?ticket=...` や `WS /api/events/ws?ticket=...` への WebSocket Upgrade がプロキシやファイアウォールで通っていない場合、または `NEXT_PUBLIC_WS_URL` / `NEXT_PUBLIC_API_URL` による直結指定先（`11443` 等）が遮断されている場合に発生します（未指定時は Next.js `/api/*` プロキシ経由の同一オリジン接続を既定とします）。
- **対処**: [デプロイガイド](deployment.md) の Nginx / Caddy 設定例に沿って `/api/(console/[^/]+|events)/ws` へ `Upgrade` / `Connection` ヘッダー付き転送を構成するか、直結構成を使う場合のみ信頼済み LAN 内で `11443/tcp` を許可してください。

### HTTPS リバースプロキシ配下でログインが維持されない / CSRF エラーが出る
- **原因**: 平文 HTTP の `localhost` で `COOKIE_SECURE_MODE=true` が設定されているか、プロキシ側が `X-Forwarded-Proto` を送っていない、または `.env` の `PROXY_TRUSTED_HOSTS` にプロキシ IP が含まれていません。
- **対処**: `.env` の `PROXY_TRUSTED_HOSTS` にプロキシ IP（例: `127.0.0.1,::1`）を指定し、`X-Forwarded-Proto` / `X-Forwarded-For` ヘッダー転送を有効化し、`COOKIE_SECURE_MODE=auto`（HTTPS なしローカル検証のみ `false`）および正確な `CORS_ORIGINS`（スキーム・ホスト・ポート一致）を設定してください。

---

## 3. Java ランタイム・バックアップ・OS 固有の挙動

### ローカルバックアップ先のディレクトリが拒否される
- **症状 / 原因**: パストラバーサル防止のため、`BACKUP_DIR` 以外のローカルディレクトリへの出力は既定で禁止されています。
- **対処**: 外部ストレージや追加マウント先を使う場合は `.env` の `BACKUP_ALLOWED_LOCAL_ROOTS` に許可ディレクトリを追加して再起動してください。

### バックアップが「失敗・ローカルに一時保管中」になる
- **症状 / 原因**: 「別の場所だけ」の設定で、どの保存先にも送れませんでした。最新の 1 回分は、ローカルに残しています。
- **対処**: バックアップ設定の「接続確認」で原因を取り除き、履歴の「送り直す」を押してください。不要なら「破棄」で消せます。

### 「復元が途中で止まっています」と表示され、起動できない
- **症状 / 原因**: 復元の途中で通信や SectorTail が止まり、新旧のファイルが混ざっているおそれがあります。
- **対処**: バックアップの画面で、もう一度復元してください。保存先に届かないなど、やり直せない場合だけ「このまま起動できるようにする」を使います。

### LAN 内 NAS 等へのリモートバックアップ接続が拒否される (`private network`)
- **対処**: ループバック（`127.0.0.0/8`, `::1`, `localhost`）、リンクローカル／クラウドメタデータ（`169.254.0.0/16`）、および CGNAT 帯域は SSRF 防止のため**常時遮断**されます。既定の `BACKUP_ALLOW_PRIVATE_NETWORK=false` では RFC1918/ULA プライベート LAN 帯も遮断されるため、信頼済み LAN 内 NAS や自前 S3/MinIO へ接続する場合のみ、「全体の設定」の「基本」で許可するか、`BACKUP_ALLOW_PRIVATE_NETWORK=true` を設定してください。

### 「ポートがほかのアプリで使われています」と表示され、起動できない
- **症状 / 原因**: サーバーのポートを、別のアプリや、終了しきっていないサーバーが使っています。停止したサーバーの接続だけが残っている場合は、このエラーにはならず、空くのを待ってから起動します。
- **対処**: システムログで `is still taken` を検索すると、ポートの番号、状態、使っているプロセスが分かります。プロセスの名前は、権限がないと表示されません。そのアプリを終了するか、サーバーのポートを変えてください。

### Windows 環境でのポート・ファイルロック注意
- Windows ファイアウォールで `3000/tcp`（直結バックエンド利用時は `11443/tcp`）を許可し、書込中ログファイルを排他ロックするテキストエディタで開かないでください。閲覧には `/api/admin/logs/tail`（管理画面ログビューア）または PowerShell `Get-Content -Wait` を推奨します。

### 予約したワールドリセットに失敗し、サーバーが起動しない
- **対処**: お知らせで原因を確認してください。空き容量の不足などを解消して再度起動するか、サーバー設定の「ワールド」タブで予約を取り消すと起動できます。
- **「ワールドを元の状態に戻せませんでした」と表示される場合**: サーバーフォルダの `.sectortail-world-reset` に退避したファイルがあります。削除せずに、ディスクの状態やファイルを使用中のプロセスを確認してから、もう一度起動してください。起動のたびに元へ戻す処理を再試行します。

### 大きな取り込みやアップロードが途中で止まる
- **通信が切れた・タブを閉じた**: 取り込みの画面、またはサーバーのファイル管理を開き、同じフォルダやファイルをもう一度選んでください。残りだけを送ります。
- **「〜を置き換えられませんでした」と表示される**: そのファイルを使っているソフトやサーバーを止めてから「もう一度試す」を押してください。送り先は、送る前の状態のままです。
- **「途中のプロキシが、送れる大きさを厳しく制限しています」と表示される**: リバースプロキシの上限を上げてください（Nginx は `client_max_body_size`。[デプロイガイド](deployment.md) の設定例は `1024M`）。
- **「保存先の空き容量が足りません」と表示される**: `servers` フォルダがあるドライブの空きを増やしてから、「続ける」を押してください。
- **とても時間がかかる**: SectorTail の端末へ直接コピーして登録する方法もあります。[インポートとバックアップ](import-and-backup.md) の「大きなフォルダを取り込む」を参照してください。

### Android Termux 環境の制約 (`Experimental`)
- Mojang Bedrock Dedicated Server と Adoptium からの Java 自動取得は Termux 非対応です（`pkg install openjdk-21` 等で導入）。Android カーネルおよび SELinux 制約により一部プロセス CPU 統計が取得制限される場合があり、webpack は `IS_TERMUX` 判定により自動的にメモリキャッシュで動作します。

---

## 4. よくある質問 (FAQ)

- **Swagger UI (`/api/docs`) が `404` になるのはなぜですか?** 本番モード（`APP_DEBUG=false`）では攻撃面縮小のため `/api/docs`, `/api/redoc`, `/openapi.json` を無効化しています。開発確認時のみ検証環境で `APP_DEBUG=true` を使用してください。
- **Docker 環境でシステム更新を実行すると HTTP `409` が返るのはなぜですか?** 不変コンテナ内でのファイル自己書き換えによる破損を防ぐため `SECTOR_TAIL_CONTAINER=1` が有効な環境ではアプリ内 ZIP 更新を抑止しています。同梱のローカルビルド構成（`docker-compose.yml`）は `git pull && docker compose up -d --build`（自前レジストリ利用時は `docker compose pull && docker compose up -d`）で更新してください。
- **手動更新後に起動できなくなった場合の復旧方法は?** リポジトリルートで `bash rollback.sh`（Ubuntu / Termux）または `rollback.bat`（Windows）を実行してください（`--list` で `data/update_backups/` 内の退避世代一覧を確認可能）。
- **更新や再起動時のビルドが `getPostCssPlugins`（`Cannot find module '@tailwindcss/postcss'` 等）で失敗するのはなぜですか?** 環境変数 `NODE_ENV=production` が設定されたまま `npm install` / `npm ci` が実行されると、Next.js の CSS / Tailwind ビルドに必要な `devDependencies` が削除されてしまいます。Ubuntu `systemd` 環境（`/opt/sectortail`）では `sudo bash install-ubuntu-service.sh` を再実行する（または `sudo runuser -u sectortail -- env -u NODE_ENV -u NPM_CONFIG_PRODUCTION -u NPM_CONFIG_OMIT NPM_CONFIG_CACHE=/var/cache/sectortail/npm bash -c 'cd /opt/sectortail/frontend && npm ci --include=dev && NODE_ENV=production npm run build'` で修復する）ことで復旧できます。Git クローン環境では `setup-ubuntu.sh` / `setup-windows.ps1` / `setup-termux.sh` を再実行してください。
- **Web UI `/admin/update` で `v0.0.7` 等へ更新した後、サーバー（`/servers`）やシステムログ（`/admin/logs`）が `404 This page could not be found.` になるのはなぜですか?** `v0.0.7` 以前のアップデータは `EXCLUDED_DIR_NAMES` で全階層の `servers` / `logs` ディレクトリを除外していたため、`frontend/src/app/servers/**`・`frontend/src/app/admin/logs/page.tsx`・`frontend/src/components/logs/*.tsx` の計 18 ファイルが欠落・削除されます。`servers/`・`backups/`・`data/`・`.env` を一切削除せず非破壊で復旧するには、Ubuntu `systemd`（`/opt/sectortail`）環境では最新 Git チェックアウトを取得した上で `sudo bash install-ubuntu-service.sh` を実行し、手動 Git 環境では `git pull --ff-only` 後に `bash setup-ubuntu.sh`（Windows は `setup-windows.ps1`、Termux は `bash setup-termux.sh`）を再実行して再起動してください。
- **追加したカスタム言語ファイルは更新で上書きされますか?** いいえ。更新時に上書きされるのは標準の `en_US.json` / `ja_JP.json`（`BUILTIN_LANG_FILES`）のみで、ユーザーが配置したカスタム言語 `data/lang/*.json` は保護されます。
- **未完成のサーバーや消えないタスクエラー通知はどう対処できますか?** ダウンロード未完了のサーバーは一覧カードの **ダウンロードを再試行**（または通知の **再試行**）でやり直すか、カードの「…」から安全に削除できます。ホームの「確認すること」に残る失敗通知は **確認済み** で即座に解消でき、終了済み通知はお知らせから個別削除・一括削除できます。
- **OS やインストール媒体別のアンインストール手順はどこにありますか?** Ubuntu `systemd`（`/opt/sectortail`）、Ubuntu 手動導入、Windows、Docker Compose、および Android Termux のすべてについて「データ保持」と「完全削除」の双方を [アンインストール手順ガイド](uninstalling.md) にまとめています。
