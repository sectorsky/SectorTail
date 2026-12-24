# SectorTail v0.0.11 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.11 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.11`** では、クラッシュ解析、自動起動の遮断、自動ワールドリセットを追加しました。あわせて、委任、バックアップ、起動ファイル保護のセキュリティ問題を修正しました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.11"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `origin/main`（`v0.0.10`）→ `dev`（`v0.0.11` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.10` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **クラッシュ解析 ([`crash_analysis_service.py`](../../../backend/services/crash_analysis_service.py))**: クラッシュレポートとログから、推定原因と、関与が疑われる Mod / プラグインを最大 3 件示します。
- **自動起動の遮断 ([`crash_guard_service.py`](../../../backend/services/crash_guard_service.py))**: クラッシュを繰り返すサーバーの自動起動・再起動を、手動で起動または解除するまで止めます。
- **自動ワールドリセット ([`engine.py`](../../../backend/services/world_reset/engine.py)、[`service.py`](../../../backend/services/world_reset/service.py))**: 予定時刻または次の起動直前にワールドをリセットします。事前にバックアップを作成し、失敗や中断があれば元に戻します。
- **Minecraft 26.1 以降のワールド保存形式 ([`layout.py`](../../../backend/services/world_reset/layout.py))**: 新旧の構成を判別し、判別できない場合は何も消去しません。
- **セキュリティ修正 ([`delegation_service.py`](../../../backend/services/delegation_service.py)、[`backup_scope.py`](../../../backend/services/backup_scope.py)、[`path_safety.py`](../../../backend/services/path_safety.py))**: 権限昇格、他サーバーのバックアップへのアクセス、起動ファイル保護の回避を防ぎます。
- **データベース**: 初回起動時に、テーブル 2 個とカラム 5 個を追加します。`v0.0.10` からの更新では、既存データを変換しません。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/world_reset/`, `routers/world_resets.py`, `crash_*_service.py`, `backup_scope.py` | 新しいエンジン、API、解析、アクセス制限 |
| `frontend/src/components/crash/`, `components/server/WorldResetScheduleSection.tsx`, `components/automation/tasks/WorldResetTaskNotes.tsx` | クラッシュの詳細、ワールドリセットの予定、アクション設定の画面 |
| `backend/tests/test_crash_analysis_and_guard.py`, `test_path_and_scope_boundaries.py`, `test_world_reset_*.py`, `test_system_update.py`, `CrashAnalysisAndGuard.test.tsx`, `WorldResetAutomation.test.tsx` | クラッシュ、セキュリティ境界、ワールドリセット、更新、画面の回帰テスト |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.11/` | 日英文書 |
