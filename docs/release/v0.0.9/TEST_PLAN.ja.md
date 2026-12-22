# SectorTail v0.0.9 品質保証・テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.9 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的と証跡ポリシー

本テスト計画書は **SectorTail `v0.0.9`** の自動検証ゲートおよび手動確認境界を定義します。記録する全結果は直接実行で観測した証跡（`[Verified]`）と、Windows CI・実 Docker デーモンビルド・Android Termux・実サーバー／Discord 疎通・タグ後 `release.yml` 公開（`[Unverified]` / `[Human]`）を厳密に区別します。

---

## 2. `v0.0.9` で追加・更新した自動テスト

### 2.1 バックエンドテスト (`backend/tests/`)
1. **[`test_v009_discord_placeholders_and_credentials.py`](../../../backend/tests/test_v009_discord_placeholders_and_credentials.py)**（`5` 件）: Bedrock 連続参加のプレースホルダー一貫伝播と FIFO 順序保証、Java 9 種＋プロキシ 4 種ログ解析と `read_server_max_players_for_type`、純粋 BDS セカンダリアバター解決・許可ホスト制御、`_LATEST_METRICS`／0 人時過去名非混入／`backup_run_profile` 詳細／空 Markdown Embed 除外／`alert_notify` 整形とテスト `server_name`、および Bot 資格情報セット連携（マイグレーション、400/403 拒否、旧トークン消去、`default_channel_id` フォールバック、409 削除ガード、無効化停止、稼働中限定トークン回転再起動、ダッシュボード集計、FK 有効時削除）を検証します。
2. **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `test_v008_to_v009_upgrade_migration_legacy_token_and_rollback` を追加し、`SectorTail-v0.0.9.zip` の必須収録（全 39 ページ、ログ 5 コンポーネント、`DiscordBotTokenSourceField.tsx`、`useBotCredentialOptions.ts`、開発資産漏れ 0 件）、`v0.0.8`→`v0.0.9` クリーン同期時の `data/lang/custom_XX.json`・実行時データ保護、`discord_bot_credential_id` 冪等マイグレーションと旧個別トークン互換性、およびスナップショット復元を検証します。

### 2.2 フロントエンド単体・E2E テスト (`frontend/`)
1. **[`DiscordBotTokenSourceAndSettings.test.tsx`](../../../frontend/src/__tests__/DiscordBotTokenSourceAndSettings.test.tsx)**（`3` 件）: モード切替、既定チャンネル案内、無効／欠損警告（`options.length === 0` 時含む）、未作成時パネル導線、ダーティ判定・ペイロード生成、`DiscordCredentialsPanel` の「使用中」バッジ、および 3 プレビュー画面での `bedrock_version` 反映を検証します。
2. **`happy-dom` への実行環境移行**（[`vitest.config.ts`](../../../frontend/vitest.config.ts), [`vitest.setup.ts`](../../../frontend/vitest.setup.ts)）: 全 `25` ファイル（`86` テスト）が `happy-dom@^21.0.4` 上で未処理拒否 0 件にて通過します。
3. **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**（Playwright `5` 件）: 認証リダイレクト、`AboutAppModal` OSS ライセンス（Node `557` 件）、セキュリティ・レスポンシブ検査、Hangar/SpigotMC/データパック、および主要・管理ルートの遷移／直接 GET／リロード HTTP `200` を検証します。

---

## 3. リリース前必須検証マトリックス

| ゲート区分 | 実行コマンド | 合格基準 | 対象環境 |
|---|---|---|---|
| **SSOT 同期・冪等性** | `node frontend/scripts/sync-app-info.js && python3 scripts/check_app_info_sync.py` | 終了コード `0`、`version=0.0.9`、9 対象一致、再実行差分 0 | クロスプラットフォーム |
| **バックエンド Lint・複数 Python 検証** | `ruff check backend scripts`、`.venv` 全件 `pytest`、クリーンルーム Python `3.12` 全件 `pytest`、Python `3.11`/`3.13` 対象 `pytest` | 終了コード `0`、全 `796` 件通過（`3.11`/`3.13` 対象 `62` 件通過） | Linux / Windows CI |
| **Python 依存脆弱性監査** | `uv run --no-project --python 3.12 --with pip-audit -- pip-audit --ignore-vuln CVE-2026-137940 -r backend/requirements*.txt` | 終了コード `0`、`No known vulnerabilities found, 1 ignored` | クロスプラットフォーム |
| **静的監査・標準ライブラリ検査** | `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_design.py`, `check_docs_sync.py --strict --require-full-tree`, `--check-git-diff origin/main`, `python3 -S scripts/rollback_update.py --help` | 全件終了コード `0`、リンク切れ・片側更新 0 件 | リポジトリ全体 |
| **シェル構文・Compose** | `bash -n *.sh deploy/*.sh` + `docker compose config --quiet` | 終了コード `0` | Linux / Docker |
| **フロントエンド CI・E2E・ライセンス** | `cd frontend && npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null && npm run test:e2e` | 終了コード `0`、High/Critical CVE `0` 件、ライセンスエラー・警告 `0`、`25` ファイル `86` テスト、`5 passed` E2E | Linux / Windows CI |
| **展開物ビルド・SBOM・チェックサム検証** | `release.yml` 同一ロジック（`SectorTail-v0.0.9.zip`、展開先 `next build` の `.next/app-path-routes-manifest.json` 検証、CycloneDX `1.6` Python/Node SBOM、`sha256sum -c`） | 39 ページ・ログ 5 コンポーネント・新 Discord ファイル収録／出力、開発資産混入 0、`sha256sum -c OK` | Linux / CI |

---

## 4. 未検証環境・リリース後確認境界

- 実 Docker デーモンでのコンテナイメージビルド（`docker build -t sectortail:ci-test .`、ローカル未稼働時は GitHub Actions `security-and-container` で検証）。
- Windows CI 実機（`windows-latest` Python `3.11`/`3.13`、Node `20.18`/`22`、`setup-windows.ps1`、`start-windows-*.bat`）および Android Termux 実機（`setup-termux.sh`、`start-termux-prod.sh`）。
- ステージング環境での `v0.0.8` → `v0.0.9` Web UI `/admin/update` 実更新確認、実 Bedrock/Java/プロキシ＋Discord Bot 資格情報ローテーション疎通、およびタグ `v0.0.9` に対する `.github/workflows/release.yml` の 5 アセット公開確認。
