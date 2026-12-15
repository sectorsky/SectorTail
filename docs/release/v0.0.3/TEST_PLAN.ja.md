# SectorTail v0.0.3 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.3 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的とエビデンス記録方針

本テスト計画書は **SectorTail `v0.0.3`** における自動テストおよび手動確認ゲートを定義します。すべての検査結果は実コマンドで観測された合格（`[Verified]`）と、Docker デーモン・Windows ランナー・実ホスト再起動・GitHub リリース公開に依存する未検証項目（`[Unverified]` / `[Human]`）を推測なく区別して記録します。

---

## 2. `v0.0.3` で追加・拡充した自動テストカバレッジ

1. **`backend/tests/test_server_download_resilience_and_cancel.py`**: 通知スロットリング、HTTP/2 優先＋IPv4・HTTP/1.1 フォールバック、接続・無進捗・全体タイムアウト、ZIP 破損掃除、重複開始 `409` ガード、`POST /api/servers/{id}/download/cancel`、サーバー削除時中断、起動時 `_reconcile_orphaned_job_notifications` を検証。
2. **`backend/tests/test_admin_emergency_recovery.py`**（7 件）: 直接設定・`0600` 一時パスワード発行、強度ポリシー検証、全 IP ロック解除、`token_invalid_before` ＋ `iat_us` 同一秒ログイン精度、一時パスワード期限切れ（`i18n:auth.recovery_password_expired`）、`--reset-mfa` / `--reset-passkeys` / `--reactivate` / `--create-admin` / `--no-password-reset`、複数インスタンス隔離（`--app-dir`、曖昧 `CWD` 終了 `2`、平文 `--password` 終了 `2`）、POSIX UID 不一致拒否（終了 `3`）、保護ホワイトリスト、起動時トリガー `RESET_ADMIN_REQUEST`、およびライブ Console WebSocket `4001` 切断を検証。
3. **拡張版 [`backend/tests/test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py)**（9 件）＆ **`test_docker_and_container_mode.py`**: [`deploy/sectortail.service`](../../../deploy/sectortail.service) の `Environment="APP_HOST=0.0.0.0"` / `APP_PORT=11443` 順序、[`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh) の `render_systemd_unit()`、起動スクリプト・スーパーバイザーのポート優先順位、全 9 シェル `bash -n`、および [`Dockerfile`](../../../Dockerfile) の `node:22-bookworm-slim` を検証。
4. **フロントエンド単体テスト群**:
   - `frontend/src/__tests__/ServerDownloadCancel.test.tsx`（3 件）: `ServerCard` / `NotificationCardItem` での即時キャンセルおよび `retry_endpoint` 再試行 UI を検証。
   - `frontend/src/__tests__/LoginRecoveryHelpModal.test.tsx`（2 件）: API 非通信・パス非開示の読み取り専用モーダル開閉および `Escape` キー動作を検証。
   - `frontend/src/__tests__/nextConfigRewrites.test.ts`（3 件）: `run-next.js` が注入する `PORT='3001'` を無視し `NEXT_PUBLIC_API_URL` ＞ `APP_PORT` ＞ `11443` で `/api/:path*` を解決することを検証。

---

## 3. リリース前必須検証ゲート一覧

| ゲート区分 | 実行コマンド | 必須達成条件 | 対象環境 |
|---|---|---|---|
| **SSOT 同期検査** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.3`、9 対象同期一致 | 全環境共通 |
| **Backend Lint・クリーン環境 Suite** | `ruff check backend scripts` およびクリーン環境 Python `3.12` `pytest -W default backend/tests` | Exit `0`、全 753 件通過 | Linux / Windows CI |
| **Python 依存脆弱性スキャン** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit -r backend/requirements*.txt` | Exit `0`、`No known vulnerabilities found` | 全環境共通 |
| **静的コンプライアンス検査一式** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | 全件 Exit `0`、PR 片側差分 0 | リポジトリ全体 |
| **シェル構文・Compose 検証** | 関連 POSIX シェル 9 本の `bash -n` ＋ `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`、Vitest 43 件 ＋ E2E 4 件通過、High/Critical CVE 0 件、ライセンス警告・エラー 0 件 | Linux / Windows CI |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive` による `SectorTail-v0.0.3.zip` 生成確認 | ルート接頭辞一致・必須ファイル収録・`backend/tests/` と `docs/release/` 除外 | Linux / Windows |

---

## 4. 実ホスト・公開後に依存する未検証境界

以下の項目は稼働中 Docker デーモン・Windows CI・実ホスト再起動・GitHub リリース公開を要するため追跡対象とします:
- 稼働中 Docker デーモン上でのフルイメージビルド（`docker build -t sectortail:ci-test .`、GitHub Actions `security-and-container` で検証）。
- Windows CI（`windows-latest` Python `3.11`/`3.13`, Node `20.18`/`22`, `recover-admin.bat`, `start-windows-*.bat`）および Android Termux 実機動作確認。
- ホスト上 `./start-ubuntu-dev.sh` / `/opt/sectortail` `systemd` の再起動後 `./recover-admin.sh` 実ログイン確認、ならびに `v0.0.3` タグ作成後の `.github/workflows/release.yml` 5 アセット自動生成確認。
