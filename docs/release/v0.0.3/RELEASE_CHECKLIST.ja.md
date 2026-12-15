# SectorTail v0.0.3 リリース判定 (Go / No-Go) チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.3 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. ゲート概要と判定ルール

- **対象バージョン**: `0.0.3`（[`data/app-info.json`](../../../data/app-info.json) のみで管理） / **リリースタグ**: `v0.0.3`（通常の Latest Release）
- **運用ルール**: 最終編集後にすべての `[Automated]` ゲートをグリーンで通過させてから `dev` のコミット・プッシュ、`dev` → `main` のマージ、および `v0.0.3` タグ作成を行います。実ホスト操作や GitHub UI 操作は完了まで `[Human]` として管理します。

---

## 2. ゲート 1 — バージョン SSOT・依存安全性・セキュリティ準拠

- [x] `[Automated]` [`data/app-info.json`](../../../data/app-info.json) を `0.0.3` へ更新して `sync-app-info.js` を実行済み。`python3 scripts/check_app_info_sync.py` で全 9 対象の一致（`version=0.0.3`, `GPL-3.0-or-later`）を確認。
- [x] `[Automated]` [`Dockerfile`](../../../Dockerfile) を EOL 済み `node:20-bookworm-slim` から `node:22-bookworm-slim` へ刷新済み（`test_docker_and_container_mode.py` 通過）。
- [x] `[Automated]` 全ソース・スクリプトで `python3 scripts/check_spdx.py`（`SPDX-License-Identifier: GPL-3.0-or-later`）を通過。
- [x] `[Automated]` `pip-audit`（`backend/requirements.txt` ＆ `backend/requirements-termux.txt`）および `npm audit --audit-level=high` で High/Critical 脆弱性 0 件、`node frontend/scripts/validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認。
- [x] `[Automated]` 管理者緊急回復における TTY `getpass` 必須化、平文 `--password` CLI/トリガー拒否、`0600` 一時パスワード＆SQLite WAL 所有権保護、マイクロ秒 `iat_us` 判定、および Console WebSocket 即時遮断（`4001`）を実装・検証。

---

## 3. ゲート 2 — ダウンロード耐障害性・複数インスタンス経路分離

- [x] `[Automated]` [`server_download.py`](../../../backend/services/server_download.py) ＆ [`server_download_jobs.py`](../../../backend/services/server_download_jobs.py) の再試行・タイムアウト・キャンセル API（`POST /api/servers/{id}/download/cancel`）・重複防止・起動時修復テストを通過（`test_server_download_resilience_and_cancel.py` / `ServerDownloadCancel.test.tsx`）。
- [x] `[Automated]` [`start-ubuntu-dev.sh`](../../../start-ubuntu-dev.sh)・本番スクリプト群・[`startup_supervisor.py`](../../../scripts/startup_supervisor.py)・[`deploy/sectortail.service`](../../../deploy/sectortail.service)・[`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh)・[`next.config.js`](../../../frontend/next.config.js)・[`api.ts`](../../../frontend/src/lib/api.ts) で `HOST`/`PORT` ＞ `.env APP_HOST`/`APP_PORT` ＞ `0.0.0.0`/`11443` を統一し、Next.js での `PORT` 誤参照を遮断済み（`test_ubuntu_systemd_service.py` / `nextConfigRewrites.test.ts`）。

---

## 4. ゲート 3 — 品質テスト・日英ドキュメント整合・配布 ZIP 検証

- [x] `[Automated]` `ruff check backend scripts` 通過、かつクリーン環境 Python `3.12.16`（`release.yml` 同等）でバックエンド `pytest` 全 `753` 件通過。
- [x] `[Automated]` フロントエンド `npm ci`、`npx tsc --noEmit`、`npm run lint`、`npm run test:unit`（`16 ファイル / 43 テスト`）、`npm run build`（`38` ルート）、`npm run sbom`、および Playwright E2E（`4 passed`）を通過。
- [x] `[Automated]` `check_config.py`・`check_comments.py --strict`・`check_i18n.py`・`check_design.py`・`check_docs_sync.py --strict --require-full-tree`・`--check-git-diff origin/main` を全 `52` 日英ペアで問題 0 件にて通過。
- [x] `[Automated]` 全 9 シェル `bash -n`・Windows バッチ CRLF 維持・`docker compose config --quiet`・ローカル `SectorTail-v0.0.3.zip` ドライラン（`838` ファイル、テスト・開発文書・`docs/release/` 除外確認済み）を通過し、不要な `dist/`・`next-env.d.ts` 残存ゼロ。

---

## 5. ゲート 4 — GitHub PR・タグ発行・公開後メンテナ確認

- [ ] `[Human]` GitHub Desktop で `dev` をコミット＆プッシュし、`main` 向け PR 上のすべての CI チェック（`Backend` Windows/Ubuntu Python `3.11`/`3.12`/`3.13`・`Frontend`・`Browser E2E Smoke`・`Dependency Security & Docker Build`・`lint`・`design-lint`・`--check-git-diff origin/main`）のグリーン通過を確認する。
- [ ] `[Human]` `dev` を保持したまま `main` へマージし、ローカル `main` を Pull して注釈付きタグ `v0.0.3` を作成・プッシュする。
- [ ] `[Human]` [`.github/workflows/release.yml`](../../../.github/workflows/release.yml) による 5 アセット（`SectorTail-v0.0.3.zip`, `.zip.sha256`, `SHA256SUMS.txt`, `.python.sbom.cdx.json`, `.node.sbom.cdx.json`）生成、リリースノート公開（**Latest** 有効化）、および実機での `./start-ubuntu-dev.sh` / `./recover-admin.sh`・`/admin/update` 疎通を確認する。
