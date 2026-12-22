# SectorTail v0.0.8 リリース監査・検証証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.8 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査対象と証跡ポリシー

- **対象ブランチ状態**: `dev`（`v0.0.8` リリース候補、`origin/main` `v0.0.7` ベースラインとの差分比較）。
- **証跡基準**: 本書に記録するすべての合格件数・ハッシュ値・所要時間は `0.0.8` 作業ツリーに対して直接実行したコマンドの実測値のみです。Windows CI ランナー・Docker デーモンフルビルド・Android Termux 実機・本番ステージング CLI 更新・タグ Push 後の GitHub Actions リリース実行は `[Unverified]` に明記します。

---

## 2. 直接検証済みの証跡一覧 (`[Verified]`)

| 監査項目・スイート | 実行コマンド | 実測結果 |
|---|---|---|
| **SSOT 同期と冪等性** | `node frontend/scripts/sync-app-info.js`（2 回実行）＋`python3 scripts/check_app_info_sync.py`＋`git diff frontend/package-lock.json` | Exit `0` — 全 `9` ターゲットが `data/app-info.json`（`name=SectorTail`, `version=0.0.8`, `license=GPL-3.0-or-later`）に一致、`package-lock.json` はルート `"version"` 2 箇所のみ変更 |
| **BE Ruff 静的解析** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **BE Pytest 全件・マルチ Python 互換検証** | `.venv/bin/python -m pytest -W default backend/tests`、クリーンルーム Python `3.12.16`（`uv`）、および対象 `40` 件（`test_system_update.py`, `test_core_reliability_platform_and_updater.py`, `test_qa_audit_scripts.py`, `test_app_info.py`）を Python `3.11.7` / `3.13.16` で実行 | Exit `0` — `790 passed, 100 warnings in 72.55s`（`.venv` Python `3.15.0`）、`790 passed, 9 warnings in 77.83s`（クリーンルーム Python `3.12.16`）、`40 passed, 1 warning in 2.18s`（Python `3.11.7`）、`40 passed, 1 warning in 2.12s`（Python `3.13.16`） |
| **Python 依存脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache`（`backend/requirements.txt`・`backend/requirements-termux.txt`） | Exit `0` — 両マニフェストとも `No known vulnerabilities found` |
| **設定・コメント・SPDX・i18n・デザイン監査** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py` | Exit `0` — `check_config` 合格、`check_comments` `867` ファイル、`check_spdx` `893` ファイル、`check_i18n` `en_US=6943` / `ja_JP=6943` キー（フォールバック `1227` ペア、欠落 `0`）、`check_design` 合格 |
| **バイリンガル文書・PR 差分同期** | `python3 scripts/check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main`、および作業ツリー差分統合対称性検証 | Exit `0` — 全 `83` 組の EN/JA 文書ペア（`v0.0.1`〜`v0.0.8` および全 `20` 常設ガイド）で問題 0・片側更新 0 |
| **シェル構文・標準ライブラリ CLI・Compose** | `bash -n *.sh deploy/*.sh`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet` | Exit `0`（POSIX シェルスクリプト `12` 本確認済み） |
| **FE CI・単体・ビルド・ライセンス検証** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` パッケージ（`608` 監査）、High/Critical 脆弱性 `0`（low `1`: `minimatch`、moderate `2`: `semver`/`@serwist/next`）、`tsc`・`eslint` エラー／警告 `0`、Vitest `24` ファイル / `83` テスト合格、Next.js ビルド（`29/29` 静的ページ生成 `518ms`）、`validate-licenses.js` `0 error(s) / 0 warning(s)`、CycloneDX `1.6` SBOM 生成 |
| **Playwright ブラウザ E2E** | `cd frontend && npm run test:e2e`（`0.0.8`） | Exit `0` — `5 passed (1.6m)`（サイドバー遷移・29 ルート直接 GET HTTP `200`・主要 3 ルートのリロード HTTP `200`・404 非表示・未翻訳 `i18n:` キーゼロ確認済み） |
| **配布 ZIP・展開ビルド・SBOM・ハッシュ検証** | `release.yml` 同一ロジック: `build_release_archive`・`inspect_archive_file`・展開物単体 `next build`・`cyclonedx-py --sv 1.6 --validate`・`cyclonedx-npm --sv 1.6`・`sha256sum -c` | Exit `0` — `SectorTail-v0.0.8.zip`（`897` ファイル、必須 `14` 点（`REQUIRED_ARCHIVE_FILES` `13` 点＋`README.ja.md`）、`39` ページ、`5` ログ部品、root `SectorTail-v0.0.8/`、`sha256=74401f556be76af9bc2729199466561c9f8b1825853fac53ed1df3234a3a317d`）、展開後 `next build` で `39` ルート出力（`29/29` 静的ページ `348ms`）、Python SBOM（ローカル結合 venv: `requirements.txt`＋`cyclonedx-bom` で `106` コンポーネント）、Node SBOM（`670` コンポーネント）、`SHA256SUMS.txt`・`.sha256` 検証 `OK`、一時ファイル削除済み |

---

## 3. 未検証環境・インフラ境界 (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: ローカル環境で Docker デーモンソケットが停止中 (DOCKER_DAEMON=DOWN), how to verify: dev push 後の GitHub Actions security-and-container または Docker ホストで確認]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) および Android Termux 実機動作 (setup-termux.sh, start-termux-prod.sh), reason: 実行環境が Linux のみで実機なし, how to verify: dev push/PR 後の CI マトリクスおよび Termux 実機で確認]`
- `[Unverified: ステージング環境での v0.0.7 -> v0.0.8 初回 CLI 更新、移行後 Web UI /admin/update 疎通、およびタグ v0.0.8 に対する GitHub Actions release.yml 実行, reason: コミット／Push／PR／タグ作成はメンテナ手動操作, how to verify: CI・PR 合格後に main へマージして v0.0.8 タグを Push し 5 アセット公開とステージング更新を確認]`
