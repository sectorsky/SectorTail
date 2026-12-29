# システム更新・ロールバック・配布パッケージガイド (`docs/ja/updating-and-rollback.md`)

> **Language / 言語**: [English](../en/updating-and-rollback.md) | **日本語**

本ガイドでは、ネイティブ OS および Docker 環境における SectorTail のアップデート手順、Web UI／緊急 CLI によるロールバック復旧手順、ユーザーデータ保護境界、バージョン正本管理（SSOT）、ならびに GitHub Releases 配布成果物を解説します。

---

## 1. 導入形態別のアップデート方法一覧

| 導入形態 | 推奨アップデート方法 | 再起動・データ保護の仕組み |
|---|---|---|
| **Ubuntu / Windows / Termux（`start-*-prod` または `systemd`）** | **オンライン更新**（`/admin/update`） | `.sha256` / `SHA256SUMS.txt` を検証後、`data/update_backups/` へコード (`app_code.zip`) と DB (`sectortail.db.bak`) を自動退避し、クリーン同期・ビルド後に終了コード `42` で自動再起動 |
| **オフライン / 閉域ネイティブ環境** | **手動 ZIP 更新**（`/admin/update`） | 事前検証済みの `SectorTail-v<version>.zip` をアップロード。`requirements*.txt` と `package*.json` に変更がなければ `pip` / `npm` 導入を自動スキップ |
| **ネイティブ Git クローン構成 (CLI)** | **手動 `git pull` ＋ セットアップ再実行** | SectorTail を安全停止し、`git pull` 後に OS セットアップ（`setup-ubuntu.sh` / `setup-windows.ps1` / `setup-termux.sh`）で依存を再同期して本番起動 |
| **Docker / Docker Compose** | **コンテナ再ビルド / イメージ更新** | コンテナ内部からの自己 ZIP 更新は安全のため **HTTP `409`** (`SECTOR_TAIL_CONTAINER=1`) で拒否。ホスト側でコンテナを更新 |

---

## 2. 環境別の具体的な更新手順

### 2.1 ネイティブ環境でのオンライン更新 (`/admin/update`)

> [!WARNING]
> **`v0.0.16` への更新について（`v0.0.8`〜`v0.0.15` からの直接更新と `v0.0.1`〜`v0.0.7` からの初回 CLI 更新）:**
> - **`v0.0.15` → `v0.0.16`（Web UI 直接更新対応）**: `/admin/update`（オンライン／手動 ZIP）からそのまま更新できます。Python・Node.js のパッケージは変わりません。更新後の初回起動時に、バックアップ用のカラムとテーブルを自動で追加します。今あるバックアップの保存場所と履歴は変わりません。バックアップ設定のやり直しの回数は、保存先への送信にも適用され、`0` は「やり直さない」という意味になります。
> - **`v0.0.14` → `v0.0.16`（Web UI 直接更新対応）**: 上の `v0.0.15` からの説明も当てはまります。ほかに、動作が変わる設定が 2 つあります。`.env` の `METRICS_RETENTION_DAYS` が有効になるため、30 より小さい値を書いている場合は、個別に日数を決めていないサーバーの古い記録が 1 日以内に削除されます（残したい場合は、更新の前に値を大きくしてください）。システムログの画面で保存したログの設定は、再起動後も有効になります。`.env` の `DISCORD_BOT_TOKEN` と `DISCORD_GUILD_ID` は以前から効果がなく、残っていても無視します。
> - **`v0.0.13` → `v0.0.16`（Web UI 直接更新対応）**: 上の `v0.0.14` と `v0.0.15` からの説明も当てはまります。Python・Node.js のパッケージ（`slowapi`、`pyotp`、`axios`、`framer-motion`、`date-fns`、`tailwind-merge`）を更新したため、更新中に自動で導入します。**オフライン環境では、事前に pip と npm のキャッシュを準備してください。** ファイルの送信中や処理中は更新できません。途中で止まっている取り込みは、圧縮ファイルも含めて、同じファイルを選び直すと続けられます。旧スケジューラーの URL（`/admin/scheduler`、`/servers/[id]/scheduler`）のブックマークは、`/admin/automation` と `/servers/[id]/automation` に変更してください。
> - **`v0.0.12` → `v0.0.16`（Web UI 直接更新対応）**: オフライン環境での準備も含めて、`v0.0.13` からと同じ手順で更新できます。
> - **`v0.0.11` → `v0.0.16`（Web UI 直接更新対応）**: 同じ手順で更新できます。更新後の初回起動時に、サーバーグループと画面の設定を保存するテーブル・カラムを自動で追加します。既存のデータは変換せず、オートメーションの動作も変わりません。メニューと画面の構成は変わりますが、上記の旧スケジューラーを除いて、URL は変わりません。
> - **`v0.0.10` → `v0.0.16`（Web UI 直接更新対応）**: 同じ手順で更新できます。更新後の初回起動時に、クラッシュ履歴とワールドリセットのテーブルも追加します。更新後に、ローカルのバックアップ保存先と委任ルールを確認してください。他サーバーのバックアップフォルダを指す保存先と、複数のルールを組み合わせていた委任は使えなくなります。
> - **`v0.0.9` → `v0.0.16`（Web UI 直接更新対応）**: `v0.0.10` からの更新と同じ確認が必要です。更新後の初回起動時に、スケジューラーの設定・実行履歴・承認・権限もオートメーションへ自動変換します。新形式で表現できない設定は無効化して残し、元の内容を `logs/tasks/automation_YYYY-MM-DD.log` に記録します。更新後に、各サーバーの「オートメーション」と `/admin/automation` で設定を確認してください。
> - **`v0.0.8` → `v0.0.16`（Web UI 直接更新対応）**: `v0.0.9` と同じ変換を行います。
> - **`v0.0.1`〜`v0.0.7`（`servers`/`logs` ソース除外不具合）**: `v0.0.7` 以前で稼働中のアップデータは旧 `apply_clean_sync()` 除外ルールを実行し、`frontend/src/app/servers/**`・`frontend/src/app/admin/logs/page.tsx`・`frontend/src/components/logs/*.tsx` を除外・削除するため、Web UI 更新後にサーバー管理やシステムログが `404` になります。`v0.0.8` 以降への移行時のみ一度 CLI／インストーラ／Docker（Ubuntu `systemd` は `sudo bash install-ubuntu-service.sh`、Git クローン環境は第 `2.3` 節の `git pull --ff-only`＋セットアップ再実行、Docker は第 `2.4` 節）で更新してください。移行後は Web UI `/admin/update` とスナップショットロールバックが全ルートを安全に保全します。
> - **その他の旧版固有注記**: `v0.0.1`〜`v0.0.3` には再認証モーダルの重なり不具合、`v0.0.4`〜`v0.0.5`（`systemd` `/opt/sectortail`・`start-termux-prod.sh`・グローバル `NODE_ENV=production`）には `npm install` 時の `devDependencies` 削除不具合が含まれます。いずれも `v0.0.8` 以降へ更新することで一括解消されます。

1. 更新後の終了コード `42` による自動再起動を有効にするため、SectorTail を各 OS の本番スーパーバイザー（`start-ubuntu-prod.sh`, `start-windows-prod.bat`, `start-termux-prod.sh`）または `systemd`（`sectortail.service` で `startup_supervisor.py` 監視＋`RestartForceExitStatus=42`＋`/var/cache/sectortail` 構成）で起動しておきます。専用システムユーザー `sectortail` 環境でも `/opt/sectortail` は `ReadWritePaths` により書き込み可能なため、特権昇格なしでコード同期・依存更新・終了コード `42` 内部再起動が完結します。
2. 管理者でサインインし、管理画面の **システム更新 (`/admin/update`)** を開きます。
3. **更新確認**（`GET /api/system/update/check`）で `GITHUB_REPO` の最新リリースと変更内容を確認し、**更新を適用**（`POST /api/system/update/apply`）を実行します。
4. 適用処理はファイル書換前に `<archive>.sha256` または `SHA256SUMS.txt` を必須検証し（不在・不一致時は `HTTP 400` `i18n:update.checksum_missing` で安全停止）、現行コードと SQLite DB を `data/update_backups/` へ退避した上で、稼働中サーバーの停止、ファイル同期、フロントエンドビルド、終了コード `42` 再起動を順に実行します。

### 2.2 オフライン環境での手動 ZIP 更新 (`/admin/update`)

1. インターネット接続可能な別端末で `SectorTail-v<version>.zip` と `SectorTail-v<version>.zip.sha256` を取得し、チェックサムの一致を検証してから対象ホストへ持ち込みます。
2. `/admin/update` 画面から ZIP をアップロードします（`POST /api/system/update/inspect-zip` -> `POST /api/system/update/apply-zip`、既定サイズ上限 `UPDATE_MAX_ZIP_SIZE_MB=250`）。
3. SectorTail は改行コードや `backend/requirements*.txt` に加え、`frontend/package*.json` からアプリ自身の `"version"` 変更を除外した依存定義ハッシュを前後比較し、さらに必須フロントエンドビルド依存（`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`）が `node_modules` 内に揃っているかを検証します。依存変更なし・欠損なしであれば `pip` / `npm` 導入をスキップしてオフライン再ビルドし、必要な場合も `NODE_ENV` を解除して `npm ci --include=dev` を実行します。

> [!IMPORTANT]
> 新規の Python パッケージや npm パッケージが追加されたバージョンを完全オフライン環境へ適用する場合は、事前に接続環境でホイール／npm キャッシュを準備するかセットアップを更新してください（依存解決に失敗した場合は変更前スナップショットへ自動ロールバックされます）。

### 2.3 ネイティブ Git クローン環境の CLI 手動更新

```bash
# 先に SectorTail を安全停止（Ctrl+C または systemctl stop ...）してから更新・再構築します:
git pull --ff-only
bash setup-ubuntu.sh            # Windows は setup-windows.ps1、Termux は setup-termux.sh を使用
bash start-ubuntu-prod.sh       # または start-windows-prod.bat / bash start-termux-prod.sh
```

### 2.4 Docker Compose での更新（コンテナモード保護）

Docker コンテナ内部（`SECTOR_TAIL_CONTAINER=1` または `/.dockerenv` 検出時）では、不変コンテナ内の自己書換による破損を防ぐためアプリ内更新・ロールバック API が意図的に **HTTP `409`**（`i18n:update.container.blocked_error`）を返します。ホスト側から以下のコマンドで安全に更新してください（停止時は `stop_grace_period: 90s` により Minecraft サーバーの保存終了を待機します）:

```bash
# 同梱 docker-compose.yml（ローカルビルド構成）の場合:
git pull --ff-only
docker compose up -d --build

# 自前コンテナレジストリの配布イメージを使用している場合:
# docker compose pull && docker compose up -d
```

---

## 3. ロールバックと緊急オフライン CLI 復旧

- **Web UI からのロールバック (`/admin/update`)**: ネイティブ環境で本体が起動している場合は `/admin/update` から `data/update_backups/` 内のスナップショット世代を選択し、「コード＋DB」または「コードのみ」を指定してロールバックできます。
- **`v0.0.16` から `v0.0.15` 以前へ戻す場合（別の場所だけに残すバックアップ）**: 以前の版は「別の場所だけ」を知らないため、次の保存からローカルにも残ります。直接書き込みの設定も、ローカルで作ってから送る動作に戻ります。空き容量を確かめてください。別の場所にしかないバックアップは、以前の版では復元できないことがあります。必要なものは、戻す前にダウンロードしてください。「復元が途中で止まっています」と表示されているサーバーは、先に復元を終えてください。以前の版は、起動を止めません。
- **`v0.0.15` 以降から `v0.0.14` 以前へ戻す場合**: アプリで変更した設定は、`.env` の値に戻ります（バックアップを残す数、記録をとる間隔、記録を残す日数、パスキーの設定を除く）。必要な値は、戻す前に `.env` へ書いてください。「コードのみ」で戻すと、保存した値は DB に残り、再び更新したときに使われます。「コード＋DB」で戻すと、更新後に変更した設定も取り消されます。
- **`v0.0.14` 以降から `v0.0.13` へ戻す場合**: 先に、進行中または途中で止まっている送信と取り込みを終えるか、取り消してください。`v0.0.13` では、ファイルマネージャーの送信と、`v0.0.14` で送った圧縮ファイルの取り込みを続けられません。以前の版のパッケージを導入し直すため、インターネット接続か、準備済みのキャッシュが必要です。
- **`v0.0.13` 以降から `v0.0.12` 以前へ戻す場合**: 先に、進行中または途中で止まっている取り込みを終えるか、取り消してください。以前の版は送信途中のデータを引き継がず、`servers/.import-staging` を未登録のサーバーフォルダとして表示します。取り込みを残したまま戻した場合は、SectorTail を停止してからこのフォルダを削除してください。登録済みのサーバーには影響しません。
- **`v0.0.12` から `v0.0.11` 以前へ戻す場合**: 「コード＋DB」を選んでください。「コードのみ」で戻すと、サーバーグループのオートメーションは全体用として読み込まれ、グループの操作に失敗します。条件「前回の成功から遊ばれた時間」を使うオートメーションは実行されません。「コードのみ」で戻す必要がある場合は、先に前者をオフにし、後者を決まった時刻の実行へ変更してください。グループの情報は DB に残り、再び更新すると元どおり使えます。
- **`v0.0.11` から `v0.0.10` へ戻す場合**: 「コード＋DB」を選んでください。先にワールド管理画面でリセットの予約を取り消し、実行中のリセットがないことを確認してください。「コードのみ」で戻すと、自動ワールドリセットは何も行いませんが、実行履歴には成功と記録されます。残った予約は、再び `v0.0.11` へ更新した後の起動時に実行されます。
- **`v0.0.9` 以前へ戻す場合**: 必ず「コード＋DB」を選んでください。`v0.0.10` 以降の初回起動時に、スケジューラーのデータはオートメーションへ変換されます。「コードのみ」で戻すと、旧版ではスケジュールが空に見え、管理者以外はスケジューラー権限の再設定が必要になります。
- **緊急 CLI ロールバック（オフライン復旧）**: 万一更新後に Web UI が起動しない場合でも、Git 非依存で [scripts/rollback_update.py](../../scripts/rollback_update.py) のラッパーを実行して直近保持スナップショットから復旧できます:

```bash
# Ubuntu / Linux (systemd 環境: サービス停止後にディレクトリ所有者権限で CLI ロールバックを実行)
sudo systemctl stop sectortail.service
sudo bash /opt/sectortail/rollback.sh --list       # 利用可能なバックアップ世代を一覧表示
sudo bash /opt/sectortail/rollback.sh              # root から自動で sectortail へ降格して復元
sudo systemctl start sectortail.service

# Ubuntu / Linux フォアグラウンド起動または Termux (ルートディレクトリから実行)
bash rollback.sh --list                 # 利用可能なバックアップ世代を一覧表示
bash rollback.sh                        # 最新世代のコード＋DB復元＋再ビルド
bash rollback.sh --no-db                # 現行 DB を維持したままプログラムコードのみ復元
bash rollback.sh --backup-id <id> --skip-build
```

```bat
REM Windows (コマンドプロンプト)
rollback.bat --list
rollback.bat
```

`sectortail` 所有ディレクトリに対して `sudo bash /opt/sectortail/rollback.sh` を実行した場合、`rollback.sh` は無限再帰防止ガード付きで自動的に `sectortail` ユーザーへ権限降格するため、復元済みファイルや再ビルドされた `frontend/.next` の所有権が `root` に汚染されません。CLI ロールバック完了後、通常の起動方法（`sudo systemctl start sectortail.service`、`start-ubuntu-prod.sh`、`start-windows-prod.bat`、`start-termux-prod.sh`）で再起動してください。環境を一度完全に撤去してから再構築する場合は [アンインストール手順ガイド](uninstalling.md) を参照してください。

---

## 4. 更新ホワイトリストとユーザーデータの厳格保護

[update_archive.py](../../backend/services/update_archive.py) は必須コアファイル（`backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/node-licenses.json`, `data/license/python-licenses.json`、および主要 Next.js ページ `frontend/src/app/{page,dashboard/page,servers/page,admin/logs/page,admin/update/page}.tsx`）の存在検証、ZipSlip・絶対ドライブパス・Symlink 拒否、`2 GiB` 展開上限チェックを行った上で、`frontend/src/**/{servers,logs}/` ソースを誤除外せずルート／`backend/` 直下の実行時データのみを厳密に分離します:

| 分類 | 対象パス | 更新時の扱い |
|---|---|---|
| **同期対象プログラムコード (`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`)** | **アーカイブ全対象 (`APP_CODE_TARGETS`)**: `backend/`, `frontend/{src,public,scripts}/`, `data/{lang,license}/`, `scripts/`, `deploy/`, `docs/`（`docs/release/`, `docs/assets/screenshots/`, `backend/tests/`, `frontend/{src/__tests__,e2e}/`, `AGENTS*.md`, `DESIGN*.md`, `sw*.js*` 除外）＋ ルート各種ファイル（`.env.example`, `Dockerfile`, `docker-compose.yml`, `pyproject.toml`, `setup-*`, `install-ubuntu-service.sh`, `start-*`, `rollback.*`, `README*`, `LICENSE`, `NOTICE` 等）<br>**クリーン削除対象 (`CLEAN_SYNC_DIRS`)**: `frontend/{src,public,scripts}`, `backend/{core,routers,services}`, `data/{lang,license}`, `deploy` | 検証済みアーカイブ内容で上書き更新（不要ファイルの自動削除は `CLEAN_SYNC_DIRS` 範囲内のみ実施） |
| **絶対保護対象データ (`PROTECTED_REL_*`)** | `.env`, `.env.local`, `.env.production`, `data/initial_admin_password.txt`, `data/update_backups/`, `data/update_staging/`, `data/tunnels/`, `servers/`, `backups/`, `data/java/`, `java_runtimes/`, `logs/`, `.venv/`, `venv/`, `env/`, `backend/{.venv,venv,env}/`, `frontend/{node_modules,.next,tsconfig.tsbuildinfo,public/sw*.js*,public/swe-worker-*.js*}`, `data/sftp_host_key`, `data/config/executable_allowlist.json`, カスタム `data/lang/*.json`, SQLite DB (`data/sector_tail.db*`) | **スナップショット走査および上書き対象から完全除外** |

---

## 5. バージョン正本管理 (SSOT) と GitHub Releases 成果物

製品名、バージョン番号、著作権、ライセンスメタデータの唯一の正本は [data/app-info.json](../../data/app-info.json) です。`frontend/package.json`、`frontend/package-lock.json`、`frontend/public/manifest.json`、`frontend/src/lib/appInfo.generated.json`、`pyproject.toml` を直接手編集しないでください。

```bash
# 1. data/app-info.json を更新したあと同期スクリプトを実行:
node frontend/scripts/sync-app-info.js

# 2. SSOT ターゲット群の同期整合性を検証（package-lock.json を含め最大 10 ファイルを検査・標準出力は 9 targets 表記）:
python3 scripts/check_app_info_sync.py
```

`v*.*.*` タグのプッシュで実行される [.github/workflows/release.yml](../../.github/workflows/release.yml) は、全自動テスト・静的監査・ライセンス検査に合格した上で以下を生成・公開します:
- `SectorTail-v<version>.zip`: [update_archive.py](../../backend/services/update_archive.py) の `build_release_archive` により生成されたクリーン配布 ZIP（テストコード、`AGENTS*.md`、`DESIGN*.md`、`docs/release/`、`docs/assets/screenshots/`、生成済み `sw*.js*`、開発用一時ファイルを除外）。
- `SectorTail-v<version>.zip.sha256` および `SHA256SUMS.txt`: 配布物の SHA-256 チェックサム。
- `SectorTail-v<version>.python.sbom.cdx.json` および `SectorTail-v<version>.node.sbom.cdx.json`: CycloneDX 1.6 JSON 形式のソフトウェア部品表（SBOM）。

> [!TIP]
> バージョン確定時の更新・作成対象ドキュメント、GitHub Releases への公開手順、Asset の追加判断基準、リリースノートの書き方を含めたリリース作業全体は **[リリース作業ガイド](release-guide.md)** に集約しています。
