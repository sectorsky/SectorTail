# SectorTail v0.0.4 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.4 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. テスト方針と証跡基準

本計画書は **SectorTail `v0.0.4`** における自動テストおよび手動検証ゲートを定義します。すべての検証結果は、ローカル実コマンドで直接確認した実績（`[Verified]`）と、Windows CI・Docker デーモンビルド・実機再起動・タグ発行後ワークフローに依存する未検証項目（`[Unverified]` / `[Human]`）を明確に区別して記録します。

---

## 2. `v0.0.4` で追加・拡充した自動テスト網羅範囲

1. **[`frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx`](../../../frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx)**（`5` 件）:
   - `ReauthModal` 未マウント状態で `withReauth` が呼ばれた際、永久待機せず即座に元の `403` エラーで拒否されることを検証。
   - `/admin/update` 一連の再認証フロー（`UpdateConfirmModal` → `403 i18n:auth.reauth_required` → `document.body` Portal 上の `z-[10020]` で `ReauthModal` が `z-[10000]` より前面に描画され、認証完了まで `setSystemRestarting(true)` が呼ばれないこと → パスワード送信後 `POST /system/update/apply` が再試行され `202` で `setSystemRestarting(true)` 化・確認モーダル終了・`UpdateRestartOverlay` `z-[10001]` 表示へ遷移すること）を検証。
   - キャンセルボタン・`Escape` キー・背景クリックによる `ReauthModal` 中断時に `ReauthCancelledError` が送出され、赤エラー トーストが一切出ず `UpdateConfirmModal` が操作可能状態へ復帰することを検証。
   - `phase === 'running'` のポーリング中に高速再起動で `{ status: 'idle' }` が返った場合、`restarting` フェーズへ遷移して `checkSystemHealth` を呼ぶことを検証。
   - `UpdateRestartOverlay` が `verify_checksum` をステージ 2、`auto_rollback` をステージ 3 に維持し、`update.progress.auto_rolling_back_notice` を表示することを検証。
2. **[`backend/tests/test_system_update.py`](../../../backend/tests/test_system_update.py)**（`test_online_update_sync_running_state_and_concurrent_start_guard` 追加・計 `8` 件）:
   - 過去の `"failed"` 状態が残存する条件下で `check_for_updates` 待機中に 2 並列で `POST /api/system/update/apply` を送信し、`[202, 409]` で排他制御されることおよび `202` 応答時点で即座に `status="running"`, `error=None` へ初期化されることを検証。
3. **[`backend/tests/test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py)**（`7` 件）:
   - `recover-admin.sh` と `recover-admin.bat` のラッパー内容検査を追加し、`bash -n recover-admin.sh` を `if os.name != "nt":` 配下へ移設して GitHub Actions `windows-latest` の WSL スタブ失敗を解消。

---

## 3. リリース前必須検証マトリックス

| 検査カテゴリ | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期検査** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | Exit `0`、`version=0.0.4`、全 9 対象一致 | 全環境 |
| **Backend Lint ＆ 全テスト** | `ruff check backend scripts`、`.venv` Python `3.15.0`、クリーン環境 Python `3.12.16` で `pytest -W default backend/tests` | Exit `0`、全 `754` 件合格 | Linux / Windows CI |
| **Python 脆弱性監査** | `uvx pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements*.txt` | Exit `0`、`No known vulnerabilities found` | 全環境 |
| **静的コンプライアンス一式** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `check_docs_sync.py --check-git-diff origin/main` | 全 Exit `0`、リンク切れ・片側差分 `0` | リポジトリ全体 |
| **Shell 構文 ＆ Compose** | 主要 `9` 本の `bash -n` ＋ `docker compose config --quiet` | Exit `0` | Linux / Docker |
| **Frontend CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | Exit `0`、Vitest `48` 件＋E2E `4` 件合格、High/Critical CVE `0`、ライセンス不備 `0` | Linux / Windows CI |
| **配布 ZIP ドライラン** | `services.update_archive.build_release_archive` による `SectorTail-v0.0.4.zip` 検証 | ルート `SectorTail-v0.0.4/`・必須ファイル完備・`backend/tests/` や `docs/release/` 非混入 | Linux / Windows |

---

## 4. 実機・公開基盤制約に伴う未検証境界

- 稼働中 Docker デーモン上でのフルイメージビルド（`docker build -t sectortail:ci-test .`）（GitHub Actions `security-and-container` で検証）。
- Windows 実機ランナー（`windows-latest` Python `3.11`/`3.13`、Node `20.18`/`22`、`recover-admin.bat`、`start-windows-*.bat`）および Android Termux 実機確認。
- CLI／インストーラ／Docker 経由で `v0.0.4` へ更新後のステージング環境での `/admin/update` 実ブラウザ疎通テスト、および `v0.0.4` タグ発行による `.github/workflows/release.yml` 5 アセット自動公開確認。
