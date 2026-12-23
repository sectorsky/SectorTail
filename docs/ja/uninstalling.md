# 環境・導入媒体別アンインストール手順ガイド (`docs/ja/uninstalling.md`)

> **Language / 言語**: [English](../en/uninstalling.md) | **日本語**

本ガイドでは、サポートされているすべての OS および導入形態（Ubuntu `systemd`・Ubuntu 手動・Windows 10/11・Docker / Docker Compose・Android Termux）ごとに、**ワールド・バックアップ・DB を残して解除する方法**と**完全に削除する方法**を体系的に解説します。

関連ガイド: [ドキュメント総合案内](index.md) · [導入・初回セットアップ](getting-started.md) · [デプロイガイド](deployment.md) · [運用・保守ガイド](operations.md) · [更新とロールバック](updating-and-rollback.md)

---

## 1. アンインストール前の共通チェックリスト（全環境共通）

サービスを停止したりディレクトリを削除したりする前に、以下を確認してください:

1. **稼働中の Minecraft サーバーを安全停止**: SectorTail 自体を終了する前に、Web UI（またはコンソールの `stop` コマンド）から稼働中のサーバーを停止し、ワールドデータを確実にディスクへ書き戻します。
2. **外部トンネル・ルーターポート開放の解除**: 利用中の `playit.gg`・`cloudflared`・`frpc` トンネルエンドポイントを停止または無効化し、UPnP / NAT-PMP ポート開放を使っている場合は Web UI 上で無効化してリースを解放します。
3. **保持・退避したいデータの確認**:
   - `servers/`: 各 Minecraft サーバーのワールド、`server.properties`、Mod、プラグイン、データパック一式。
   - `backups/`: SectorTail が作成したローカルバックアップアーカイブ。
   - `data/sector_tail.db`（必ずサービス**停止中**に `-wal` / `-shm` ごと保管）: ユーザー、ロール、サーバー定義、オートメーション、アラートルール。
   - `.env`（Docker 自動生成時は `data/.env`）: `SECRET_KEY`、ポート番号、プロキシ設定。（データベース内の暗号化済み資格情報は `SECRET_KEY` から導出した鍵で保護されており、`SECRET_KEY` を保持しないと復号できません。）
   - `data/tunnels/`、`data/sftp_host_key`、`java_runtimes/`（または `data/java/`）、カスタム言語 `data/lang/*.json`: 必要に応じて退避します。

> [!CAUTION]
> **退避時の SQLite 破損防止**: `data/sector_tail.db` をコピー・退避する際は必ず SectorTail を完全停止した状態で行ってください。稼働中に `-wal` / `-shm` を除いて本体だけコピーするとデータベース破損の原因になります。

---

## 2. 導入形態別の削除対象・データ配置早見表

| 導入形態 / 媒体 | 常駐サービス / プロセス | システムキャッシュ・補助設定 | アプリ本体ディレクトリ | ユーザーデータ（残存先） |
|---|---|---|---|---|
| **Ubuntu / Linux (`systemd`)** | `/etc/systemd/system/sectortail.service` | `/var/cache/sectortail`、任意 drop-in (`sectortail.service.d/`)、`sectortail` ユーザー | `/opt/sectortail` | `/opt/sectortail/{servers,backups,data,logs,java_runtimes,.env}`（`.env` 指定先含む） |
| **Ubuntu / Linux（手動 Git / ZIP）** | `start-ubuntu-prod.sh` / `start-ubuntu-dev.sh`（`tmux` / `nohup` PID） | 導入ディレクトリ外には作成しない | `<install_dir>`（`.venv`, `frontend/.next`, `frontend/node_modules` 含む） | `<install_dir>/{servers,backups,data,logs,java_runtimes,.env}` |
| **Windows 10 / 11（ZIP / Git バッチ）** | `start-windows-prod.bat` / `start-windows-dev.bat` ウィンドウ（または手動のタスクスケジューラ） | Windows ファイアウォール規則（`SectorTail Web` 作成時） | `<install_dir>`（`.venv`, `frontend\.next`, `frontend\node_modules` 含む） | `<install_dir>\{servers,backups,data,logs,java_runtimes,.env}` |
| **Docker / Docker Compose** | [docker-compose.yml](../../docker-compose.yml) で起動したコンテナ | 任意の Docker ボリューム・ローカルビルド済みイメージ | `Dockerfile` / `docker-compose.yml` 配置ディレクトリ | バインドマウント `./servers`, `./backups`, `./data`, `./logs`, `./java_runtimes`, `.env` |
| **Android Termux（実験的対応）** | `start-termux-prod.sh` / `start-termux-dev.sh` / `start-termux.sh` | Termux システム Python/Node や `pkg` パッケージ（他用途と共有可） | `~/SectorTail`（または任意の配置先） | `~/SectorTail/{servers,backups,data,logs,.env}` |

---

## 3. Ubuntu / Linux（`systemd` サービス導入：`/opt/sectortail`）

[install-ubuntu-service.sh](../../install-ubuntu-service.sh) で導入した環境は、専用非特権ユーザー `sectortail` 配下でハードニング済み単一ユニットとして動作します。

### パターン A：ワールド・DB・設定を残して `systemd` 常駐登録のみ解除する

サーバーデータを一切削除せず、自動起動・ユニット定義・キャッシュだけをきれいになくす場合は `--uninstall` を実行します:

```bash
# 1. Web UI 等で稼働中 Minecraft サーバーを停止したあと、サービス登録を解除:
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall

# ユニットが無効化・削除されたことを確認:
systemctl status sectortail.service || true
```

`--uninstall` は `sectortail.service`（および旧式の `sectortail-backend.service` / `sectortail-frontend.service` が残っていればそれらも）を停止・無効化し、ユニットファイル・`/etc/systemd/system/*.service.d`・`/var/cache/sectortail` を削除して `systemctl daemon-reload` を実行しますが、`/opt/sectortail` 配下のデータはすべて保持します。

### パターン B：専用ユーザー・`/opt/sectortail`・リバースプロキシ設定を含め完全削除する

```bash
# 1. 必要なワールド／バックアップ／DB を任意の退避先へコピー（不要なら省略可）:
sudo mkdir -p /root/sectortail-backup
sudo cp -a /opt/sectortail/servers /opt/sectortail/backups /opt/sectortail/data /opt/sectortail/.env /root/sectortail-backup/

# 2. sectortail ユーザー配下のプロセスが停止している状態で、サービスとユーザー/グループを削除:
sudo systemctl stop sectortail.service || true
sudo bash /opt/sectortail/install-ubuntu-service.sh --uninstall --remove-user

# 3. アプリケーションディレクトリを削除（.env で外部パスを指定している場合はそちらも確認）:
sudo rm -rf /opt/sectortail
```

外部のリバースプロキシ設定やファイアウォール許可を追加していた場合は、必要に応じて併せて削除します:

```bash
# 任意: Nginx / Caddy サイト設定および UFW 開放ルールの削除例:
# sudo rm -f /etc/nginx/sites-enabled/sectortail.conf /etc/nginx/sites-available/sectortail.conf && sudo systemctl reload nginx
# sudo ufw delete allow 3000/tcp
```

> [!TIP]
> `.env` 内の `SERVERS_DIR`・`BACKUP_DIR`・`DATA_DIR`・`LOG_DIR`・`JAVA_DIR` に `/opt/sectortail` 外のパスを指定していた場合は、削除前に `sudo grep -E '^(SERVERS_DIR|BACKUP_DIR|DATA_DIR|LOG_DIR|JAVA_DIR)=' /root/sectortail-backup/.env` 等で確認し、不要な場合のみ手動削除してください。

---

## 4. Ubuntu / Linux（手動導入：Git クローン / ZIP 展開）

[start-ubuntu-prod.sh](../../start-ubuntu-prod.sh) や [start-ubuntu-dev.sh](../../start-ubuntu-dev.sh) で動かしている環境では、OS 全体のシステムサービスには登録されていないため、関連プロセス停止後にディレクトリごと削除できます:

```bash
# 1. 稼働中のスーパーバイザー、開発 tmux セッション、nohup PID プロセスを停止:
tmux kill-session -t sectortail-backend 2>/dev/null || true
tmux kill-session -t sectortail-frontend 2>/dev/null || true
if [ -f logs/server/backend.pid ]; then kill "$(cat logs/server/backend.pid)" 2>/dev/null || true; fi
if [ -f logs/server/frontend.pid ]; then kill "$(cat logs/server/frontend.pid)" 2>/dev/null || true; fi
pkill -f "scripts/startup_supervisor.py" 2>/dev/null || true

# 2. 残存プロセスが無いことを確認:
ps aux | grep -E "sectortail|startup_supervisor|uvicorn" | grep -v grep || true

# 3. （任意）退避したいデータがある場合は先に別ディレクトリへ退避:
# cp -a servers backups data .env ~/sectortail-archive/

# 4. 導入ディレクトリ全体を削除（.venv、frontend/node_modules、frontend/.next を含む）:
cd ..
rm -rf SectorTail
```

補足: [setup-ubuntu.sh](../../setup-ubuntu.sh) が導入した共通 OS パッケージ（`python3`, `nodejs`, `git`, `p7zip-full`, `tmux` 等）は他ツールでも利用されるため、完全に不要な場合のみ `apt` で整理してください。

---

## 5. Windows 10 / 11（ZIP / Git 展開・バッチ起動）

[setup-windows.ps1](../../setup-windows.ps1) で構築し、`start-windows-prod.bat` / `start-windows-dev.bat` で起動している環境の手順です:

### 手順 1: 稼働中プロセスと自動起動設定の停止

1. 起動中の `start-windows-prod.bat` コンソール画面（`start-windows-dev.bat` の場合は Backend / Frontend 両ウィンドウ）で `Ctrl+C` を押し、管理下の Minecraft サーバー停止処理が完了するまで待機します。
2. 手動で **タスク スケジューラ** やスタートアップ登録を行っていた場合は、該当タスク／ショートカットを無効化・削除します。
3. フォルダ削除時にファイルロックが起きないよう、残存する Python / Node.js / Java プロセスが無いことを確認します:

```powershell
# PowerShell: SectorTail フォルダ配下から起動中のプロセスが残っていないか確認
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*SectorTail*" } | Select-Object ProcessId, Name, CommandLine
```

### 手順 2: データ退避・ファイアウォール規則削除・フォルダ削除

```powershell
# 1. （任意）servers\・backups\・data\・.env のうち残したいものを別ドライブ等へコピー。
# 2. 導入時に追加したファイアウォール受信規則を削除（不要な規則を残さない場合）:
Remove-NetFirewallRule -DisplayName "SectorTail Web" -ErrorAction SilentlyContinue

# 3. 導入フォルダ一式を削除（.venv、frontend\node_modules、frontend\.next を含む）:
Remove-Item -Recurse -Force "C:\path\to\SectorTail"
```

---

## 6. Docker / Docker Compose

[Dockerfile](../../Dockerfile) と [docker-compose.yml](../../docker-compose.yml) による環境では、ランタイム一式がコンテナイメージ内に閉じ込められ、データはホスト側バインドマウント（`./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes`）に永続化されます。

### パターン A：ホスト側データを残したままコンテナのみ停止・削除する

```bash
# docker-compose.yml があるディレクトリで実行:
docker compose down
```

`stop_grace_period: 90s` により安全停止したあと、コンテナとネットワークのみを削除し、ホスト上の `./servers`・`./backups`・`./data`・`./logs`・`./java_runtimes`・`.env` はそのまま残します。

### パターン B：コンテナ・イメージ・ボリューム・ホスト側データを含め完全削除する

```bash
# 1. （任意）残したい ./servers・./backups・./data・.env を事前に退避。

# 2. コンテナ、ネットワーク、ボリューム、ローカルビルド済みイメージをまとめて削除:
docker compose down -v --rmi local --remove-orphans

# 3. ディスク容量を回収したい場合はビルドキャッシュも削除（任意）:
# docker builder prune

# 4. Compose 配置ディレクトリとバインドマウントデータを削除（コンテナ権限によっては sudo が必要）:
cd ..
rm -rf SectorTail
```

---

## 7. Android Termux（実験的対応）

[setup-termux.sh](../../setup-termux.sh) で導入し、`start-termux-prod.sh` / `start-termux-dev.sh` / `start-termux.sh` で運用している環境の手順です:

```bash
# 1. 実行中の Termux セッションで Ctrl+C を押してバックエンド・フロントエンドを停止する。
#    残存プロセスが無いか確認:
pgrep -af "startup_supervisor|uvicorn|next" || true

# 2. （任意）必要なワールドやバックアップを共有ストレージへ退避:
# termux-setup-storage
# cp -r ~/SectorTail/servers ~/SectorTail/backups ~/SectorTail/data ~/storage/downloads/sectortail-backup/

# 3. 配置ディレクトリを削除:
cd ~
rm -rf ~/SectorTail
```

補足: Termux 環境では [backend/requirements-termux.txt](../../backend/requirements-termux.txt) の依存ライブラリを Termux システム Python へ導入し、`pkg` で `openjdk-*`・`nodejs-lts`・`7zip` を入れているため、他用途で使わない場合のみ手動で `pkg uninstall ...` を実行してください。再構築や起動不調時の切り分けは [トラブルシューティング・FAQ](troubleshooting-and-faq.md) も参照してください。
