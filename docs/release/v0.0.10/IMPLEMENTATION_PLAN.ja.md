# SectorTail v0.0.10 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.10 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.10`** では、スケジューラーを **オートメーション**（トリガー・条件・アクション）へ再設計し、通知センターの表示をオートメーションごとに設定できるようにしました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.10"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `origin/main`（`v0.0.9`）→ `dev`（`v0.0.10` リリース候補）。
- **アップグレード境界**: `v0.0.8`・`v0.0.9` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **イベントトリガー ([`event_dispatcher.py`](../../../backend/services/automation_engine/event_dispatcher.py))**: 登録したイベントの発生 1 件につき 1 回だけ実行します。`state.changed` は条件が成立へ変わったときに 1 回実行します。
- **条件 ([`condition_eval.py`](../../../backend/services/automation_engine/condition_eval.py))**: 状態と「直近 N 秒以内にイベントが発生した／していない」を AND / OR / 否定で組み合わせます。
- **通知センターの設定 ([`notification_service.py`](../../../backend/services/notification_service.py))**: `always`・`on_error`・`none` から選びます。実行履歴、ログ、Discord 送信には影響しません。
- **データ移行 ([`automation_migration.py`](../../../backend/services/automation_migration.py))**: 初回起動時に、設定・履歴・承認・権限・委任ルールを 1 トランザクションで変換します。
- **画面と API**: `/admin/automation`、`/servers/[id]/automation`（各 `/test`）、`/api/automations`。旧画面の 4 URL は v0.1.0 まで HTTP 307 で転送します。
- **更新の安全性 ([`run-next.js`](../../../frontend/scripts/run-next.js))**: 開発サーバーが残した型情報を本番ビルド前に破棄します。残っていると削除済みの画面を参照し、アプリ内更新が失敗します。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/automation_engine/`, `automation_service.py`, `automation_migration.py`, `routers/automations.py` | 新しいエンジン、移行処理、API |
| `frontend/src/components/automation/`, `frontend/src/lib/automation/`, `next.config.js` | 新しい一覧・編集・テスト画面と転送 |
| `backend/tests/test_automation_*.py`, `test_system_update.py`, `AutomationEditorAndList.test.tsx`, `runNextBuildCleanup.test.ts`, `smoke.spec.ts` | トリガー、移行、通知、更新、画面の回帰テスト |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.10/` | 日英文書 |
