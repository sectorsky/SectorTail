# SectorTail v0.0.16 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.16 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.16`** では、USB ディスク、NAS、クラウドなどの別の場所だけにバックアップを残せるようにし、ローカルの容量を使わずに済むようにしました。あわせて、グループの再起動で 2 台目以降が起動しない問題と、Modpack の Mod が入らない問題を直しました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.16"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `v0.0.15` → `dev`（`v0.0.16` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.15` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **保存する場所 ([`backup_delivery.py`](../../../backend/services/backup_delivery.py)、[`BackupLocationTab.tsx`](../../../frontend/src/components/backup/BackupLocationTab.tsx))**: 「ローカルだけ」「ローカルと別の場所」「別の場所だけ」から選べます。ローカルのファイルは、届いたことを確かめてから消します。どこにも送れなかったときは、最新の 1 回分をローカルに一時保管します。
- **直接書き込み ([`backup_direct.py`](../../../backend/services/backup_direct.py))**: サーバーを動かしたまま、または止めて、保存先へ直接書き込みます。ワールドの保存を止める時間には上限があります。
- **別の場所からの復元 ([`backup_fetch.py`](../../../backend/services/backup_fetch.py)、[`backup_restore.py`](../../../backend/services/backup_restore.py))**: ファイルの取り出しと照合が終わってからサーバーを止めます。空きが足りないときは、別の場所から直接戻せます。
- **接続情報の保持 ([`backup_connections.py`](../../../backend/services/backup_connections.py))**: どの設定からも外れた保存先にだけバックアップがある間、接続情報を暗号化して残します。
- **中断への備え ([`backup_recovery.py`](../../../backend/services/backup_recovery.py)、[`backup_leftovers.py`](../../../backend/services/backup_leftovers.py))**: 書きかけのファイルを片付け、復元が途中で止まったサーバーを誤って起動しないようにします。
- **ポート ([`server_lifecycle_service.py`](../../../backend/services/server_lifecycle_service.py))**: 停止したサーバーの接続だけがポートに残っている場合は、どの起動でも空くまで待ちます。ほかのアプリが使用中の場合は、これまでどおりエラーにし、ポートをログに残します。
- **グループの準備完了の判定 ([`server_group_runner.py`](../../../backend/services/server_group_runner.py))**: TCP で接続を受け付ける Bedrock サーバーを、準備完了とみなします。
- **Modpack ([`modpack_worker.py`](../../../backend/services/modpack_worker.py))**: 一時フォルダと別のディスクにあるサーバーにも、Mod が入ります。今あるファイルは、完全なファイルがそろってから置き換えます。
- **データベース**: バックアップとサーバーのカラムと、テーブル `retained_backup_connections` を初回起動時に追加します。既定値により、今ある設定の動作は変わりません。
- **パッケージ**: Python・Node.js のパッケージの変更はありません。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/backup_*.py`, `services/storage/`, `routers/backup.py` | 保存、送信、復元、後片付け |
| `backend/services/server_lifecycle_service.py`, `minecraft_control.py`, `server_group_runner.py`, `routers/servers.py` | ポートの待機、裏で続ける起動 |
| `backend/services/modpack_worker.py` | Modpack の導入 |
| `backend/models.py`, `backend/database.py` | 追加のカラムとテーブル |
| `frontend/src/components/backup/`, `hooks/`, `lib/restoreSource.ts` | バックアップと復元の画面 |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | 回帰テスト |
| `CHANGELOG`, 画面写真を更新した `README`, `AGENTS`, `docs/{en,ja}/`, `docs/release/v0.0.16/` | 日英文書 |
