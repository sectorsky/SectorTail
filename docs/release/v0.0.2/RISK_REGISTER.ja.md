# SectorTail v0.0.2 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.2 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. サマリーリスク一覧表

| リスク ID | 分類 | 重大度 | 発生可能性 | 緩和策・統制 | ステータス |
|---|---|---|---|---|---|
| **R-02-01** | デプロイ / `systemd` | **High** | Medium | [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) が `/home`・`/root`・`/run/user`・`.env` パス・親ディレクトリ進入権限を事前拒否し、`start-ubuntu-prod.sh --install-systemd` がホーム配下実行を安全委譲 | 低減済み (`test_ubuntu_systemd_service.py`) |
| **R-02-02** | 実行ランタイム | **High** | Medium | `readlink -f` 検証により `nvm`/`pyenv` 等のホーム配下ツールチェーンをパッケージ導入前に早期検出・拒否（exit `3`） | 低減済み (`test_ubuntu_systemd_service.py`) |
| **R-02-03** | 権限 / 実行バイナリ | **Critical** | Medium | `--fix-permissions` で一律 `0640` を使わず相対指定 `u+rwX,g+rX,g-w,o-rwx` を採用し、JVM・Bedrock・venv・トンネルバイナリの `+x` を保護 | 低減済み (`test_ubuntu_systemd_service.py`) |
| **R-02-04** | DB / ロック競合 | **High** | Low–Med | `database._enforce_sqlite_file_permissions()` が WAL/SHM 回転時の `OSError` レースを無視し `cursor.fetchall()` を使用、`--migrate-from` は停止確認＋`sqlite3.backup()` 実行 | 低減済み (`pytest 735 passed`) |
| **R-02-05** | 停止制御 / データ保全 | **High** | Low–Med | `deploy/sectortail.service` で `KillMode=mixed`＋`TimeoutStopSec=120` とスーパーバイザー待機 `45s` を組み合わせワールド保存中の強制終了を防止 | 低減済み (`test_ubuntu_systemd_service.py`) |
| **R-02-06** | 復旧 / 権限降格 | **Medium** | Low | `rollback.sh` がサービス稼働中の誤実行を遮断し、3 重の再帰防止ガード付きでディレクトリ所有者へ権限降格 | 低減済み (`test_ubuntu_systemd_service.py`) |
| **R-02-07** | CI / 日英差分同期 | **Medium** | Low | `docs/ja/automation-and-monitoring.md` を同期し、`release-guide.{md,ja.md}` へ事前 `--check-git-diff origin/main` を組み込み | 低減済み (`origin/main` 比較検査済み) |
| **R-02-08** | 実ホスト / 外部環境 | **Medium** | Unknown | サンドボックス制約により `sudo`/PID 1 `systemd` 実稼働・Windows 実機 CI・Docker フルビルドは未実行 | `[Unverified]` (PR CI および実機確認待ち) |

---

## 2. 詳細リスク分析とロールバック保全策

### R-02-01・R-02-02: `ProtectHome=yes` およびホーム配下ツールチェーンの衝突
- **リスク内容**: Ubuntu 標準ホーム権限（`0750`）と `systemd` の `ProtectHome=yes` により `/home`・`/root`・`/run/user` はサービスから遮断されるため、同領域への配置や `nvm`/`pyenv` 依存のまま登録すると起動不能（`200/CHDIR` 等）になります。
- **対策**: [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) が導入変更前の事前検証段階で終了コード `2` / `3` により拒否し、[`start-ubuntu-prod.sh`](../../../start-ubuntu-prod.sh) もホーム配下呼び出し時は `--in-place` を付けず `/opt/sectortail` へ同期導入します。

### R-02-03・R-02-04: 拡張子なし実行バイナリの保護と SQLite WAL/SHM レース耐性
- **リスク内容**: 一般ファイルへの一律 `0640` 付与は `.venv/bin/*`・`node_modules/.bin/*`・`java`・`jspawnhelper`・`bedrock_server`・`cloudflared` を破壊し、SQLite の `-wal`/`-shm` 削除と `chmod` が競合すると例外の原因になります。
- **対策**: `apply_workspace_permissions()` は既存実行ビットを保持する `u+rwX,g+rX,g-w,o-rwx` に加え `.sh` の `+x` と秘密情報／`*.db*` の `0600` を個別適用し、[`backend/database.py`](../../../backend/database.py) 側も `except OSError: pass` で動的回転時の競合を安全に吸収します。

### R-02-06・R-02-08: 緊急ロールバック手順と未検証境界
- **復旧手順**: `v0.0.2` 適用後に問題が生じた場合は `sudo systemctl stop sectortail.service` で停止後に `sudo bash /opt/sectortail/rollback.sh`（自動で `root` → `sectortail` 降格実行）で復旧でき、`--migrate-from` 利用時も元ディレクトリをコピー保存したまま残すため即座に切り戻せます。実機 PID 1 `systemd` 起動・Windows 実機 CI・フル Docker ビルドは `[Unverified]` として記録しています。
