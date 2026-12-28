# SectorTail v0.0.15 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.15 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.15`** では、`.env` の設定の多くを、ファイルの編集や再起動なしに画面から変えられるようにしました。あわせて、気付かないうちに効いていなかった設定、ワールドの圧縮ファイルの取り込み、管理画面のポート開放を直しました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.15"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `v0.0.14` → `dev`（`v0.0.15` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.14` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **分類 ([`setting_registry.py`](../../../backend/core/setting_registry.py))**: すべての設定について、アプリ上で変えられるか、選べる範囲、管理者の本人確認が必要かを定めます。`.env` に残す設定には理由を付けます。
- **変更の適用 ([`runtime_settings.py`](../../../backend/services/runtime_settings.py))**: 変更した設定だけを `app_settings` に保存し、起動時と保存時に `.env` の値の上へ適用します。取り消すと元の値に戻ります。使えない保存値は無視します。`.env` には書き込みません。
- **API ([`settings.py`](../../../backend/routers/settings.py))**: `GET`・`PATCH /api/settings/runtime`。以前からある設定の API も、同じ保存先を使います。
- **画面 ([`RuntimeSettingField.tsx`](../../../frontend/src/components/admin/settings/RuntimeSettingField.tsx)、[`adminSettingsIndex.ts`](../../../frontend/src/lib/adminSettingsIndex.ts))**: 「全体の設定」と、ログインの安全の画面に、新たに 29 項目を追加しました。画面をまたぐ検索と、`.env` でだけ変えられる設定の一覧もあります。
- **効いていなかった設定の修正**: `METRICS_RETENTION_DAYS` が有効になり、保存したログの設定が再起動後も続きます。どこからも使われていなかった `DISCORD_BOT_TOKEN` と `DISCORD_GUILD_ID` は廃止しました。
- **不具合の修正**: ワールドの圧縮ファイルを再び取り込めるようにし（[`servers.py`](../../../backend/routers/servers.py)）、管理画面のポート開放が `APP_PORT` に従うようにしました（[`port_mapping_manager.py`](../../../backend/services/port_mapping_manager.py)）。
- **検査 ([`check_config.py`](../../../scripts/check_config.py))**: 分類、見出し、日英の文書のいずれかが欠けた設定と、存在しない設定の参照を報告します。
- **データベースとパッケージ**: テーブルとカラムの追加、Python・Node.js のパッケージの変更はありません。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/core/setting_registry.py`, `services/runtime_settings.py`, `routers/settings.py`, `routers/admin_logs.py` | 分類、保存、API |
| `frontend/src/components/admin/settings/`, `components/security/`, `hooks/useRuntimeSettings.tsx`, `lib/` | 入力欄、検索、各画面 |
| `.env.example`, `scripts/check_config.py` | 変更できる設定の印と、検査の強化 |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | 回帰テスト |
| `CHANGELOG`, 画面写真を更新した `README`, `AGENTS`, `docs/{en,ja}/`, `docs/release/v0.0.15/` | 日英文書 |
