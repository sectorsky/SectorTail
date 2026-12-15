# SectorTail v0.0.6 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.6 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリックス

| リスク ID | カテゴリ | 深刻度 | 発生可能性 | 緩和策 / 統制手段 | ステータス |
|---|---|---|---|---|---|
| **R-06-01** | アップグレード経路 / 旧 `systemd`・Termux 環境 | **高 (High)** | **高 (High)** | `v0.0.4`〜`v0.0.5` の `systemd`（`/opt/sectortail`）および `start-termux-prod.sh` 環境では旧アップデータ自体が `NODE_ENV=production` を継承しているため、Web UI 更新時に `@tailwindcss/postcss` 欠損で失敗する。Release Notes・`updating-and-rollback.md`・FAQ に一度限りの CLI／インストーラ更新（`sudo bash install-ubuntu-service.sh` 等）と修復コマンドを明記 | 文書化・周知済み |
| **R-06-02** | ビルド / `NODE_ENV` 下の `devDependencies` 削除 | **高 (High)** | 低 (Low) | `_run_cmd`・`rollback_update.py`・全 OS セットアップスクリプトから `NODE_ENV`/`NPM_CONFIG_PRODUCTION`/`NPM_CONFIG_OMIT` を明示解除し、`npm ci --include=dev` と `_find_missing_frontend_build_packages` を強制、さらにサービス親環境からの `NODE_ENV=production` を廃止して Next.js 子プロセス限定へ統一 | 緩和済み（`test_system_update.py`・`test_ubuntu_systemd_service.py`） |
| **R-06-03** | ロールバック / ビルド失敗の見過ごし | **高 (High)** | 低 (Low) | 自動ロールバックと CLI `rollback_update.py` の双方で `sync-app-info.js`・`npm ci --include=dev` 修復・`npm run build` の終了コードを厳格検証し、再ビルド失敗時に誤って `rolled_back=True` を返さないよう対策 | 緩和済み（`test_build_failure_diagnostics_and_auto_rollback_rc_and_repair`） |
| **R-06-04** | 診断 / ログ欠落・機密露出 | **中 (Medium)** | 低 (Low) | `mask_sensitive_text` 適用済み詳細出力を `logger.error` へ記録し、`_format_command_failure_summary` で根本エラー行を優先抽出 | 緩和済み（単体テスト・マスク適用） |
| **R-06-05** | CI / 実環境・外部基盤境界 | **中 (Medium)** | 不明 | クリーン環境 Python `3.12`・`.venv` `pytest`・フロントエンド・E2E・ZIP ドライランは合格。`/opt/sectortail` 実更新・Windows CI・Termux 実機・フル `docker build` は CI と公開後確認へ委任 | `[Unverified]`（CI・実機確認待ち） |

---

## 2. 詳細リスク分析とロールバック保護

### R-06-01 & R-06-02: `v0.0.4`〜`v0.0.5` `systemd`/Termux 更新時の `devDependencies` 欠損
- **リスク内容**: 旧版 `deploy/sectortail.service` と `start-termux-prod.sh` がプロセス全体へ `NODE_ENV=production` を設定していたため、Web UI `/admin/update` 起動時に旧アップデータの `npm install` が `devDependencies` を削除し、Next.js ビルド（`getPostCssPlugins`）が失敗していました。
- **緩和策**: `v0.0.6` ではサービス／起動スクリプト側の全体 `NODE_ENV=production` 廃止とアップデータ／ロールバック／セットアップ側での環境解除＋`--include=dev` 強制の多層防御を実装し、さらに [`updating-and-rollback.md`](../../ja/updating-and-rollback.md) および [`troubleshooting-and-faq.md`](../../ja/troubleshooting-and-faq.md) で旧 `systemd`/Termux 環境への初回 CLI 更新と手動修復コマンドを周知しました。

### R-06-03 & R-06-04: ロールバック偽陽性とエラーメッセージ切り詰め
- **リスク内容**: ロールバック時の `npm run build` 失敗を見逃して成功扱いになる問題や、`out[-600:]` による原因行消失。
- **緩和策**: 自動・CLI 双方のロールバックで `rc != 0` 検証と欠損 `devDependencies` 自動修復を実装し、バックエンドログへのマスク済み詳細出力と UI 向け原因行抽出を単体テストで固定化しました。

### R-06-05: CI・公開後検証とロールバック安全網
- **ロールバック方針**: `.github/workflows/release.yml` により検証済み `SectorTail-v0.0.6.zip`＋`.sha256`＋`SHA256SUMS.txt` が公開され、ネイティブ環境は `/admin/update` または `bash rollback.sh`（Windows は `rollback.bat`、いずれも欠損ビルド依存の自動修復対応済み）、Docker 環境は旧タグ＋`docker compose up -d --build` で切り戻し可能です。
