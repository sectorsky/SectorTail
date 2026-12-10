# SectorTail v0.0.2 リリース判定 (Go / No-Go) チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.2 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要と最終判定ルール

- **対象バージョン**: `0.0.2`（[`data/app-info.json`](../../../data/app-info.json) のみで管理） / **リリースタグ**: `v0.0.2`（通常の Latest Release）
- **運用ルール**: 最終編集後にすべての `[Automated]` ゲートをグリーンで通過させてから `dev` → `main` のマージおよび `v0.0.2` タグ作成を行います。実ホスト権限や GitHub Web 操作が必要な項目は `[Human]` として明確に分離します。

---

## 2. Gate 1 — バージョン SSOT・依存関係・法的コンプライアンス

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.2` へ更新して `sync-app-info.js` を実行済み。`python3 scripts/check_app_info_sync.py` で全 9 対象の一致（`version=0.0.2`）を確認。
- [x] `[Automated]` [`tunnel_binary_service.py`](../../../backend/services/tunnel_binary_service.py)・[`upnp_service.py`](../../../backend/services/upnp_service.py)・[`catalog_providers.py`](../../../backend/services/catalog_providers.py) の HTTP `_USER_AGENT` を固定文字列から `APP_VERSION` 動的参照へ統一。
- [x] `[Automated]` `python3 scripts/check_spdx.py` が全対象ファイルで `SPDX-License-Identifier: GPL-3.0-or-later` と著作権表記を確認済み。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt`・`backend/requirements-termux.txt`）および `npm audit --audit-level=high` で High/Critical 脆弱性ゼロ、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認。
- [x] `[Automated]` 変更コード・スクリプト・文書内に外部サーバー管理ツール名や比較表現の記載ゼロを確認。

---

## 3. Gate 2 — Ubuntu `systemd` 権限分離・セキュリティ・他 OS 互換

- [x] `[Automated]` [`deploy/sectortail.service`](../../../deploy/sectortail.service) が `User=sectortail`、`Group=sectortail`、`UMask=0027`、`KillMode=mixed`、`TimeoutStopSec=120`、`LimitNOFILE=65536`、`ProtectSystem=strict`、`ProtectHome=yes`、`PrivateTmp=yes`、`NoNewPrivileges=yes`、空 `CapabilityBoundingSet=`、`CacheDirectory=sectortail`（`0750`）を備え、すべての `Environment=` を `EnvironmentFile=-/opt/sectortail/.env` より前に配置。
- [x] `[Automated]` 旧 `deploy/sectortail-backend.service`・`deploy/sectortail-frontend.service` を削除し、自己更新／ロールバック時のクリーン掃除対象（`CLEAN_SYNC_DIRS` へ `deploy`、`CLEAN_SYNC_EXTENSIONS` へ `.service`）へ統合。
- [x] `[Automated]` [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) が `/home`・`/root`・`/run/user` 対象パスおよび `.env` パス、ホーム配下ランタイム（`nvm`/`pyenv`）、`1024` 未満ポートを事前拒否し、`/var/cache/sectortail` 事前作成・拡張子なしバイナリ `+x` 保持型 `--fix-permissions`（`u+rwX,g+rX,g-w,o-rwx`）・安全コード同期・コピー型 `--migrate-from`・drop-in 含む `--uninstall` を実装済み。
- [x] `[Automated]` [`rollback.sh`](../../../rollback.sh) がサービス稼働中の実行を防止し、`root` 実行時に無限再帰ガード付きで所有者へ権限降格することを検証。
- [x] `[Automated]` [`backend/database.py`](../../../backend/database.py) が POSIX 環境の SQLite `.db`・`-wal`・`-shm` をレース安全に `0600` 固定し、Windows・Termux・Docker Compose（`docker compose config --quiet`）・Ubuntu 開発スクリプトの互換性を維持。

---

## 4. Gate 3 — テストスイート・日英同期・配布アーカイブ検証

- [x] `[Automated]` `ruff check backend scripts` エラーゼロ、`.venv/bin/python -m pytest -W default backend/tests` および `release.yml` 同等クリーン環境 Python `3.12.16` 双方で全 `736` 件パス（[`test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py)・[`test_dashboard.py`](../../../backend/tests/test_dashboard.py) 含む）。
- [x] `[Automated]` フロントエンドの `npm ci`、`npx tsc --noEmit`、`npm run lint`、`npm run test:unit`（13 ファイル / 35 件）、`npm run build`、`npm run sbom` すべて正常終了。
- [x] `[Automated]` `check_config.py`・`check_comments.py --strict`・`check_i18n.py`・`check_design.py`・`check_docs_sync.py --strict --require-full-tree`・および PR 差分想定 `check_docs_sync.py --check-git-diff origin/main` すべてエラーゼロ。
- [x] `[Automated]` ローカルでの `SectorTail-v0.0.2.zip` ドライラン生成・検証成功（`backend/tests/` と `docs/release/` の除外を確認済み）、不要な作業ツリー副作用・`dist/` 残存ゼロ。

---

## 5. Gate 4 — GitHub PR・タグ発行・公開後の人間確認項目

- [ ] `[Human]` GitHub Desktop から `dev` ブランチへコミット＆プッシュし、`main` 向け Pull Request の全チェック（`Backend` の `--check-git-diff origin/main`、`Frontend`、`lint`、`design-lint`）が緑になることを確認する。
- [ ] `[Human]` `dev` を保持したまま `main` へマージし、ローカル `main` を同期して注釈付きタグ `v0.0.2` を作成・プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による 5 アセット（`SectorTail-v0.0.2.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `.python.sbom.cdx.json`, `.node.sbom.cdx.json`）生成、リリースノート整備、**Latest** 指定、および実機での `sudo bash install-ubuntu-service.sh`・`/admin/update` 疎通を確認する。
