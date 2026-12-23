# SectorTail v0.0.4 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.4 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリーススコープと目的

SectorTail **`v0.0.4`** は、`v0.0.3` ベースライン（[`docs/release/v0.0.3/`](../v0.0.3/FINAL_RELEASE_AUDIT.ja.md)）を基盤に、オンライン更新開始時の UI ハング不具合を根本解決し、段階的再認証（Step-Up Auth）・キャンセル体験・更新進捗および高速再起動監視・バックエンド同時開始制御を、**Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的）** 互換性を維持したまま強化するリリースです：

- **バージョン正本 ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.4"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較ベース**: `origin/main`（`v0.0.3` ベースライン）→ `dev`（`v0.0.4` リリース候補）。
- **アップグレード時の重要事項**: `v0.0.1`〜`v0.0.3` には `v0.0.4` で解消された `ReauthModal` の重なり順不具合が存在するため、旧バージョンから直接 Web UI（`/admin/update`）で `v0.0.4` へ更新することはできません。一度 CLI／インストーラ／Docker 再ビルドで更新することで、`v0.0.4` 以降は Web UI 更新が正常動作します。

---

## 2. 実装済み技術変更の詳細

### 2.1 段階的再認証 Portal・z-index 階層標準化・キャンセル制御
1. **React Portal 化とアプリ全体 z-index 階層 ([`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx), [`layout.tsx`](../../../frontend/src/app/layout.tsx), [`reauth.ts`](../../../frontend/src/lib/reauth.ts))**:
   - `ReauthModal` を `createPortal(..., document.body)` 経由かつ **`z-[10020]`**（`role="dialog"`, `aria-modal="true"`）で描画し、`UpdateConfirmModal`（`z-[10000]`）・`UpdateRestartOverlay`（`z-[10001]`）・ネスト確認モーダル（`z-[60]`）の背面に埋没する問題を解消しました。
   - [`layout.tsx`](../../../frontend/src/app/layout.tsx) の `<Toaster>` に `containerStyle={{ zIndex: 10050 }}` を設定し、全モーダル上でエラー・通知トーストが視認できるよう統一しました。
   - `Escape` キーおよび背景クリックキャンセル、処理中ボタン無効化、`useEffect` 内での `openRef` 同期、アンマウント時 Promise 解放を追加しました。
   - [`reauth.ts`](../../../frontend/src/lib/reauth.ts) に `ReauthCancelledError`・`isReauthCancelled()` および `sectortail:reauth-required` の同期 `handled` 判定を追加し、未マウント時の永久待機とキャンセル時の誤認を防止しました。
2. **全呼び出し元（22 箇所）でのキャンセル時トースト抑止**:
   - [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts) およびセキュリティ・サーバー管理・バックアップ・ネットワーク/トンネル・アラート・ユーザー・全体設定にまたがる全 `21` 個の `withReauth` 呼び出し元へ `isReauthCancelled(err)` ガードを適用し、意図的キャンセル時の誤エラー通知を一括解消しました。

### 2.2 更新実行フック・進捗オーバーレイ・バックエンド競合ガード
1. **再起動抑止フラグ遅延と高速再起動復帰 ([`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts), [`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx))**:
   - `setSystemRestarting(true)` と `pauseNotificationPolling()` の有効化を `202 Accepted` 受領後へ移動し、再認証中や事前検証エラー時に通常の 401／通信断／エラー通知が誤抑止されないようにしました。
   - `phase === 'running'` ポーリング中に新プロセス起動に伴う `{ status: 'idle' }` を検知した場合は `enterRestarting(false)` へ遷移し、`/api/system/health` 確認後に自動リロードできるようにしました。
   - `resolveStageIndex()` に `verify_checksum`（ステージ 2）と `auto_rollback`（ステージ 3）を追加して段階表示の巻き戻りを防ぎ、自動ロールバック実行中の多言語警告バナー `update.progress.auto_rolling_back_notice`（`data/lang/{en_US,ja_JP}.json`, [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts)）を追加しました。
2. **バックエンド開始競合と初回ステータス競合の解消 ([`update_service.py`](../../../backend/services/update_service.py))**:
   - `inspect_uploaded_update_zip`・`start_online_update`・`apply_uploaded_update_zip`・`start_rollback` に `_starting_job` / `_is_update_job_busy()` ガードを導入し、プリフライト `await` 中の二重起動を `409 Conflict` で遮断しました。
   - 3 エントリーポイントすべてで `asyncio.create_task` および `202 Accepted` 返却の直前に `_set_job_state(status="running", ...)` を同期初期化し、直後の初回ポーリングで前回失敗状態が見えないよう改善しました。
3. **CI・ドキュメント整合**:
   - [`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py) の `bash -n recover-admin.sh` を `if os.name != "nt":` で保護（両 OS ラッパー検査付き）して GitHub Actions `windows-latest` を通過可能にし、[`frontend/AGENTS.{md,ja.md}`](../../../frontend/AGENTS.ja.md) へ z-index 階層規約を、[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md) および [`updating-and-rollback.md`](../../ja/updating-and-rollback.md) へ `v0.0.1`〜`v0.0.3` からの CLI 更新手順を明記しました。

---

## 3. 主要変更ファイル一覧

| コンポーネント / 領域 | 区分 | `v0.0.4` における役割 |
|---|---|---|
| [`ReauthModal.tsx`](../../../frontend/src/components/ReauthModal.tsx), [`reauth.ts`](../../../frontend/src/lib/reauth.ts), [`layout.tsx`](../../../frontend/src/app/layout.tsx), `21` 個の `withReauth` UI 呼び出し元（`useSystemUpdateExecution.ts` を含めて `22` 箇所） | 修正 | `document.body` Portal（`z-[10020]`）、`Toaster`（`10050`）、`Escape`/背景キャンセル、`ReauthCancelledError` 誤トースト抑止 |
| [`useSystemUpdateExecution.ts`](../../../frontend/src/hooks/useSystemUpdateExecution.ts), [`UpdateRestartOverlay.tsx`](../../../frontend/src/components/admin/update/UpdateRestartOverlay.tsx), [`update_service.py`](../../../backend/services/update_service.py) | 修正 | 再起動フラグ遅延、`idle`→`restarting` 復帰、`verify_checksum`/`auto_rollback` 表示、同期 `running` 初期化と `_starting_job` 排他 |
| [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/ja_JP.json), [`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts) | 修正 | `update.progress.auto_rolling_back_notice` の日英辞書・フォールバック追加 |
| [`SystemUpdateAndReauthFlow.test.tsx`](../../../frontend/src/__tests__/SystemUpdateAndReauthFlow.test.tsx), [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_admin_emergency_recovery.py`](../../../backend/tests/test_admin_emergency_recovery.py) | 新規・修正 | 更新再認証・キャンセル・高速再起動・段階表示単体テスト、同時開始ガードテスト、Windows CI `bash` 保護 |
| [`data/app-info.json`](../../../data/app-info.json) + 同期生成物 + 日英ドキュメント + `docs/release/v0.0.4/*` | 修正・新規 | `0.0.4` SSOT、旧版からの CLI 更新注意書き、z-index 設計規約、6 組のリリース統制文書群 |
