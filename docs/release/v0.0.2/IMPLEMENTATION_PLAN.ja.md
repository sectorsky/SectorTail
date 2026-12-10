# SectorTail v0.0.2 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.2 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.2`** は `v0.0.1` ベースライン（[`docs/release/v0.0.1/`](../v0.0.1/FINAL_RELEASE_AUDIT.ja.md)）を土台として、**Ubuntu / Linux 向けの最小権限専用システムユーザー（`sectortail`）常駐実行** と、カーネル・ファイルシステム境界を分離した **単一ハードニング済み `systemd` ユニット**（[`deploy/sectortail.service`](../../../deploy/sectortail.service)）を導入しつつ、Windows・Docker Compose・Android Termux（実験的対応）・Ubuntu ローカル開発スクリプトの互換性を 100% 維持するリリースです。

- **正本メタデータ (SSOT: [`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.2"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較基準**: `origin/main` (`v0.0.1`) → `dev`（`v0.0.2` リリース候補）。
- **Linux 固有パス非ハードコード原則**: アプリケーション本体（`backend/`, `frontend/`, `scripts/`）には `/opt/sectortail` や `/var/cache/sectortail` 等の OS 固有パスを直接埋め込まず、`.env` とプロジェクトルート相対解決のみを維持しています。

---

## 2. 実装済みアーキテクチャおよび技術変更点

### 2.1 専用非特権ユーザーおよび単一ハードニング済み `systemd` ユニット
1. **旧 2 ユニット構成の統合**: 旧 `deploy/sectortail-backend.service` と `deploy/sectortail-frontend.service` を廃止し、`User=sectortail` / `Group=sectortail` 配下で [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py)（`--ensure-build`）を監視実行する単一ユニット [`deploy/sectortail.service`](../../../deploy/sectortail.service) を新設しました。
2. **環境変数の上書き優先順制御**: 既定の `Environment=` 行（`HOME`, `PYTHONUNBUFFERED`, `NODE_ENV`, `APP_DEBUG`, `HOST`, `PORT`, `FRONTEND_PORT`, `PIP_CACHE_DIR`, `NPM_CONFIG_CACHE`, `XDG_CACHE_HOME`）をすべて **`EnvironmentFile=-/opt/sectortail/.env` より前に配置** し、運用者が `.env` に書いた上書き値が `systemd` 上で確実に優先されるようにしました。
3. **停止制御とリソース上限**: `KillMode=mixed`、`TimeoutStopSec=120`、`LimitNOFILE=65536`、`Restart=on-failure`、`RestartForceExitStatus=42`、`RestartSec=5`、`UMask=0027` を設定し、あわせて [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) の非コンテナ停止待機上限 `be_stop_timeout` を `45.0` 秒へ引き上げました（バックエンド `45s`＋フロントエンド `20s`＝最大 `65s` ≪ `120s`）。
4. **JVM JIT・`psutil` 互換ハードニング**: `NoNewPrivileges=yes`、空 `CapabilityBoundingSet=` / `AmbientCapabilities=`、`ProtectSystem=strict`、`ProtectHome=yes`、`PrivateTmp=yes`、`ReadWritePaths=/opt/sectortail`（＋検証済み `.env` 外部パス）、`CacheDirectory=sectortail`（`0750`）、`ProtectKernel*` / `ProtectControlGroups` / `ProtectClock` / `ProtectHostname` / `PrivateDevices` / `RestrictSUIDSGID` / `RestrictRealtime` / `LockPersonality`、`RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK`、`SystemCallArchitectures=native` を適用し、JIT 実行や監視と衝突する `MemoryDenyWriteExecute`・`ProcSubset=pid` は除外しました。

### 2.2 冪等 `systemd` インストーラ (`install-ubuntu-service.sh`)
- **事前境界検査・エラー防御**:
  - `--dir`・`--in-place`・`.env` パス項目（`SERVERS_DIR`, `BACKUP_DIR`, `JAVA_DIR`, `DATA_DIR`, `LOG_DIR`, `BACKUP_ALLOWED_LOCAL_ROOTS`, `DATABASE_URL`）が `/home`・`/root`・`/run/user` 配下を指す場合は `ProtectHome=yes` 違反として終了コード `2` で拒否し、全親ディレクトリの `sectortail` 進入権限（`+x`）も検査します。
  - `python3` / `node` / `npm` の `readlink -f` 実体パスが `/home`・`/root`・`/run/user` 配下にあるユーザーホーム内ツールチェーン（`nvm`, `pyenv` 等）を終了コード `3` で早期拒否し、`sectortail` からの実行可否も確認します。
  - `1024` 未満の特権ポート指定を終了コード `2` で拒否し、Nginx / Caddy リバースプロキシ構成へ誘導します。
- **安全なコード同期・コピー移行・非破壊パーミッション整備**:
  - ビルド前に `/var/cache/sectortail/{pip,npm,xdg}`（`0750`, `sectortail:sectortail`）を作成し、同一キャッシュ・`sectortail` 権限で `.venv` / `npm ci` / `npm run build` を実行します。
  - 配置先ルート全体への無差別 `rsync --delete` は行わず、廃止済み `deploy/sectortail-{backend,frontend}.service` のみを明示削除してユーザー資産・生成物を保護します。
  - `--migrate-from <old_dir>` は移行元 `.env` の旧パス／ホームパス参照を検査（終了コード `4`）、旧ユニット停止および稼働中プロセス非存在を確認した上で元環境を消さずコピー移行し、SQLite DB は Python `sqlite3` オンライン `.backup()` で WAL 整合複製します。
  - `--fix-permissions` は `.venv/bin/*`・`node_modules/.bin/*`・`java_runtimes/*/bin/java`・`jspawnhelper`・`bedrock_server`・`data/tunnels/bin/*` 等の拡張子なしバイナリの `+x` を保持する相対指定 `chmod -R u+rwX,g+rX,g-w,o-rwx` を適用後、`.sh` への `+x` 付与と `.env*`・`data/initial_admin_password.txt`・`data/sftp_host_key`・`data/tunnels/runtime/*`・`data/*.db*` の `0600` 固定を行います。
  - `--uninstall`（任意で `--remove-user` 併用）は `sectortail.service`・旧ユニット・`/etc/systemd/system/*.service.d` drop-in・`/var/cache/sectortail` を削除しつつサーバーデータを保持します。

### 2.3 起動・ロールバック・DB 権限・自己更新整合
- [`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh): `--install-systemd` 指定時、`/home`・`/root`・`/run/user` 配下からの実行なら `--in-place` を付けず `/opt/sectortail` 導入として [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) へ安全委譲します。
- [`setup-ubuntu.sh`](../../../setup-ubuntu.sh): `install-ubuntu-service.sh` へ `+x` を付与し本番常駐コマンドを案内しつつ、既存の開発／フォアグラウンド構築手順を維持しています。
- [`rollback.sh`](../../../rollback.sh): `sectortail.service` 等が稼働中ならオフライン破損防止のため実行を停止案内付きで拒否し、`root` 実行時にはディレクトリ所有者へ自動降格する 3 重の再帰防止ガード（`SECTOR_TAIL_ROLLBACK_PRIV_DROPPED`、非 root 所有 UID 確認、実効 UID 不一致確認）を備えました。
- [`backend/database.py`](../../../backend/database.py): POSIX 環境のローカル SQLite `.db`・`-wal`・`-shm` を `0600` に制限する `_resolve_sqlite_db_path()` とレース耐性のある `_enforce_sqlite_file_permissions()` を実装し、`aiosqlite` 互換の `cursor.fetchall()` により `_set_sqlite_pragma` および `init_db()` から呼び出します。
- [`backend/services/update_archive.py`](../../../backend/services/update_archive.py) / [`scripts/rollback_update.py`](../../../scripts/rollback_update.py): `APP_CODE_FILES` へ `install-ubuntu-service.sh`、`CLEAN_SYNC_DIRS` へ `deploy`、`CLEAN_SYNC_EXTENSIONS` へ `.service` を追加しました。
- SSOT 連動整理: [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py)・[`upnp_service.py`](../../../backend/services/upnp_service.py)・[`catalog_providers.py`](../../../backend/services/catalog_providers.py) の `_USER_AGENT` を `APP_VERSION` 連動化し、`data/app-info.json` を `0.0.2` へ更新、派生マニフェスト・[`CHANGELOG.md`](../../../CHANGELOG.md) / [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md)（`## [0.0.2] - 2026-12-10`）・日英ガイド・`docs/release/v0.0.2/` を整備しました。

---

## 3. リリース対象ファイル一覧

| ファイル / 領域 | 種別 | `v0.0.2` における役割 |
|---|---|---|
| [`deploy/sectortail.service`](../../../deploy/sectortail.service) | 新規作成（旧 2 ユニット削除） | 統合・ハードニング済み単一 `systemd` ユニット雛形 |
| [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) | 新規作成 | Ubuntu 専用ユーザー・キャッシュ・移行・権限修復・解除用インストーラ |
| [`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`rollback.sh`](../../../rollback.sh) | 変更 | ホーム境界配慮済み `--install-systemd` 委譲、`+x` 付与、安全な権限定降格 |
| [`backend/database.py`](../../../backend/database.py), [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py) | 変更 | POSIX SQLite `0600` 固定、非コンテナ停止待機上限 `45s` |
| [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`scripts/rollback_update.py`](../../../scripts/rollback_update.py) | 変更 | 自己更新／ロールバック対象への `install-ubuntu-service.sh` 追加と旧 `.service` 掃除 |
| [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py), [`upnp_service.py`](../../../backend/services/upnp_service.py), [`catalog_providers.py`](../../../backend/services/catalog_providers.py) | 変更 | `APP_VERSION` 連動 `_USER_AGENT` |
| [`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) | 新規作成 | 8 件のユニット定義・シェルガード・バイナリ権限・アーカイブ自動テスト |
| [`data/app-info.json`](../../../data/app-info.json) ＋ 同期先 ＋ 日英文書 ＋ `docs/release/v0.0.2/*` | 変更 / 新規作成 | `0.0.2` SSOT 更新、リリース手順、およびコア 6 ペア監査文書一式 |
