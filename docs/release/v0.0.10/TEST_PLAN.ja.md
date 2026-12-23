# SectorTail v0.0.10 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.10 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.10` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_automation_triggers.py`](../../../backend/tests/test_automation_triggers.py)**: 発生 1 件につき 1 回の実行、複数イベントの OR、一定時間内の「A かつ B」、状態の変化、連鎖の上限、入力検証。
- **[`test_automation_migration.py`](../../../backend/tests/test_automation_migration.py)**: すべての変換規則、履歴と権限の維持、2 回目の起動、失敗時の全取り消し。
- **[`test_automation_notification_modes.py`](../../../backend/tests/test_automation_notification_modes.py)**: 成功・失敗・見送り・承認・アプリ内通知・バックアップに対する 3 つの設定。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.10` が `0.0.9` より新しいと判定されること、同期で旧スケジューラーのソースが除去されること、スナップショットから復元できること。
- **[`AutomationEditorAndList.test.tsx`](../../../frontend/src/__tests__/AutomationEditorAndList.test.tsx)**・**[`runNextBuildCleanup.test.ts`](../../../frontend/src/__tests__/runNextBuildCleanup.test.ts)**: 編集画面、一覧、開発用の型情報の破棄。
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: クエリ付きの転送、イベントから履歴・通知まで、スマートフォン幅の表示。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブと展開物の `next build` | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`・`v0.0.9` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データが保たれる |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- Android Termux、実際の Minecraft サーバー、Discord への送信。
- タグ `v0.0.10` での `release.yml` と公開アセット。
