# SectorTail v0.0.4 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.4 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリックス

| リスク ID | カテゴリ | 深刻度 | 発生可能性 | 緩和策 / 統制手段 | ステータス |
|---|---|---|---|---|---|
| **R-04-01** | アップグレード経路 / 旧版不具合 | **高 (High)** | **高 (High)** | `v0.0.1`〜`v0.0.3` には確認ダイアログ背面に `ReauthModal` が隠れる不具合が残存しているため、Web UI（`/admin/update`）から直接 `v0.0.4` へ更新できない。Release Notes・`CHANGELOG`・`updating-and-rollback.md` に CLI／インストーラ／Docker 更新手順を明記 | 文書化・周知済み |
| **R-04-02** | UI / 再認証表示階層デグレ | **高 (High)** | 低 (Low) | `ReauthModal` を `document.body` Portal（`z-[10020]`）・`Toaster` を `10050` へ固定し、`frontend/AGENTS.{md,ja.md}` に階層規約を明文化して `SystemUpdateAndReauthFlow.test.tsx` で回帰防止 | 緩和済み（Vitest 5 件） |
| **R-04-03** | UX / キャンセル時誤エラーと待機ハング | **中 (Medium)** | 低 (Low) | `Escape`/背景キャンセル、未マウント時の即時 reject、`22` 箇所すべての `withReauth` 呼び出し元での `ReauthCancelledError` 処理、および `202` 受領後への `setSystemRestarting` 遅延を実装 | 緩和済み（`SystemUpdateAndReauthFlow.test.tsx`） |
| **R-04-04** | 再起動・進捗ポーリング競合 | **中 (Medium)** | 低 (Low) | バックエンドで `202` 応答前に同期 `status="running"` 化と `_starting_job` 排他制御（`[202, 409]`）を実装し、`verify_checksum`/`auto_rollback` と高速再起動 `idle` 復帰を追加 | 緩和済み（`test_system_update.py`・Vitest） |
| **R-04-05** | CI / 外部実行環境境界 | **中 (Medium)** | 不明 | `test_admin_emergency_recovery.py` の `bash -n` を Windows で安全スキップ済み。実 `docker build`・Windows CI・実ブラウザ更新通し検証は CI 及び公開後確認へ委任 | `[Unverified]`（CI・実機確認待ち） |

---

## 2. 詳細リスク分析とロールバック保護

### R-04-01: `v0.0.1`〜`v0.0.3` からの Web UI 直接更新不可
- **リスク内容**: `v0.0.1`・`v0.0.2`・`v0.0.3` を稼働中の利用者が `v0.0.4` 更新通知から「今すぐオンライン更新を実行」→「更新を開始する」を押下しても、旧バージョン側コードに含まれる `ReauthModal` (`z-50`) 埋没不具合により「開始しています…」のまま進みません（手動 ZIP アップロードでも同様に再認証が要求されます）。
- **緩和策**: GitHub Release ノート、[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md)、および [`updating-and-rollback.md`](../../ja/updating-and-rollback.md) にて、一度ホスト側 CLI／インストーラ／Docker（Ubuntu `systemd` は `sudo bash install-ubuntu-service.sh`、Git クローンは `git pull --ff-only`＋OS セットアップ再実行、Docker は `git pull --ff-only && docker compose up -d --build`）で `v0.0.4` へ更新する必要がある旨を明記しました。`v0.0.4` 適用後は以降の Web UI 更新が正常に完了します。

### R-04-02, R-04-03, R-04-04: 重なり順・キャンセル・再起動ポーリング競合
- **リスク内容**: 将来の高 z-index モーダルによる再埋没、プリフライト中の二重開始、高速再起動時の `idle` ポーリング停滞。
- **緩和策**: `frontend/AGENTS.{md,ja.md}` での階層規定、Portal 分離、`update_service.py` の `_starting_job`・同期状態初期化、および Vitest/Pytest 回帰テストにより恒久対策しました。

### R-04-05: CI・公開後検証とロールバック安全網
- **ロールバック方針**: `.github/workflows/release.yml` により検証可能な `SectorTail-v0.0.4.zip`＋`.sha256`＋`SHA256SUMS.txt` が公開され、ネイティブ環境では `/admin/update` または `bash rollback.sh`（Windows は `rollback.bat`）で前世代へ、Docker 環境では旧タグ＋`docker compose up -d --build` で安全に切り戻せます。
