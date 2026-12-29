# SectorTail v0.0.16 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.16 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.16` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_backup_external_only.py`](../../../backend/tests/test_backup_external_only.py)**、**[`test_backup_destination_transfers.py`](../../../backend/tests/test_backup_destination_transfers.py)**: 別の場所だけへの保存、一部失敗と全失敗、やり直し、保存先の種類ごとの送受信。
- **[`test_backup_direct.py`](../../../backend/tests/test_backup_direct.py)**: 直接書き込みと、ワールドの保存の一時停止。
- **[`test_backup_remote_restore.py`](../../../backend/tests/test_backup_remote_restore.py)**、**[`test_backup_routes.py`](../../../backend/tests/test_backup_routes.py)**: 取り出し、照合、復元、API。
- **[`test_server_group_processes.py`](../../../backend/tests/test_server_group_processes.py)**: 実際のプロセスを使った、グループの定時の再起動。2 台目のポートには、閉じている途中の接続が 60 秒残ります。
- **[`test_server_start_restart_ports.py`](../../../backend/tests/test_server_start_restart_ports.py)**: 閉じている途中の接続と使用中のポートの区別、裏で続ける起動、お知らせ。
- **[`test_server_mods_modpack.py`](../../../backend/tests/test_server_mods_modpack.py)**: 2 種類の配布元の Modpack を別のディスクへ導入できることと、ディスクの空きが足りない場合。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.16` が `0.0.15` より新しいと判定されること、パッケージの導入が不要なこと、同期とロールバックでサーバー・バックアップ・`.env` に触れないこと。
- **[`backupLocation.test.ts`](../../../frontend/src/__tests__/backupLocation.test.ts)**、**[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: 保存する場所を選ぶ画面。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| Windows 版 Python での `pytest` | 製品に原因のある失敗がない |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブ、展開物の `next build`、`Dockerfile` のフロントエンド工程 | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`〜`v0.0.15` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データと設定が保たれる |
| 同じデータでの新旧の版の切り替え | どちらの版で作ったバックアップも一覧に残り、文書どおりに復元できる |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- 実際のアカウントでの Google Drive・OneDrive・Dropbox・S3 と、NAS。
- スマホ実機、Firefox、Safari、Android Termux。
- タグ `v0.0.16` での `release.yml` と公開アセット。
