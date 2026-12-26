# サーバーインポート・マルチストレージバックアップガイド (`docs/ja/import-and-backup.md`)

> **Language / 言語**: [English](../en/import-and-backup.md) | **日本語**

SectorTail は、既存 Minecraft サーバーを安全に取り込むレジューム対応インポート基盤と、ローカルからクラウドまで 10 種類の保存先を扱えるバックアッププロファイル機能を備えています。

> サーバーの「概要」では、おまかせの状態の確認と「今すぐ保存」ができます。バックアップ設定がまだない場合は、最初の保存のときに基本の設定（7 回分を保持）を作ります。停止中のサーバーを保存している間に起動しようとすると、確認を表示します。

---

## 1. サーバーインポートと再登録（4 方式）

インポートパイプライン（`/api/v1/import/sessions`, `PUT .../chunks`, `POST .../files`, `PUT .../batch`, `POST .../commit`, `/api/v1/import/local`, `GET /api/v1/import/local/directories`）を通じて既存環境を SectorTail 管理下へ取り込みます:

| インポート方式 | 処理方式 | 主な安全境界・機能 |
|---|---|---|
| **`archive`** | アーカイブのチャンク分割アップロード (`.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`, `.7z`) | チャンク再開（`next_chunk_index`、既定 `8 MiB` `IMPORT_CHUNK_SIZE_BYTES`）、ZipSlip・Symlink 遮断、展開容量上限（`200 GB` `IMPORT_MAX_EXTRACT_BYTES`）・エントリ上限（`200000` `IMPORT_MAX_ENTRIES`）・圧縮率上限（`100倍` `IMPORT_MAX_COMPRESSION_RATIO`） |
| **`folder`** | ブラウザからフォルダごと送信。小さなファイルはまとめ、大きなファイルは分割 | 途中からの再開、保存先の空き容量の確認、パスの検査、同時送信数 `IMPORT_FOLDER_PARALLEL=3`（ブラウザ側の上限 4） |
| **`directory`** | ホスト上の既存ディレクトリ登録（**管理者専用**） | `role == "admin"` 必須。サーバー構成とバイナリを検査し、既存フォルダをそのまま登録 |
| **`orphan`** | `SERVERS_DIR` 直下の未管理ディレクトリ再登録 | `SERVERS_DIR` 直下で DB 未登録のフォルダ（孤立サーバー／未管理サーバー）を検出し、ファイル複製なしで再紐付け |

### インポートセッションの流れ
1. セッション作成（`POST /api/v1/import/sessions`）により、空き容量検証・サーバー名候補生成・非競合ポート予約（`IMPORT_PORT_SCAN_LIMIT=200`）・上限返却を行います。
2. 圧縮ファイルの送信（`PUT /api/v1/import/sessions/{session_id}/chunks`）、フォルダの送信（`POST .../files` で一覧を登録し、`PUT .../batch` で中身を送信）、またはローカル取り込み（`POST /api/v1/import/local`）を実行します。（※`IMPORT_MAX_SESSIONS=3` および `IMPORT_UPLOAD_RATE_LIMIT_BYTES=0` は `backend/core/config.py` の設定項目として定義・検証されますが、実行時の強制上限・帯域制御は未適用です。）
3. 確定（`POST .../commit`）後にバックグラウンドワーカー（`import_execution_worker.py` / `ImportTask`）がエディション自動判定・必要 Java 解決・`server.properties` 同期・登録完了処理を行い、`gc_loop` が無通信セッション（`IMPORT_INTERRUPT_MINUTES=30`）および完了履歴（`IMPORT_COMPLETED_RETENTION_DAYS=7`）を自動整理します。

受信中のファイルは `SERVERS_DIR/.import-staging/` に置き、完了するとサーバーのフォルダへ改名します。一覧と受信済みの位置も同じ場所の `state.db` に保存するため、ファイル数が増えても主データベースは大きくなりません。

### 大きなフォルダを取り込む

5 GB または 2 万ファイルを超えるフォルダでは、送る前に容量・空き・時間の目安と、別の方法を表示します。10 万ファイル規模でも送れますが、かかる時間は回線の速さで決まります。

| フォルダの場所 | おすすめの方法 |
|---|---|
| SectorTail と同じ端末 | **SectorTail が動いている端末の中** を選びます。コピーせずにすぐ登録できます（`servers` の外にあるフォルダは管理者のみ） |
| 同じ LAN の別の端末 | 共有フォルダや USB メモリなどで `servers` フォルダへコピーしてから、**SectorTail のフォルダの中** で登録するのが確実です。ブラウザから送ることもできます |
| 離れた場所 | ブラウザから送ります。途中で切れても続きから送れます |

- **選び方**: ファイルが多いときは、フォルダを画面へドラッグします。HTTPS または `localhost` で開いた Chrome・Edge では、ボタンで選んでもすぐに数え始めます。それ以外でボタンを使うと、ブラウザが数え終わるまで画面は変わりません。
- **送っている間**: SectorTail の中なら、ほかの画面に移っても続きます。タブは開いたままにしてください。スマホでは、画面が消えると止まることがあります。
- **途中で止まったとき**: 通信が戻ると自動で再開します。タブを閉じた場合は、取り込みの画面で同じフォルダをもう一度選ぶと、残りだけを送ります。途中のデータは、中断から `IMPORT_COMPLETED_RETENTION_DAYS=7` 日で削除されます。
- **送れないファイル**: ほかを送り終えてから一覧で表示します。もう一度送るか、除いて取り込むかを選べます。除いたファイルは警告と監査ログに残ります。
- **確認が必要なとき**: 起動用の JAR が複数ある場合や、同じ名前のサーバーができていた場合は、送ったデータを残したまま選び直せます。

---

## 2. バックアッププロファイルと実行パイプライン

`/servers/[id]/backup` 画面では、最後に保存した日時と自動バックアップの状態を確かめ、その場で保存や復元ができます。何をどこに保存するかは **バックアップ設定**（プロファイル）で決め、サーバーごとに複数作れます:

- **プロファイルと保持世代・形式・暗号化**: 対象ファイル構成、保存形式（`zip`, `tar.gz`, `7z`）、世代上限（既定 `BACKUP_MAX_COUNT=10`）、ストリーミング `AES-256-GCM` ＋ `Argon2id` による任意暗号化（`.enc` / `STENC1`、旧 Fernet 復号互換付き）、および保存先の優先順序（`/destinations/reorder`）を管理します。世代上限は `0` なら `BACKUP_MAX_COUNT` に従い、`-1` なら無制限です。（※自動実行はオートメーションの `AutomationProfile` / `backup_run_profile` で設定します。）
- **事前検証と接続テスト**: ソース検証（`/check-source`）、実行中ジョブの中止、保存先ごとの接続テスト（`/test-connection`）およびリモート階層ブラウズ（`/browse`, `/select-root`）に対応します。
- **設定の削除**: バックアップ設定を削除しても、その設定で作成したバックアップは履歴に残ります。
- **コマンドフックの実行場所**: `say` で始まるフックはサーバーのコンソールへ送ります。`save-off`・`save-on`・`save-all` は保存処理が自動で行うため、フックに書いた場合は実行しません。それ以外はホスト OS のコマンドとして実行します。
- **コマンドフック上限時間**: 管理者によるバックアップフックのタイムアウトは `BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS=300`（`1〜3600` 秒）で保護されます。

---

## 3. 対応 10 ストレージ保存先一覧

| 識別子 | ストレージ種別 | 認証方式 | 主な設定ポイント |
|---|---|---|---|
| `local` | Local Disk | `none` | `BACKUP_DIR` (`./backups`) および `.env` の `BACKUP_ALLOWED_LOCAL_ROOTS` で許可されたパスのみ書込可能 |
| `google_drive` | Google Drive | `oauth` | 暗号化保存された `OAuthClientSecret` と HMAC バインド state による OAuth 2.0 連携 |
| `onedrive` | OneDrive / Microsoft 365 | `oauth` | OAuth 2.0 認可および自動トークンリフレッシュに対応 |
| `dropbox` | Dropbox | `oauth` | OAuth 2.0 リフレッシュトークンによる自動更新に対応 |
| `s3` | Amazon S3 (S3 互換) | `access_key` | AWS S3、MinIO、Cloudflare R2 等に対応（エンドポイント、バケット、リージョン、キー設定） |
| `ftp` | FTP | `basic` | ユーザー名・パスワードによる標準リモート接続 |
| `ftps` | FTPS | `basic` | 明示的 TLS 暗号化 FTP 接続 |
| `sftp` | SFTP | `ssh` | SSH パスワード／秘密鍵認証によるリモート SFTP 転送 |
| `smb` | SMB / CIFS | `basic` | Windows 共有フォルダおよび Samba ネットワーク共有 |
| `webdav` | WebDAV | `basic` | Nextcloud、ownCloud、Apache 等の HTTP/HTTPS WebDAV 保存先 |

> [!CAUTION]
> **SSRF 防御とローカルパス制限境界**
> ループバック（`127.0.0.0/8`, `::1`, `localhost`）、リンクローカル／クラウドメタデータ（`169.254.0.0/16`）、および CGNAT 帯域への接続は設定にかかわらず**常時遮断**されます。既定の `BACKUP_ALLOW_PRIVATE_NETWORK=false` では RFC1918/ULA プライベート LAN 宛ても遮断されるため、信頼済み LAN 内の NAS や MinIO へ保存する場合のみ `BACKUP_ALLOW_PRIVATE_NETWORK=true` を有効化してください。また `./backups` 以外のローカルパスを利用する場合は、必ず `.env` の `BACKUP_ALLOWED_LOCAL_ROOTS` に明示登録してください（詳細は [環境変数と設定リファレンス](configuration.md)）。

### ローカル保存先と権限

- **非管理者**: `BACKUP_DIR/<サーバー ID>` 配下だけを設定できます。それ以外の場所は管理者が設定してください。管理者が設定した共有フォルダにもバックアップを保存できますが、閲覧・復元できるのは、そのサーバーのバックアップとして記録されたコピーだけです。
- **全ユーザー**: 他サーバーのバックアップフォルダは保存先に使えません。既存のプロファイルが指している場合は、その保存先への保存が失敗するため、設定を変更してください。
- **接続先の変更**: 種別、ホスト、ポートのいずれかを変更した場合は、パスワードや鍵を入力し直してください。

---

## 4. プレビュー・ダウンロード・安全なリストア手順

1. **アーカイブ内容プレビュー (`/api/backup/{server_id}/preview`)**: 上書き前にアーカイブ内ファイル一覧を事前確認できます。
2. **POST ワンタイムチケットによる安全・復号ダウンロード**: 復号パスワードを URL クエリへ露出させないため、`POST /api/backup/{server_id}/download-ticket`（ボディ `{ path, decrypt, password }`）で一時チケットを取得し、`GET /api/backup/{server_id}/download?ticket=...` からダウンロードします（要 `server.backup.read` 権限および発行ユーザー一致。クエリに `password` を付けると HTTP `400` で拒否されます）。
3. **停止時安全リストア (`/api/backup/{server_id}/restore`)**: ワールド破損を防ぐため、復元時は対象サーバー状態が検証されます。リストア後は初回起動ログでワールド整合性を確認してください。
4. **ワールドリセット前のバックアップ (`BACKUP_DIR/dimension_resets/`)**: 手動リセットと自動リセットの前に作成され、ワールド管理画面から復元できます。通常のバックアップ履歴には表示されません。手動リセットの分は自動では削除されません。自動リセットの分は、設定した数を超えると古いものから削除されます。26.1 より前の保存形式で作成した地形だけのバックアップは、26.1 以降の形式に移行したワールドには復元できません。
5. **起動ファイルの扱い**: 非管理者が、手動でアップロードしたアーカイブなど SectorTail の作成物と確認できないものを復元した場合、`run.sh` や `user_jvm_args.txt` などの起動ファイルは復元されず、現在のファイルが残ります。除外した件数は完了通知に表示されます。起動ファイルも復元する場合は、管理者が実行してください。
