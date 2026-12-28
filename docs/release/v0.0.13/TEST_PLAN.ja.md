# SectorTail v0.0.13 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.13 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.13` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_import_batch_upload.py`](../../../backend/tests/test_import_batch_upload.py)**: まとめ送り、分割、再開、変更されたファイルと読めないファイル、安全でないパスと名前、空き容量、取り消し、Windows の名前、以前の版で始めた取り込み。
- **[`folderUpload.test.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/__tests__/folderUpload.test.ts)**・**[`StartupHealthGate.test.tsx`](../../../frontend/src/__tests__/StartupHealthGate.test.tsx)**: 集計、1 回の量、再試行、一時停止、接続の確認画面。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.13` が `0.0.12` より新しいと判定されること、同期とロールバックでサーバーと受信途中の取り込みに触れないこと。
- **[`test_ci_workflows.py`](../../../backend/tests/test_ci_workflows.py)**: CI が結果を再利用する条件、リリースが全件 CI を待つこと。
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: 実際のブラウザでのフォルダの取り込み、ダイアログの先頭のボタンの余白。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| 時計の刻みを Windows と同じ粗さにした取り込みのテスト | 終了コード `0` |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブと展開物の `next build` | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`〜`v0.0.12` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データが保たれる |
| 10 万ファイルと 20 GB の 1 ファイルの取り込み | 生存確認が 1 秒以内に応答し、内容が一致する |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- スマホ実機、Firefox、Safari、OS のフォルダ選択画面。
- タグ `v0.0.13` での `release.yml` と公開アセット。
