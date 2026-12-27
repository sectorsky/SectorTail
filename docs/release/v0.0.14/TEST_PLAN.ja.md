# SectorTail v0.0.14 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.14 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.14` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_file_uploads.py`](../../../backend/tests/test_file_uploads.py)**、**[`uploadJob.test.ts`](../../../frontend/src/__tests__/uploadJob.test.ts)**、**[`fileUploads.test.tsx`](../../../frontend/src/__tests__/fileUploads.test.tsx)**: 同じ名前のファイル、配置と取り消し、稼働中のサーバー、再開、権限、リンク。
- **[`test_import_recovery.py`](../../../backend/tests/test_import_recovery.py)**、**[`ImportServerFields.test.tsx`](../../../frontend/src/__tests__/ImportServerFields.test.tsx)**: 失敗・中断した取り込み、圧縮ファイルの再開、バージョンの判定。
- **[`test_server_removal.py`](../../../backend/tests/test_server_removal.py)**、**[`serverDeletion.test.ts`](../../../frontend/src/__tests__/serverDeletion.test.ts)**: 裏での削除、失敗、再起動、返事が失われた場合。
- **[`test_server_group_processes.py`](../../../backend/tests/test_server_group_processes.py)**、**[`test_server_group_operations.py`](../../../backend/tests/test_server_group_operations.py)**: 実際のプロセスとポートでの再起動、混んでいるデータベース、途中で始まるバックアップ。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.14` が `0.0.13` より新しいと判定されること、同期とロールバックでサーバーと受信途中のファイルに触れないこと。
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: 実際のブラウザでのファイルとフォルダの送信、同じ名前のファイル、通信断。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| 時計の刻みを Windows と同じ粗さにした、送信と取り込みのテスト | 終了コード `0` |
| Windows 版 Python での `pytest` | 製品に原因のある失敗がない |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブ、展開物の `next build`、`Dockerfile` のフロントエンド工程 | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`〜`v0.0.13` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データが保たれる |
| 30 万ファイルと、非常に大きな 1 ファイルの送信 | 内容が一致し、ほかのリクエストにも応答する |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- スマホ実機、Firefox、Safari、Android Termux。
- タグ `v0.0.14` での `release.yml` と公開アセット。
