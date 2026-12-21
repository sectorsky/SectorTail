# SectorTail v0.0.7 リリース監査証跡記録

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 監査対象と証跡基準

- **対象ブランチ状態**: `dev`（`v0.0.7` リリース候補、`origin/main` 比較）。
- **証跡方針**: 以下に記載する件数・ハッシュ・所要時間・判定結果は、すべて `0.0.7` 作業ツリーに対して直接実行したコマンド出力に基づきます。Windows CI ランナー・実 Docker デーモン・Android Termux 実機・外部 Discord／Mojang／GeyserMC 通信・実稼働 `/opt/sectortail` 再起動・GitHub リリース公開トリガーが必要な項目は `[Unverified]` として明示的に分離しています。

---

## 2. 直接実行による検証証跡（`[Verified]`）

| 監査項目 / スイート | 実行コマンド | 実測結果 |
|---|---|---|
| **SSOT 同期・冪等性** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` ＋ 同期 5 マニフェストの `git diff --exit-code` | Exit `0` — 全 `9` 対象が `data/app-info.json` と一致（`name=SectorTail`, `version=0.0.7`, `license=GPL-3.0-or-later`）、再実行差分 0 |
| **バックエンド Ruff Lint** | `.venv/bin/ruff check backend scripts` | Exit `0` — `All checks passed!` |
| **バックエンド Pytest 全件・低稼働時間検証** | `.venv/bin/python -m pytest -W default backend/tests`、クリーンルーム Python `3.12.16`（`uv`）、および Python `3.11.7`/`3.12.16`/`3.13.16`/`3.15.0` の `test_protocol_ping_and_capabilities.py` | Exit `0` — `.venv` Python `3.15.0` で `786 passed, 100 warnings in 83.91s`、クリーンルーム Python `3.12.16` で `786 passed, 9 warnings in 82.24s`、全 4 バージョンの `time.monotonic() < 300s` 検証で `6 passed` |
| **Python 依存脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --cache-dir /tmp/pip-audit-cache`（`backend/requirements.txt`・`requirements-termux.txt`） | Exit `0` — 両マニフェストとも `No known vulnerabilities found` |
| **設定・コメント規約監査** | `python3 scripts/check_config.py && python3 scripts/check_comments.py --strict` | Exit `0` — `check_config` 通過、`check_comments` 監査対象 `866` ファイル違反 0 |
| **SPDX・i18n・デザイン監査** | `python3 scripts/check_spdx.py && python3 scripts/check_i18n.py && python3 scripts/check_design.py` | Exit `0` — `check_spdx` `891` ファイル、`check_i18n` `en_US=6943` / `ja_JP=6943` キー（対訳フォールバック `1227` 件、欠落 `0`）、`check_design` 通過 |
| **日英文書・PR 差分同期** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` および `check_docs_sync.py --check-git-diff origin/main` | Exit `0` — 全 `77` 日英ドキュメントペア（`v0.0.1`〜`v0.0.7` と常設 20 ガイド）問題 0、片側差分 0 |
| **シェル構文・stdlib CLI・Compose** | `bash -n *.sh deploy/*.sh`, `python3 -S scripts/rollback_update.py --help`, `docker compose config --quiet` | Exit `0`（POSIX スクリプト `12` 本検証済み） |
| **フロントエンドビルド・単体・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null` | Exit `0` — `607` パッケージ（監査 `608`）、High/Critical CVE `0`（Low `1`: `minimatch`, Moderate `2`: `semver`/`@serwist/next`）、`tsc`・`eslint` 通過、Vitest `23` ファイル / `80` 件通過、Next.js ビルド（`40` ルート項目 / 静的ページ `29` 生成 ＋ `/sw.js`）、`validate-licenses.js` `0 error(s) / 0 warning(s)`、CycloneDX `1.6` SBOM 生成成功 |
| **Playwright ブラウザ E2E** | `cd frontend && npm run test:e2e`（`0.0.7`） | Exit `0` — `4 passed (22.6s)` |
| **配布アーカイブ・SBOM・チェックサムドライラン** | `release.yml` 同等の `build_release_archive` ＋ `inspect_archive_file` ＋ `cyclonedx-py --sv 1.6 --validate` ＋ `cyclonedx-npm --sv 1.6` ＋ `sha256sum -c` | Exit `0` — `SectorTail-v0.0.7.zip`（`879` ファイル、ルート `SectorTail-v0.0.7/`、`version=0.0.7`、必須ファイル収録、`backend/tests/`・`docs/release/` 除外、`sha256=29dd0a0387bc677ee54d729ac562b233b3f77e85a987b95225f946629465cee4`）、Python SBOM（`80` コンポーネント）、Node SBOM（`670` コンポーネント）、`SHA256SUMS.txt` と `.sha256` 検証 `OK`、確認後 `rm -rf dist` で削除済み |

---

## 3. 未検証環境・インフラ境界（`[Unverified]`）

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: ローカル環境で Docker デーモンソケットが停止中 (DOCKER_DAEMON=DOWN), how to verify: dev push 後の GitHub Actions security-and-container または Docker ホスト上で確認]`
- `[Unverified: Windows CI マトリクス (windows-latest Python 3.11/3.13, windows-latest Node 20.18/22, setup-windows.ps1, start-windows-*.bat) および Android Termux 実機 (setup-termux.sh, start-termux-prod.sh), reason: 作業環境が Linux のみで Windows/Termux 実機がないため, how to verify: dev push/PR 後の CI マトリクスおよび Termux 実機で確認]`
- `[Unverified: 外部 Mojang Bedrock ダウンロード API・mc-heads.net / GeyserMC アバター照会・実 Discord Bot/Webhook REST 送信・ステージング /admin/update (v0.0.6 -> v0.0.7)・タグ v0.0.7 での GitHub Actions release.yml 実行, reason: 自動テストは外部 HTTP をモック化しホスト常駐サービスを変更せず、commit/push/PR/tag はメンテナ手動実行のため, how to verify: CI と PR チェック確認後に main マージ・v0.0.7 タグ作成し、5 アセット公開とステージング更新をスモーク確認]`
