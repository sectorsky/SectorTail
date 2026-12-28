# SectorTail v0.0.13 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.13 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース範囲と目的

SectorTail **`v0.0.13`** では、10 万ファイル規模のサーバーフォルダをブラウザから取り込めるようにしました。進み具合を表示し、途中で止まっても続きから送れます。あわせて、検査を減らさずに CI を高速化しました。

- **対象正本 ([`data/app-info.json`](../../../data/app-info.json))**: `version="0.0.13"`, `license.spdx="GPL-3.0-or-later"`。
- **比較ベース**: `v0.0.12` → `dev`（`v0.0.13` リリース候補）。
- **アップグレード境界**: `v0.0.8`〜`v0.0.12` は `/admin/update` から直接更新できます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 実装した変更

- **フォルダの受信 ([`import_state_store.py`](../../../backend/services/import_state_store.py)、[`import_batch_service.py`](../../../backend/services/import_batch_service.py))**: ファイル一覧と受信済みの位置を、主データベースから取り込みごとの小さなデータベースへ移しました。小さなファイルはまとめて、大きなファイルは分割して受け取ります。
- **フォルダの送信 ([`folderUpload.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/lib/import/folderUpload.ts)、[`batchSender.ts`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/lib/import/batchSender.ts))**: 画面の部品の外で動き、ファイル全体をメモリに読み込みません。自動で再試行し、一時停止と再開ができます。
- **画面 ([`FolderUploadStatus.tsx`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/components/import/FolderUploadStatus.tsx)、[`LargeFolderNotice.tsx`](https://github.com/sectorsky/SectorTail/blob/v0.0.13/frontend/src/components/import/LargeFolderNotice.tsx))**: 件数・容量・速度・残り時間の表示、大きなフォルダを送る前の案内、読めなかったファイルの扱いの選択を追加しました。
- **取り込みの仕上げ ([`import_execution_worker.py`](../../../backend/services/import_execution_worker.py))**: JAR が複数ある場合や名前が使用中の場合に、受信したデータを削除せず、利用者に尋ねます。
- **接続の確認画面 ([`StartupHealthGate.tsx`](../../../frontend/src/components/StartupHealthGate.tsx))**: 1 件の通信の失敗では、画面全体を切り替えません。
- **セキュリティ ([`import_session_service.py`](../../../backend/services/import_session_service.py))**: 取り込むサーバーの名前で、`servers` フォルダの外を指定できないようにしました。
- **CI ([`ci.yml`](../../../.github/workflows/ci.yml)、[`release.yml`](../../../.github/workflows/release.yml))**: テストを並列化し、同じファイル一式の直近 1 時間以内の全件実行を再利用します。リリースは全件 CI の合格後にだけ公開します。
- **データベース**: テーブルとカラムは追加しません。初回起動時に、以前のフォルダ取り込みのファイル一覧を主データベースから取り除きます。

---

## 3. 成果物

| 対象 | 変更内容 |
|---|---|
| `backend/services/import_*.py`, `routers/import_sessions.py`, `path_safety.py` | フォルダ取り込みの受信・再開・仕上げ・取り消し |
| `frontend/src/lib/import/`, `components/import/`, `components/ui/Dialog.tsx` | フォルダの送信、進み具合、取り込みの画面 |
| `backend/tests/test_import_batch_upload.py`, `test_system_update.py`, `test_ci_workflows.py`, `folderUpload.test.ts`, `StartupHealthGate.test.tsx`, `smoke.spec.ts` | 回帰テスト |
| `.github/workflows/`, `.github/scripts/find_verified_run.py` | CI の高速化と、検査合格後だけのリリース |
| `CHANGELOG`, `README`, `docs/{en,ja}/`, `docs/release/v0.0.13/` | 日英文書 |
