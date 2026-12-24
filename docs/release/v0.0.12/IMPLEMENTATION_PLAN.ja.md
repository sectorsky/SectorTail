# SectorTail v0.0.12 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.12 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.12`** では、サーバーに詳しくない人でも迷わないよう、機能を減らさずに全画面を作り直しました。あわせて、サーバーグループ、自動バックアップの拡充、友達を呼ぶための案内を追加しました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.12"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `origin/main`（`v0.0.11`）→ `dev`（`v0.0.12` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.11` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **移動のしかた ([`navConfig.ts`](../../../frontend/src/components/layout/navConfig.ts)、[`ServerWorkspaceLayout.tsx`](../../../frontend/src/components/server/workspace/ServerWorkspaceLayout.tsx))**: 行き先を 5 つに整理し、サーバー内のタブと、スマホの下部タブバーを追加しました。URL は変わりません。
- **はじめの操作 ([`CreateServerModal.tsx`](../../../frontend/src/components/server/CreateServerModal.tsx))**: 3 つの質問でサーバーを作成できます。エラー時の自動再起動と自動バックアップは、最初から選ばれています。
- **サーバーグループ ([`server_group_service.py`](../../../backend/services/server_group_service.py)、[`server_group_runner.py`](../../../backend/services/server_group_runner.py)、[`automation_scope.py`](../../../backend/services/automation_scope.py))**: いっしょに使うサーバーを順番に起動・停止・再起動できます。グループ専用のオートメーションもあります。
- **遊び終わったらバックアップ ([`play_time.py`](../../../backend/services/automation_engine/play_time.py))**: 新しい条件「前回の成功から遊ばれた時間」により、電源をこまめに切る環境でも自動で保存します。
- **友達を呼ぶ ([`public_ip_service.py`](../../../backend/services/public_ip_service.py))**: 相手が使える接続先を示します。家の IP アドレスは、ルーターから分からない場合だけ外部サービスに問い合わせます。オフにもできます。
- **面と書体 ([`globals.css`](../../../frontend/src/app/globals.css))**: 両テーマで面の境界をはっきりさせ、文字を大きくし、和文書体を同梱しました。
- **データベース**: 初回起動時に、テーブル 1 個とカラム 5 個を追加します。`v0.0.11` からの更新では、既存データを変換しません。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/server_group_*.py`, `automation_scope.py`, `lifecycle_guard.py`, `routers/server_groups.py` | サーバーグループ、一括操作、グループのオートメーション |
| `backend/services/public_ip_service.py`, `dashboard_guide_service.py`, `ui_preferences_service.py`, `automation_engine/play_time.py` | 家の IP アドレス、ホームの案内、表示の設定、遊ばれた時間 |
| `frontend/src/app/`, `components/`, `hooks/`, `app/fonts/` | 作り直した画面、共通部品、同梱書体 |
| `backend/tests/test_server_group*.py`, `test_play_time_backup.py`, `test_public_ip_lookup.py`, `test_system_update.py`、フロントエンドの新しいテスト 17 ファイル | 新機能、更新、画面の回帰テスト |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.12/` | 日英文書 |
