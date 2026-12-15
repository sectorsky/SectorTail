# SectorTail v0.0.5 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.5 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリックス

| リスク ID | カテゴリ | 深刻度 | 発生可能性 | 緩和策 / 統制手段 | ステータス |
|---|---|---|---|---|---|
| **R-05-01** | DB / SQLite 外部キー整合性 | **高 (High)** | 低 (Low) | `delete_server` が `PRAGMA foreign_keys=ON` 下でも ORM `delete(Model)`/`update(Model)` で全依存テーブルを子→親順に削除し、`server_delete` 監査ログを `server_id=None` で安全記録 | 緩和済み（Pytest ライフサイクル・FK 検証） |
| **R-05-02** | セキュリティ / 通知権限と実行中保護 | **高 (High)** | 低 (Low) | `DELETE /api/notifications*` は管理者または本人通知所有者のみ許可し、実行中 `running`/`cancelling` を `409` で保護、`security` 通知を隔離して監査ログへ記録 | 緩和済み（`test_notification_lifecycle_and_i18n.py`・Vitest） |
| **R-05-03** | アップグレード経路 / 旧版 `v0.0.1`〜`v0.0.3` | **中 (Medium)** | **高 (High)** | `v0.0.4` からは Web UI `/admin/update` で直接 `v0.0.5` へ更新可能。`v0.0.1`〜`v0.0.3` は旧 `ReauthModal` z-index 不具合のため一度 CLI／インストーラ／Docker 更新が必須である旨を明記 | 文書化・周知済み |
| **R-05-04** | ファイルシステム / `.part` 掃除境界 | **中 (Medium)** | 低 (Low) | `cleanup_stale_part_files` が `resolve_within` で対象サーバーディレクトリ境界を強制し、直下の `*.part` 一時ファイルのみ削除 | 緩和済み（`server_download_jobs.py`・単体テスト） |
| **R-05-05** | CI / 外部実行環境境界 | **中 (Medium)** | 不明 | Linux 一式・クリーン環境 Python `3.12`・フロントエンド・E2E・ZIP ドライランは合格。フル `docker build`・Windows CI・`v0.0.5` タグ公開実行は CI および公開後確認へ委任 | `[Unverified]`（CI・実機確認待ち） |

---

## 2. 詳細リスク分析とロールバック保護

### R-05-01 & R-05-04: 未完成サーバー完全削除・再試行・`.part` ファイル境界
- **リスク内容**: アラート・スケジューラ確認・通知既読・監査ログなど子テーブル行や中断時の `.part` ファイルが残存すると、削除時や再ダウンロード時に HTTP 500 やファイル破損を招く恐れがありました。
- **緩和策**: `TaskManager.has_active_task_for_server` の `task_types` 対応、`purge_server_tasks` 実装、`delete_server` の子→親順トポロジカル削除、`resolve_within` 境界付き `cleanup_stale_part_files` および `supersede_failed_server_notifications` により解消しました。

### R-05-02 & R-05-03: 通知削除の認可保護と `v0.0.1`〜`v0.0.3` 更新境界
- **リスク内容**: 他者の共有通知削除や実行中ジョブ通知の誤削除、および `v0.0.1`〜`v0.0.3` 環境からの Web UI 直接更新試行。
- **緩和策**: 所有権・管理者権限・`409`・`security` 隔離を Pytest と Vitest で検証し、Release Notes・[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md)・[`updating-and-rollback.md`](../../ja/updating-and-rollback.md) にて「`v0.0.4`→`v0.0.5` は Web UI 更新可能／`v0.0.1`〜`v0.0.3` は初回のみ手動 CLI・Docker 更新が必要」と整理しました。

### R-05-05: CI・公開後検証とロールバック安全網
- **ロールバック方針**: `.github/workflows/release.yml` により SHA-256 検証付き `SectorTail-v0.0.5.zip`＋`.sha256`＋`SHA256SUMS.txt` が公開され、ネイティブ環境は `/admin/update` または `bash rollback.sh`（Windows は `rollback.bat`）、Docker 環境は旧タグ＋`docker compose up -d --build` で切り戻し可能です。環境撤去時は新設の [アンインストール手順ガイド](../../ja/uninstalling.md) に従い安全に削除できます。
