# SectorTail v0.0.14 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.14 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.14`** では、ファイルマネージャーから数十万ファイル・数百 GB を送れるようにし、圧縮ファイルの取り込みも途中から再開できるようにしました。あわせて、データが失われる原因と、実際と食い違うエラー表示を取り除きました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.14"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `v0.0.13` → `dev`（`v0.0.14` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.13` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **ファイルマネージャーの送信 ([`file_upload_service.py`](../../../backend/services/file_upload_service.py)、[`file_placement.py`](../../../backend/services/file_placement.py)、[`uploadJob.ts`](../../../frontend/src/lib/upload/uploadJob.ts))**: フォルダの取り込みと同じ転送方式を使います。すべて受け取ってから配置し、同じ名前のファイルについては 1 回だけ尋ねます。
- **取り込み ([`import_execution_worker.py`](../../../backend/services/import_execution_worker.py)、[`import_batch_service.py`](../../../backend/services/import_batch_service.py))**: 圧縮ファイルも一時停止と再開ができます。失敗しても、受け取ったデータを 7 日間残します。利用者が選ばない限り、バージョンはファイルから判定します。
- **サーバーの削除 ([`server_removal.py`](../../../backend/services/server_removal.py))**: サーバーはすぐに一覧から消え、ファイルは裏で削除します。再起動しても続けます。
- **サーバーグループ ([`server_group_runner.py`](../../../backend/services/server_group_runner.py)、[`minecraft_control.py`](../../../backend/services/minecraft_control.py))**: 再起動では停止したサーバーのポートが空くのを待ちます。お知らせの保存に失敗しても操作を続け、失敗したときは理由を示します。
- **接続の待機画面 ([`StartupHealthGate.tsx`](../../../frontend/src/components/StartupHealthGate.tsx))**: ページと入れ替えずに上から重ねるため、開いていたウィンドウや入力中の内容が残ります。
- **Windows の SFTP ([`sftp_service.py`](../../../backend/services/sftp_service.py))**: ドライブ文字を含むパスを正しく変換します。
- **保守**: Python・Node.js のパッケージの更新、効果のなかった 2 つの設定の廃止、二重だった翻訳キーの統一、旧スケジューラー URL の転送の削除。
- **データベース**: テーブルとカラムの追加はありません。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/file_upload_service.py`, `file_placement.py`, `server_removal.py`, `import_*.py`, `routers/file_uploads.py` | 送信、配置、裏での削除、取り込み |
| `frontend/src/lib/upload/`, `components/upload/`, `components/files/` | ファイルの送信、進み具合、確認 |
| `backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/smoke.spec.ts` | 回帰テスト |
| `requirements*.txt`, `package*.json`, `data/license/` | パッケージの更新とライセンス情報 |
| `CHANGELOG`, 画面写真を更新した `README`, `docs/{en,ja}/`, `docs/release/v0.0.14/` | 日英文書 |
