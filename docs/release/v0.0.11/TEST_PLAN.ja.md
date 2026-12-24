# SectorTail v0.0.11 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.11 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.11` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_crash_analysis_and_guard.py`](../../../backend/tests/test_crash_analysis_and_guard.py)**: 推定原因、疑わしい Mod、遮断と解除、実際の子プロセスを使った再起動。
- **[`test_world_reset_engine.py`](../../../backend/tests/test_world_reset_engine.py)**: すべてのワールド構成、各段階での失敗と強制終了、バックアップと復元。
- **[`test_world_reset_automation.py`](../../../backend/tests/test_world_reset_automation.py)**: 予約、起動経路、排他、取りこぼした予定、権限、DB の更新。
- **[`test_path_and_scope_boundaries.py`](../../../backend/tests/test_path_and_scope_boundaries.py)**・**[`test_auth_session_hardening.py`](../../../backend/tests/test_auth_session_hardening.py)**: 起動ファイル、バックアップ保存先、委任、認証情報のリセット。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.11` が `0.0.10` より新しいと判定されること、同期で実行時データに触れずに新しいモジュールが追加されること、スナップショットから復元すると取り除かれること。
- **[`CrashAnalysisAndGuard.test.tsx`](../../../frontend/src/__tests__/CrashAnalysisAndGuard.test.tsx)**・**[`WorldResetAutomation.test.tsx`](../../../frontend/src/__tests__/WorldResetAutomation.test.tsx)**: クラッシュの詳細、遮断の解除、ワールドリセットの設定。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブと展開物の `next build` | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`・`v0.0.9`・`v0.0.10` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データが保たれる |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- Android Termux、実際の Minecraft サーバー、Discord への送信。
- タグ `v0.0.11` での `release.yml` と公開アセット。
