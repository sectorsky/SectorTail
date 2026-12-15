# SectorTail v0.0.6 リリース実装計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.6 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査報告](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリーススコープと目的

SectorTail **`v0.0.6`** は、オンライン／手動 ZIP 更新時に `NODE_ENV=production` を継承した `npm install` が `devDependencies`（`@tailwindcss/postcss` 等）を削除して Next.js ビルドが失敗していた不具合を根本解決し、更新・ロールバック双方の終了コード厳格検証と自動修復、全 OS での `NODE_ENV=production` スコープ分離、ならびに機密マスク付きエラー診断を実装するリリースです：

- **バージョン正本 ([`data/app-info.json`](../../../data/app-info.json))**: `name="SectorTail"`, `version="0.0.6"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
- **比較ベース**: `origin/main`（`v0.0.5` / `v0.0.4` ベースライン）→ `dev`（`v0.0.6` リリース候補）。
- **アップグレード時の重要事項**: **Ubuntu `systemd`（`/opt/sectortail`）**・**Android Termux（`start-termux-prod.sh`）**・またはグローバル **`NODE_ENV=production`** 環境で `v0.0.4`〜`v0.0.5` を稼働中の場合は、旧アップデータ自体が `NODE_ENV=production` を継承しているため一度だけ CLI／インストーラ（`sudo bash install-ubuntu-service.sh`、または `git pull --ff-only` ＋ `setup-ubuntu.sh` / `setup-termux.sh`）で `v0.0.6` へ更新してください。`v0.0.1`〜`v0.0.3` 環境も引き続き初回のみ CLI／インストーラ／Docker 更新が必要です。`v0.0.6` 以降は全環境で Web UI `/admin/update` が安全に動作します。

---

## 2. 実装済み技術変更の詳細

### 2.1 アプリバージョン除外型の Node 依存ハッシュと環境変数サニタイズ
1. **依存定義のみの正規化ハッシュ ([`update_archive.py`](../../../backend/services/update_archive.py))**:
   - `compute_node_manifest_deps_sha256(path)` を新設し、`package.json` のトップレベル `"version"` および `package-lock.json` の `"version"` / `packages[""].version` を除外した上で依存関係キー（`dependencies`, `devDependencies`, `optionalDependencies`, `peerDependencies`, `overrides`, `engines`, `workspaces`）のみを正規化ハッシュ化するようにしました。
2. **環境変数除去と必須ビルドパッケージ実在チェック ([`update_service.py`](../../../backend/services/update_service.py))**:
   - `_run_cmd_sync` および `_run_cmd` で `extra_env` に `None` を指定した変数（`NODE_ENV` / `NPM_CONFIG_PRODUCTION` / `NPM_CONFIG_OMIT`）を大文字小文字を区別せず削除するよう拡張しました。
   - `_find_missing_frontend_build_packages(root)` で宣言済み必須ビルド依存（`next`, `@tailwindcss/postcss`, `tailwindcss`, `postcss`, `typescript`, `serwist`）の `node_modules/<pkg>/package.json` 実在を検証し、`_build_npm_install_argv(root, npm_bin)` により `npm ci --include=dev --prefer-offline --no-audit --no-fund`（Windows は `--maxsockets=4` 併用、ロックファイル不在時は `npm install --include=dev`）を実行するよう統一しました。

### 2.2 ロールバック終了検証・自己修復・エラー診断強化
1. **自動ロールバック厳格検証と `node_modules` 復元 ([`update_service.py`](../../../backend/services/update_service.py))**:
   - `_execute_update_pipeline` の自動ロールバック処理で `sync-app-info.js`・必要時 `npm ci --include=dev`（ビルドパッケージ欠損または失敗前からの依存変化検出時）・`npm run build` の終了コード（`rc != 0`）をすべて検査し、再ビルド失敗時に `rolled_back=True` と誤報告しないよう修正しました。
   - `_log_command_failure`（`mask_sensitive_text` 適用済みの最大 6,000 文字出力を `logger.error` へ記録）および `_format_command_failure_summary`（`Error:`、`Cannot find module`、`Failed to compile` 等をスタック末尾より優先抽出）を実装しました。
2. **CLI ロールバック自己修復 ([`rollback_update.py`](../../../scripts/rollback_update.py))**:
   - Python 標準ライブラリ限定構成を維持しつつ `_find_missing_frontend_build_packages` を実装し、必須ビルドパッケージ欠損時のみ `NODE_ENV` 等を除去して `npm ci --include=dev --prefer-offline` で修復してから再ビルド（完備時は完全オフラインのままビルドのみ）を行うよう強化しました。

### 2.3 全 OS での `NODE_ENV` スコープ統一とドキュメント整備
1. **サービスユニット・起動／構築スクリプト保護 ([`deploy/sectortail.service`](../../../deploy/sectortail.service), [`start-termux-prod.sh`](../../../start-termux-prod.sh), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`setup-termux.sh`](../../../setup-termux.sh), [`setup-windows.ps1`](../../../setup-windows.ps1))**:
   - `deploy/sectortail.service` と `start-termux-prod.sh` から親プロセス全体の `NODE_ENV=production` を外し、`scripts/startup_process_ops.py` 経由で Next.js のビルド／起動子プロセスのみへ付与する形へ全 OS 統一しました。
   - 全 OS の初期導入スクリプト（`install-ubuntu-service.sh`・`setup-ubuntu.sh`・`setup-termux.sh`・`setup-windows.ps1`）でも `NODE_ENV` / `NPM_CONFIG_PRODUCTION` / `NPM_CONFIG_OMIT` の解除と `--include=dev` を徹底しました。
2. **SSOT・ドキュメント統制同期**:
   - [`data/app-info.json`](../../../data/app-info.json)（`0.0.6`）同期、[`CHANGELOG.{md,ja.md}`](../../../CHANGELOG.ja.md)・`README*`・`AGENTS*`・Issue テンプレート、[`updating-and-rollback.md`](../../ja/updating-and-rollback.md)（`systemd`/Termux `v0.0.4`〜`v0.0.5` 初回 CLI 更新注意）・[`troubleshooting-and-faq.md`](../../ja/troubleshooting-and-faq.md)（`getPostCssPlugins` 復旧 FAQ）および `docs/release/v0.0.6/` 6 組 12 ファイルを追加しました。

---

## 3. 主要変更ファイル一覧

| コンポーネント / 領域 | 区分 | `v0.0.6` における役割 |
|---|---|---|
| [`update_archive.py`](../../../backend/services/update_archive.py), [`update_service.py`](../../../backend/services/update_service.py), [`rollback_update.py`](../../../scripts/rollback_update.py) | 修正 | バージョン除外依存ハッシュ、`NODE_ENV` 除去＋`--include=dev`、ビルド依存欠損検知・自己修復、ロールバック `rc` 検証、マスク付き診断ログ・エラー要約 |
| [`deploy/sectortail.service`](../../../deploy/sectortail.service), [`start-termux-prod.sh`](../../../start-termux-prod.sh), [`install-ubuntu-service.sh`](../../../install-ubuntu-service.sh), `setup-{ubuntu,termux,windows*}` | 修正 | バックエンド親プロセスからの `NODE_ENV=production` 排除と各 OS `npm` 導入時の多層防御 |
| [`test_system_update.py`](../../../backend/tests/test_system_update.py), [`test_ubuntu_systemd_service.py`](../../../backend/tests/test_ubuntu_systemd_service.py) | 修正 | 正規化ハッシュ・`NODE_ENV` 除去・欠損時修復・失敗診断抽出・自動／CLI ロールバック検証・ユニット／スクリプト規約の回帰テスト |
| [`data/app-info.json`](../../../data/app-info.json) + 同期生成物 + 日英ガイド + `docs/release/v0.0.6/*` | 新規・修正 | `0.0.6` SSOT、`systemd`/Termux 移行注意書き、`getPostCssPlugins` FAQ、6 組のリリース統制文書群 |
