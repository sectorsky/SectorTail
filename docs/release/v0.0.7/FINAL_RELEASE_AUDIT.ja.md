# SectorTail v0.0.7 最終リリース監査報告書

**Language / 言語**: [English](FINAL_RELEASE_AUDIT.md) | **日本語**

**v0.0.7 リリースエンジニアリング文書群**:
[実装計画](IMPLEMENTATION_PLAN.ja.md) | [テスト計画](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リリース総合判定

- **総合リリース可否判定**: **`READY FOR COMMIT, PR, TAG & GITHUB RELEASE`** *（`dev`／PR の GitHub Actions CI マトリクス［Windows・Docker 含む］通過およびリリース後の手動確認を条件とする）*
  - **コード・テスト・パッケージ**: `0.0.7` 作業ツリーに対して実行可能な全バックエンド・フロントエンド・E2E・セキュリティ・静的監査ゲートが通過しました（クリーンルーム Python `3.12.16` および `.venv` Python `3.15.0` で `pytest` `786` 件通過、低稼働時間 `test_protocol_ping_and_capabilities.py` が Python `3.11.7`/`3.12.16`/`3.13.16`/`3.15.0` 全件通過、`ruff`、`pip-audit` 脆弱性 0 件、`npm audit --audit-level=high` High/Critical 0 件、`tsc`、`eslint`、Vitest `23` ファイル / `80` 件、Next.js `40` ルート項目 / 静的 `29` ページビルド、Playwright E2E `4` 件通過、`validate-licenses.js` `0 error / 0 warning`、CycloneDX `1.6` Python（`80`）・Node（`670`）SBOM ＋ `sha256sum -c` 検証済み、`docker compose config --quiet`、`python3 -S` 標準ライブラリ CLI 確認、および `SectorTail-v0.0.7.zip` ドライラン `879` ファイル）。
  - **GitHub CI・`release.yml` 適合性**: SSOT 同期マニフェスト（`frontend/package.json`, `frontend/package-lock.json`, `frontend/src/lib/appInfo.generated.json`, `frontend/public/manifest.json`, `pyproject.toml`）がすべて `data/app-info.json`（`0.0.7`）と一致し `sync-app-info.js` の冪等性を確認済み。全 `77` 日英ドキュメントペアが `check_docs_sync.py --strict --require-full-tree` および `--check-git-diff origin/main` を通過し、`frontend/src/**` の変更により `design-lint.yml` も問題なく起動します。
  - **アップグレード案内**: すでに `v0.0.6` を運用中の環境は Web UI `/admin/update` からそのまま更新可能です。`v0.0.4`〜`v0.0.5`（`systemd` `/opt/sectortail`・`start-termux-prod.sh`・グローバル `NODE_ENV=production`）および `v0.0.1`〜`v0.0.3` からは初回のみ CLI／インストーラ／Docker で `v0.0.7` へ更新してください。

---

## 2. ドメイン別監査サマリー

| 監査ドメイン | 判定 | 検証根拠 |
|---|---|---|
| **監視・プロトコル Ping・アップグレード** | **PASS** | [`server_capabilities.py`](../../../backend/services/server_capabilities.py)、[`server_protocol_ping.py`](../../../backend/services/server_protocol_ping.py)、[`server_download.py`](../../../backend/services/server_download.py)、[`server_upgrade.py`](../../../backend/services/server_upgrade.py) を `test_protocol_ping_and_capabilities.py`（`6` 件）および `test_bedrock_and_core_upgrade.py`（`4` 件）で検証済み。 |
| **プレイヤー検知・スケジューラ・Discord 基盤** | **PASS** | 統合版/Java 入退室パーサー、2000 行カーソル修正、Discord REST API v10、42 変数エンジン、2D/3D アバター、`attachment://server-icon.png`、および `DiscordMessageTemplate`（44 モデル目）をバックエンドテスト全 `786` 件で検証済み。 |
| **レスポンシブ UI・ヒント・ガバナンス** | **PASS** | 項目別 `+ 変数` ピッカー、`DiscordResponsiveWorkspace`、スマホプレビュー、スケジューラ折りたたみレイアウト、横断ヒント/プリセットを Vitest（`23` ファイル / `80` 件）、Playwright E2E（`4` 件）、`check_design.py`、`check_i18n.py`（`6943`/`6943` キー）、`check_comments.py --strict`（`866` ファイル）、`check_spdx.py`（`891` ファイル）、`check_docs_sync.py`（`77` ペア）、`validate-licenses.js`（`0 error / 0 warning`）、および `879` ファイルアーカイブドライランで検証済み。 |

---

## 3. 残存未検証項目

- `[Unverified: Full Docker image build (docker build -t sectortail:ci-test .), reason: ローカル環境で Docker デーモンソケットが停止中 (DOCKER_DAEMON=DOWN), how to verify: dev push 後の GitHub Actions security-and-container で確認]`
- `[Unverified: Windows CI マトリクス (windows-latest Python 3.11/3.13, Node 20.18/22)・Android Termux 実機・外部 Mojang/mc-heads.net/GeyserMC/Discord 実通信・ステージング /admin/update v0.0.6->v0.0.7・タグ v0.0.7 での GitHub Actions release.yml 実行, reason: 作業環境が Linux のみで Windows/Termux 実機やリモート push/tag 権限がなく外部 HTTP はモックテストのため, how to verify: dev push・CI/PR 通過・main マージ・v0.0.7 タグ作成後に 5 アセット公開とステージング更新をスモーク確認]`
