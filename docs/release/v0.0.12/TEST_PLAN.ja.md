# SectorTail v0.0.12 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.12 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.12` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_server_groups.py`](../../../backend/tests/test_server_groups.py)**・**[`test_server_group_operations.py`](../../../backend/tests/test_server_group_operations.py)**・**[`test_server_group_automations.py`](../../../backend/tests/test_server_group_automations.py)**: グループの構成、順番、権限、途中での失敗、オートメーション。
- **[`test_play_time_backup.py`](../../../backend/tests/test_play_time_backup.py)**・**[`test_backup_runtime_rules.py`](../../../backend/tests/test_backup_runtime_rules.py)**: 遊ばれた時間、電源が切れた後の保存、残す数、フック。
- **[`test_public_ip_lookup.py`](../../../backend/tests/test_public_ip_lookup.py)**: 固定の宛先、上限、受け付けない応答、オフにする設定。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.12` が `0.0.11` より新しいと判定されること、同期で実行時データに触れずに以前の画面が置き換わること、スナップショットから元に戻ること、復元したデータベースにロールバックの完了が記録されること。
- **[`OverviewLayout.test.tsx`](../../../frontend/src/__tests__/OverviewLayout.test.tsx)**・**[`ServerPageNav.test.tsx`](../../../frontend/src/__tests__/ServerPageNav.test.tsx)**・**[`surfaceContrast.test.ts`](../../../frontend/src/__tests__/surfaceContrast.test.ts)**: 画面の配置、スマホのメニュー、両テーマのコントラスト。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| 時計の刻みを Windows と同じ粗さにした `pytest` | 終了コード `0` |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブと展開物の `next build` | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`・`v0.0.9`・`v0.0.10`・`v0.0.11` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データが保たれる |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- Android Termux、実際の Minecraft サーバー、実際のルーター、Discord への送信。
- タグ `v0.0.12` での `release.yml` と公開アセット。
