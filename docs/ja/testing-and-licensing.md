# テスト・品質監査ゲート・OSS ライセンス管理ガイド (`docs/ja/testing-and-licensing.md`)

> **Language / 言語**: [English](../en/testing-and-licensing.md) | **日本語**

本ガイドでは、SectorTail の自動テストスイート、7 種の静的コンプライアンス監査スクリプト、CI / リリース自動化パイプライン、および `GPL-3.0-or-later` ライセンス・帰属 JSON・SBOM 管理手順を定義します。

---

## 1. 自動テストおよび静的品質チェック一覧

バックエンドおよび静的チェックはリポジトリルートから、フロントエンド検証は `frontend/` 配下から実行します:

| 対象領域 | 実行コマンド | 検証内容 |
|---|---|---|
| **Python 静的解析** | `ruff check backend scripts` | 構文・インポート順序・禁止パターン等の検証 |
| **バックエンドテスト** | `.venv/bin/python -m pytest -W default backend/tests` | FastAPI API、認証/CSRF、アーカイブ、RBAC、ロギング、更新基盤、スクリプト検証 |
| **型チェック・ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | TypeScript 厳格型検査および Next.js ESLint |
| **フロントエンド単体テスト** | `cd frontend && npm run test:unit` | Vitest によるロジック・ヘルパー単体検証 |
| **本番ビルド検証** | `cd frontend && npm run build` | Next.js App Router ビルド、CSS、Service Worker バンドル生成 |
| **ブラウザ E2E スモーク** | `cd frontend && npm run test:e2e` | Playwright Chromium による起動・リダイレクト・ログイン検証 |
| **SSOT 同期検証** | `python3 scripts/check_app_info_sync.py` | `data/app-info.json` と 10 件のメタデータ対象、および文書内の全バージョン表記・最新リリースリンクの一致検査 |
| **設定整合性検証** | `python3 scripts/check_config.py` | `.env.example`、`Settings`、`NEXT_PUBLIC_*` 機密隔離検査 |
| **コメント規約検査** | `python3 scripts/check_comments.py --strict` | `EN:`/`JA:` バイリンガルコメントおよび禁止表現・死にコード検出 |
| **SPDX ヘッダー検査** | `python3 scripts/check_spdx.py` | `Copyright (C) 2026 SectorSky` ＋ `SPDX-License-Identifier: GPL-3.0-or-later` 検査 |
| **i18n 対称性検査** | `python3 scripts/check_i18n.py` | `en_US.json` / `ja_JP.json` キー一致・プレースホルダー整合検査 |
| **UI デザイン規約検査** | `python3 scripts/check_design.py` | 許可注釈外の生 HEX・任意色クラス混入、`text-xs`（13px）より小さい文字、および 300 行を超えるコンポーネントを検出 |
| **日英文書同期検査** | `python3 scripts/check_docs_sync.py --strict --require-full-tree` | 対訳存在・先頭リンク・相対リンク実在・H1/H2/コードブロック対称性、およびコードから導出できる記載値の検証（`scripts/doc_facts.py`） |

---

## 2. CI およびリリースワークフロー (`.github/workflows/`)

- **[ci.yml](../../.github/workflows/ci.yml)**: `PYTHONUTF8=1` を有効化した上で、クリーン状態の Ubuntu / Windows（Python `3.11`, `3.13`、Ubuntu のみ `3.12` も実行）マトリックスのバックエンド検証（ローカル `./servers/`・バニラキャッシュ非依存、Python 3.11 標準ライブラリ互換、Windows `SO_EXCLUSIVEADDRUSE`＋ループバック検査、NTFS `ZipFile` 即時解放、TCP 接続失敗と通信遅延の分離、CRLF 正規化マニフェスト比較を網羅）、Ubuntu / Windows（Node `20.18` / `22`、単体テスト環境 `happy-dom`）マトリックスのフロントエンド検証および `check_design.py`、Playwright E2E、`pip-audit`（`backend/requirements.txt` と `backend/requirements-termux.txt`、上流未修正かつ未使用 `PIL.ImageMath` 経路の `Pillow 13.0.0` `CVE-2026-137940` を暫定除外）、`npm audit --audit-level=high`、`docker compose config --quiet` と `docker build`、7 種の静的スクリプト監査、PR の日英片側更新防止チェック（`--check-git-diff`）を実行します。
- **[lint.yml](../../.github/workflows/lint.yml)**: `PYTHONUTF8=1` 環境で `ruff` に加えて `pydantic` / `pydantic-settings` を導入し、push / pull_request 時に `ruff check backend scripts` および静的監査スクリプト（`check_app_info_sync.py`, `check_config.py`, `check_comments.py --strict`, `check_spdx.py`, `check_i18n.py`, `check_docs_sync.py --strict --require-full-tree`）を実行します。
- **[design-lint.yml](../../.github/workflows/design-lint.yml)**: `frontend/src/**`, `DESIGN.md`, `DESIGN.ja.md`, `docs/design-tokens.json`, `scripts/check_design.py` 変更時に `python3 scripts/check_design.py` を実行します。
- **[release.yml](../../.github/workflows/release.yml)**: `v*.*.*` タグプッシュ時に `data/app-info.json` とのバージョン完全一致検証、`sync-app-info`＋`git diff --exit-code` と全リリース前ゲートを実行し、`build_release_archive` で `SectorTail-v<version>.zip`、SHA-256 ダイジェスト（`.sha256` および `SHA256SUMS.txt`）、および検証済み Python（`cyclonedx-py environment ... --pyproject pyproject.toml --of JSON --sv 1.6 --validate`）/ Node.js CycloneDX 1.6 SBOM を生成して GitHub Releases へ公開します（公開作業の全体手順は [リリース作業ガイド](release-guide.md) を参照）。

---

## 3. プロジェクトライセンス・SPDX・サードパーティ帰属管理

SectorTail 本体のライセンスは **GNU General Public License v3.0 以降 (`GPL-3.0-or-later`)** です（[LICENSE](../../LICENSE) および [NOTICE](../../NOTICE) 参照）。

サードパーティ OSS のライセンス一覧は `data/license/` に格納され、管理画面内の [AboutAppModal.tsx](../../frontend/src/components/about/AboutAppModal.tsx) から閲覧できます:
- [`data/license/node-licenses.json`](../../data/license/node-licenses.json): Node.js 依存パッケージ帰属一覧（`557` パッケージ収録、`license-checker-rseidelsohn` で抽出）。
- [`data/license/python-licenses.json`](../../data/license/python-licenses.json): 標準＋Termux 要件を含む Python パッケージ帰属一覧（`127` パッケージ収録、ルート `.venv` 内の `pip-licenses` で抽出）。

依存パッケージを追加・変更した際は、ローカル絶対パス等のホスト情報を自動除去しつつ両 JSON を再生成・検証してください:

```bash
# ルート .venv に backend 開発依存（pip-licenses 等）を導入しておく
.venv/bin/python -m pip install -r backend/requirements-dev.txt

cd frontend
npm run licenses           # generate-licenses.js + validate-licenses.js を連続実行
npm run validate-licenses  # または node scripts/validate-licenses.js
```

次の 2 つの同梱アセットには個別の条件があり、[NOTICE](../../NOTICE) にも記載しています。
- **Rounded M+ 1c**（[frontend/src/app/fonts/](../../frontend/src/app/fonts/OFL.txt)）: SIL Open Font License 1.1。サブセットは [scripts/build_ui_fonts.py](../../scripts/build_ui_fonts.py) で再生成できます。
- **キャラクター画像**（[frontend/public/images/cast/](../../frontend/public/images/cast/LICENSE.ja.md)）: GPL の対象外です。改変版を配布する場合は削除または差し替えが必要です。画像がない場合、アプリはロゴを表示します。

---

## 4. ライセンスバリデータ規定と SBOM 生成

[frontend/scripts/validate-licenses.js](../../frontend/scripts/validate-licenses.js) は `GPL-3.0-or-later` とのライセンス互換性判定（`evaluateGpl3Compatibility`）、`UNLICENSED` / `UNKNOWN`（`LICENSE_UNKNOWN`）や欠落・50 文字未満の極端に短い本文（`TEXT_MISSING` / `TEXT_TOO_SHORT`：ERROR 判定で終了コード `1`）、複合 SPDX 条項欠落（`LICENSE_COMPONENT_MISSING`）、およびロックファイル／requirements 同期チェック（`validateNodeLockfileSync` / `validatePythonRequirementsSync`）を実行します。条文終端が切り詰められた疑い（`TEXT_SUSPECTED_TRUNCATED`：同梱ファイル・SPDX 正典追補を除く）は WARN として出力し、`data/license/validation-report.json` を生成します。上流パッケージが本文を同梱していない場合は i18n キー `licenses.missing_text` で UI 上フォールバック表示する設計です。

CycloneDX 1.6 JSON SBOM の手動出力例:

```bash
# Node.js SBOM (frontend/ 配下で実行)
cd frontend && npm run sbom > ../node.sbom.cdx.json

# Python SBOM (cyclonedx-bom 導入済みの .venv を対象に実行)
cyclonedx-py environment .venv --pyproject pyproject.toml --of JSON --sv 1.6 --validate -o python.sbom.cdx.json
```

---

## 5. プッシュ前ローカル CI 一括検証

[AGENTS.ja.md](../../AGENTS.ja.md) 第 4 節のゲートはすべての変更で必須です。`dev` や `main` へプッシュする前には、`docker build` と E2E も含む以下の全手順を実行します（`pip-audit` を含む `backend/requirements-dev.txt` を `.venv` へ導入しておいてください）。リポジトリルートおよび `frontend/` から以下の一連コマンドを実行し、バックエンド・フロントエンド・静的監査・脆弱性スキャン・コンテナ定義・E2E の全 CI ゲートを通過することを確認してください:

```bash
# 1. バックエンド静的解析・全件テスト・脆弱性監査（リポジトリルート）
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# 2. 全 7 種の静的コンプライアンス監査（リポジトリルート）
.venv/bin/python scripts/check_app_info_sync.py
.venv/bin/python scripts/check_config.py
.venv/bin/python scripts/check_comments.py --strict
.venv/bin/python scripts/check_spdx.py
.venv/bin/python scripts/check_i18n.py
.venv/bin/python scripts/check_design.py
.venv/bin/python scripts/check_docs_sync.py --strict --require-full-tree

# 3. Docker Compose 構文検証とイメージビルド（リポジトリルート）
docker compose config --quiet
docker build -t sectortail:ci-test .

# 4. フロントエンドクリーン導入・脆弱性検査・ビルド・SBOM・ライセンス検証・E2E（frontend/ 配下）
cd frontend
npm ci
npm audit --audit-level=high
npm run sync-app-info
npx tsc --noEmit
npm run lint
npm run test:unit
npm run build
npm run sbom > /dev/null
node scripts/validate-licenses.js
npm run test:e2e
```
