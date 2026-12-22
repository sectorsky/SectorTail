# SectorTail v0.0.9 リリース監査・検証証跡記録

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.9 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査範囲と証跡基準

- **対象ブランチ状態**: `dev`（`v0.0.9` リリース候補として `origin/main` `v0.0.8` 基準と比較）。
- **証跡ポリシー**: 以下の件数・所要時間・ハッシュ値はすべて `0.0.9` 作業ツリー上で直接実行して観測した結果です。Windows CI・実 Docker デーモンビルド・Android Termux・実 Bedrock/Java/Discord 疎通・タグ公開後の GitHub Actions 実行は `[Unverified]` として明記します。

---

## 2. 直接実行による検証証跡 (`[Verified]`)

| 監査項目 / スイート | 実行コマンド | 観測結果 |
|---|---|---|
| **SSOT メタデータ同期・冪等性** | `node frontend/scripts/sync-app-info.js`（2 回）＋ `python3 scripts/check_app_info_sync.py` ＋ `git diff --stat` | 終了コード `0` — 全 `9` 対象が `data/app-info.json` と完全一致（`name=SectorTail`, `version=0.0.9`, `license=GPL-3.0-or-later`）。`package-lock.json` の `inBundle` 追加 `0`、`lockfileVersion: 3` |
| **バックエンド Ruff 静的解析** | `ruff check backend scripts` | 終了コード `0` — `All checks passed!` |
| **バックエンド Pytest 全件・複数 Python 検証** | `.venv/bin/python -m pytest -W default backend/tests`、クリーンルーム Python `3.12.16`（`uv`）、および Python `3.11.7` / `3.13.16` 対象 `62` テスト | 終了コード `0` — `796 passed, 99 warnings in 104.21s`（`.venv` Python `3.15.0`）、`796 passed, 9 warnings in 113.97s`（クリーンルーム Python `3.12.16`）、`62 passed, 1 warning in 17.88s`（Python `3.11.7`）、`62 passed in 17.51s`（Python `3.13.16`） |
| **Python 依存脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940`（`backend/requirements.txt`・`backend/requirements-termux.txt`） | 終了コード `0` — 両マニフェスト `No known vulnerabilities found, 1 ignored`（上流未修正 `Pillow 13.0.0`、未使用 `PIL.ImageMath` 経路） |
| **設定・コメント・SPDX・i18n・デザイン監査** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py` | 終了コード `0` — `check_config` 通過、`check_comments` `871` ファイル、`check_spdx` `898` ファイル、`check_i18n` `en_US=6959` / `ja_JP=6959` キー（フォールバック対 `1238`、未定義 `0`）、`check_design` 通過 |
| **日英文書同期・PR 差分検査** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` および `--check-git-diff origin/main` ＋作業ツリー差分対称性検査 | 終了コード `0` — 有効な日英 `89` ペア（`v0.0.1`〜`v0.0.9`＋常設 `20` ガイド）すべて不整合 0 件・片側更新 0 件 |
| **シェル構文・標準ライブラリ CLI・Compose** | `bash -n *.sh deploy/*.sh`、`python3 -S scripts/rollback_update.py --help`、`docker compose config --quiet` | 終了コード `0`（POSIX スクリプト `12` 本検証済み） |
| **フロントエンド CI・単体・ビルド・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | 終了コード `0` — `577` パッケージ（`578` 監査済み）、High/Critical/Low CVE `0` 件（既存 Moderate `2` 件 `semver`/`@serwist/next`）、`tsc`/`eslint` エラー・警告 `0`、Vitest `happy-dom` `25` ファイル / `86` テスト通過（`4.94s`）、Next.js ビルド `7.9s`（静的 `29/29` ページ `474ms`）、`validate-licenses.js` `0 error(s) / 0 warning(s)`（Node ライセンス `557` 件）、CycloneDX `1.6` SBOM 生成成功 |
| **Playwright ブラウザ E2E** | `cd frontend && npm run test:e2e`（単独実行、`0.0.9`） | 終了コード `0` — `5 passed (1.4m)`（初回は複数 pytest 並行実行下の CPU 負荷によりテスト 5 `/dashboard` の `networkidle` が `180s` タイムアウトしたが、単独再実行で全 5 件通過。直接 GET HTTP `200` `29` ルート・F5 リロード `3` ルート確認済み） |
| **配布アーカイブ・展開ビルド・SBOM・チェックサム検証** | `release.yml` 同一ロジック（`build_release_archive` ＋ `inspect_archive_file` ＋展開先 `next build` ＋ `cyclonedx-py --sv 1.6 --validate` ＋ `cyclonedx-npm --sv 1.6` ＋ `sha256sum -c`） | 終了コード `0` — `SectorTail-v0.0.9.zip`（`899` ファイル、`39` ページ、ログ `5` コンポーネント、ルート `SectorTail-v0.0.9/`、`sha256=f0372fb02993b4225cead64eea6576d37f570868a04e5a03e7f41321e1c3f334`）。展開先 `next build` で `39` ルート出力（静的 `29/29` ページ `663ms`）。Python SBOM（クリーン Python `3.12.16` `backend/requirements.txt` 環境 `80` コンポーネント）、Node SBOM（`642` コンポーネント）。`SHA256SUMS.txt` および `.sha256` 検証 `OK`。一時ディレクトリ削除済み |

---

## 3. 未検証環境・インフラ境界 (`[Unverified]`)

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: local Docker daemon socket is not running in this environment (DOCKER_DAEMON=DOWN), how to verify: inspect security-and-container in GitHub Actions after dev push or build on a Docker host]`
- `[Unverified: Windows CI matrix (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) and Android Termux hardware run (setup-termux.sh, start-termux-prod.sh), reason: workspace OS is Linux without Windows or Termux hardware, how to verify: observe CI matrix after dev push/PR and run on Termux]`
- `[Unverified: Live runtime E2E against real Bedrock/Java/proxy servers, Discord API, and upstream avatar APIs (GeyserMC, mcprofile.io, mc-api.io), plus live staging v0.0.8 -> v0.0.9 /admin/update and GitHub Actions release.yml execution on tag v0.0.9, reason: no live game servers/Discord tokens and commit/push/PR/tag are performed by the maintainer, how to verify: merge dev -> main, push tag v0.0.9, confirm 5 release assets, and smoke-test staging]`
