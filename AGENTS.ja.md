# SectorTail 開発・AI エージェント総合ガイド (`AGENTS.ja.md`)

> **Language / 言語**: [English (AGENTS.md)](AGENTS.md) | **日本語**

本ファイルは、**SectorTail** リポジトリ全体における開発者および AI コーディングエージェント向けの正規総合ルールブックです。特定の AI モデル・ベンダー・エディタ製品に依存しない記述で構成されています。

**適用優先順位**: サブディレクトリガイド（[backend/AGENTS.ja.md](backend/AGENTS.ja.md)、[frontend/AGENTS.ja.md](frontend/AGENTS.ja.md)）と矛盾が生じる場合は、常にルート直下の `AGENTS.md` / `AGENTS.ja.md` が最優先されます。

---

## 1. 最初に読む順序・目的別参照マップ・必須 13 領域

### 最初に読む順序
1. 本ルートファイル（[`AGENTS.md`](AGENTS.md) / `AGENTS.ja.md`）を確認する。
2. 変更対象に応じてサブディレクトリガイド（[`backend/AGENTS.ja.md`](backend/AGENTS.ja.md) または [`frontend/AGENTS.ja.md`](frontend/AGENTS.ja.md)）を確認する。
3. 対象ソース・既存テスト・下表の目的別ドキュメント（および [`docs/ja/index.md`](docs/ja/index.md) のドキュメント総合案内）を確認する。
4. 用語・不変識別子・i18n 命名の統一には [`docs/ja/glossary.md`](docs/ja/glossary.md)（[English](docs/en/glossary.md)）を参照する。

### 作業目的別クイック参照マップ

| 作業内容 | 必読ドキュメント | 必須検証コマンド |
|---|---|---|
| **UI・レイアウト・スタイル変更** | [`DESIGN.ja.md`](DESIGN.ja.md)、[`frontend/AGENTS.ja.md`](frontend/AGENTS.ja.md)、[`globals.css`](frontend/src/app/globals.css) | `check_design.py`, `tsc`, `eslint`, `vitest`, `next build` |
| **API・DB・認証・SFTP 変更** | [`backend/AGENTS.ja.md`](backend/AGENTS.ja.md)、[`api-and-websocket.md`](docs/ja/api-and-websocket.md)、[`database.md`](docs/ja/database.md)、[`security-model.md`](docs/ja/security-model.md) | `ruff`, `pytest`, `check_config.py` |
| **バックアップ・インポート・スケジューラ／監視・更新** | [`import-and-backup.md`](docs/ja/import-and-backup.md)、[`automation-and-monitoring.md`](docs/ja/automation-and-monitoring.md)、[`updating-and-rollback.md`](docs/ja/updating-and-rollback.md) | `pytest`, `check_config.py` |
| **画面表示文言・言語パック追加** | [`開発ガイド — i18n`](docs/ja/development.md#internationalization-i18n)、[`data/lang/ja_JP.json`](data/lang/ja_JP.json) | `check_i18n.py` |
| **ドキュメント・ガバナンス編集** | [`ドキュメント総合案内`](docs/ja/index.md)、[`check_docs_sync.py`](scripts/check_docs_sync.py) | `check_docs_sync.py --strict --require-full-tree` |
| **依存追加・バージョン・リリース作業** | [`data/app-info.json`](data/app-info.json)、[`リリース作業ガイド`](docs/ja/release-guide.md)、[`testing-and-licensing.md`](docs/ja/testing-and-licensing.md)、[`FINAL_RELEASE_AUDIT.ja.md`](docs/release/v0.0.15/FINAL_RELEASE_AUDIT.ja.md)、[`NOTICE`](NOTICE) | `sync-app-info.js`, `check_app_info_sync.py`, `validate-licenses.js` |

### ドメイン別ナビゲーション（必須 13 領域）

| # | 領域 | 参照先ドキュメント |
|---|---|---|
| 1 | **プロジェクトの目的・構成** | [README.ja.md](README.ja.md)、[システムアーキテクチャ](docs/ja/architecture.md) |
| 2 | **必須ルール・禁止事項** | 本書 セクション 2〜4、[`.env.example`](.env.example) |
| 3 | **アーキテクチャ** | [システムアーキテクチャ](docs/ja/architecture.md) |
| 4 | **機能仕様** | [ユーザーガイド](docs/ja/user-guide.md)、[インポートとバックアップ](docs/ja/import-and-backup.md)、[自動化と監視](docs/ja/automation-and-monitoring.md) |
| 5 | **API・データベース** | [API・WebSocket 仕様](docs/ja/api-and-websocket.md)、[データベース設計](docs/ja/database.md) |
| 6 | **開発環境** | [開発ガイド](docs/ja/development.md) |
| 7 | **テスト・品質基準** | [テストとライセンス](docs/ja/testing-and-licensing.md) |
| 8 | **セキュリティ規約** | [セキュリティ設計モデル](docs/ja/security-model.md)、[SECURITY.ja.md](SECURITY.ja.md) |
| 9 | **国際化 (i18n) 更新ルール** | [開発ガイド — 国際化 (i18n)](docs/ja/development.md#internationalization-i18n) |
| 10 | **UI・デザイン規約** | [DESIGN.ja.md](DESIGN.ja.md)、[docs/design-tokens.json](docs/design-tokens.json)、[Globals CSS](frontend/src/app/globals.css) |
| 11 | **ライセンス・SPDX 帰属表示** | [テストとライセンス](docs/ja/testing-and-licensing.md)、[LICENSE](LICENSE)、[NOTICE](NOTICE) |
| 12 | **日英ドキュメント同期ルール** | [ドキュメント総合案内](docs/ja/index.md)、[check_docs_sync.py](scripts/check_docs_sync.py) |
| 13 | **リリース・更新ホワイトリスト規約** | [リリース作業ガイド](docs/ja/release-guide.md)、[更新とロールバック](docs/ja/updating-and-rollback.md)、[update_archive.py](backend/services/update_archive.py) |

---

## 2. 絶対に遵守すべき技術・品質ルール

1. **アプリケーション情報の Single Source of Truth (`data/app-info.json`)**:
   - アプリケーション名称・バージョン（`0.0.15`）・著作権・ライセンス定義の正本は [data/app-info.json](data/app-info.json) のみです。
   - `frontend/package.json` や `frontend/src/lib/appInfo.generated.json` を直接手編集しないでください。`data/app-info.json` を変更した場合は必ず `node frontend/scripts/sync-app-info.js` を実行し、`python3 scripts/check_app_info_sync.py` で整合性を検証します。
2. **UI デザインガイドライン準拠 (`DESIGN.ja.md`)**:
   - UI を変更する前に必ず [DESIGN.ja.md](DESIGN.ja.md) と [frontend/src/app/globals.css](frontend/src/app/globals.css) を確認してください。
   - HEX 直書きや任意色クラスは禁止です（`@theme` トークン `bg-pastel-blue` / `dark:bg-dream-surface` / `text-dream-neon-pink` や `.card-puffy` / `.btn-puffy*` を使用。外部サービス固定色のみ [check_design.py](scripts/check_design.py) の規定に従ってコメント理由を明記）。
   - フラット要素を新規追加せず（`rounded-xl` 以上・影・微グラデーション）、`dark:` バリアントを併記し、Disabled は `opacity` 減色、ローディングは `LoadingSpinner` / `.loading-dot` を使用します。1 ファイル 300 行を超える場合は UI とカスタムフックへ分割します（`check_design.py` で検査。同スクリプトの `OVERSIZED_COMPONENT_BASELINE` にある既存超過ファイルは行数を増やさないこと）。
   - `globals.css` のトークンを変更した場合は、`DESIGN.md`、`DESIGN.ja.md`、`docs/design-tokens.json` も同じ変更セットで更新します。
3. **日英 i18n の完全対称性**:
   - UI 文字列のハードコードは禁止です。`data/lang/en_US.json` と `data/lang/ja_JP.json` の双方へ同一キーを追加して `t('key')` で参照し、バックエンドの翻訳対象エラーは `i18n:` 形式で返却し、`python3 scripts/check_i18n.py` で検証します。
   - ユーザーが追加したカスタム言語ファイル（`update_archive.py` の `is_custom_lang_file` 判定対象）は上書き・削除対象から保護します。
4. **セキュリティと隔離境界**:
   - バックエンドでは Pydantic v2、`joserfc` (JWT)、`argon2-cffi` (Argon2id) を使用します（`python-jose`・`passlib` は使用禁止）。
   - パス隔離（`resolve_within`）、アーカイブ展開・Symlink・展開容量制限、SSRF IP/ホスト検証、CSRF（`X-CSRF-Token`）＋ `HttpOnly` Cookie、高権限再認証（`X-Reauth-Token`）、機密情報のログ非出力を厳守します。
   - バックエンドの生 `print()` とフロントエンドの生 `console.*`（`@/lib/logger` 内部を除く）は禁止です。また Minecraft プロセス標準出力・標準エラー出力はシステムロガーへ混入させず `logs/instances/<server_id>.log` へ分離します。
   - `.env` の設定は、すべて [setting_registry.py](backend/core/setting_registry.py) で「アプリ上で変更可能」か「`.env` のみ（理由付き）」に分類し、`python3 scripts/check_config.py` で検証します。値を間違えると、起動できない、利用者がログインできない、防御が弱まる、更新の入手元が変わる、のいずれかになる設定は `.env` に残します。秘密の値と公開範囲を広げる設定には `protected=True` を付けます。アプリから `.env` を書き換えてはいけません。
5. **日英 2 言語ソースコメント・SPDX ヘッダー・初期リリース基準**:
   - 新規作成・編集したソース／スクリプト先頭には `Copyright (C) 2026 SectorSky` と `SPDX-License-Identifier: GPL-3.0-or-later` ヘッダーを付与します（`python3 scripts/check_spdx.py`）。
   - モジュール先頭・クラス・主要関数・重要インラインコメントは英語（`EN:`）と日本語（`JA:`）を併記し、処理の理由（Why）を現在形で記述します。作業時の仮番号、過去比較表現、コメントアウトされた死にコードは一切残しません（`python3 scripts/check_comments.py --strict`）。
6. **クロスプラットフォーム互換性と更新ホワイトリスト保護**:
   - **Ubuntu / Linux**・**Windows 10/11**・**Docker**・**Android Termux（実験的対応）** の動作互換性を維持し、ポートやディレクトリは `.env` / `backend/core/config.py` から解決します。
   - `servers/`、`backups/`、`data/java/`、`data/tunnels/`、`java_runtimes/`、`.env`、`.venv/`、`node_modules/` をリリース／更新アーカイブの同期対象（`APP_CODE_TARGETS` / `CLEAN_SYNC_DIRS`）に絶対に含めず、[update_archive.py](backend/services/update_archive.py) の `RELEASE_EXCLUDED_REL_*` および `PROTECTED_REL_*` 保護を維持します。
7. **バイリンガル文書の同時更新**:
   - 対訳管理対象の英語・日本語ドキュメントを編集する際は、相手側言語（`*.ja.md` / `docs/ja/*.md` 等）も同一変更内で構造整合性を保って更新します（`python3 scripts/check_docs_sync.py --strict --require-full-tree`）。
8. **既存機能・動作互換性の保護**:
   - 実装・修正前に既存テストと各 OS スクリプトの挙動を確認し、16 種のサーバー種別、RBAC / `must_change_password` 強制ゲート、冪等 `_run_migrations`、文書化済みの API・CLI 契約を明示指示なく破壊しないでください。
9. **サードパーティライセンス・Mojang 資産非同梱原則**:
   - Mojang 権利資産（`client.jar`、バニラ `en_us.json` / `ja_jp.json` 等）を Git や配布 ZIP に絶対に含めないでください。Python / Node パッケージを追加・更新した場合は `GPL-3.0-or-later` 互換性を確認し、`data/license/{node,python}-licenses.json` と `NOTICE` を更新して `node frontend/scripts/validate-licenses.js` をパスさせてください。
10. **CI マトリックス・クリーン環境互換性**:
    - すべての変更は、事前に生成された `.env`・`./data/`・`./servers/` 配下のキャッシュアセットに依存しないクリーンチェックアウト上で、**Ubuntu**・**Windows**・Python **3.11 / 3.12 / 3.13**（`release.yml` が用いる Python `3.12` を含む）・Node.js **20.18 / 22**（`20.9+` は導入スクリプトの下限）・Docker（`node:22-bookworm-slim`）のすべてを通過する必要があります。
    - Python 3.11 標準ライブラリ互換性を維持し（`shutil.rmtree(..., onexc=...)` 等の Python 3.12+ 専用引数は `sys.version_info >= (3, 12)` で分岐して `onerror=` を使用）、Python テキスト入出力（`open` / `.read_text` / `.write_text`）での `encoding="utf-8"` 明示、CLI スクリプトでの `sys.stdout` / `sys.stderr` UTF-8 再設定、SQLite スキーマの事前初期化と `contextlib.closing` によるハンドル解放、Windows 環境（`os.name == "nt"`）での `ZipFile` 読み取り毎クローズ（`[WinError 32]` ロック防止）、Windows ソケット検査での `SO_EXCLUSIVEADDRUSE`＋ループバック検証および TCP 接続確立失敗と通信遅延の分離、更新前後のテキスト依存マニフェスト比較時の CRLF 正規化、`database.AsyncSessionLocal` の動的解決、`get_app_setting*` へのアクティブ `db` セッション引き渡し、`expire_on_commit=False` 共有セッションでの ORM `update(Model)` / `delete(Model)` 使用（Core `Table.update()` / `Table.delete()` 禁止）、および非 `exc_info` `logger.*` 呼び出しでの `str(exc)` 文字列化を遵守します。
    - `frontend/package.json`（`overrides` 含む）および `frontend/package-lock.json`（`lockfileVersion: 3`）は Node.js `20.18` / `22` 互換（`engines`・`npm ci`・`npm audit --audit-level=high`）を保ちつつ最小差分を維持し（新しい npm による不要な `inBundle` 差分や Node `22.13+` 専用依存への昇格を避ける）、`data/license/node-licenses.json`（`validate-licenses.js` でエラー・警告 0 件）を必ず同期します。Windows CI の `npm ci` では共有 `actions/setup-node` `cache: 'npm'` を使わず、試行毎の `RUNNER_TEMP` `--cache`・`--maxsockets=4`・クリーン再試行で実行し、`npm install` や `--force` への緩和は行いません。
    - 最終編集後に第 4 節の全ゲートを実行し、ビルドやツール実行で副次的に生じた不要差分（`frontend/next-env.d.ts`、未変更時の `data/license/python-licenses.json` やタイムスタンプのみの `data/license/validation-report.json`）を戻した上で、`git status -s` を確認してからコミット・プッシュを行ってください。

---

## 3. 標準エージェント作業・検証・報告プロトコル

### 作業前確認チェックリスト (Pre-Work Verification Checklist)

コードやドキュメントを編集する前に必ず以下を実施してください:
1. 対象ファイルおよび関連テストを直接読み込み、実在するシンボル名・シグネチャ・ルート・OS 分岐を確認する。
2. 対象領域のサブディレクトリガイド（[backend/AGENTS.ja.md](backend/AGENTS.ja.md)、[frontend/AGENTS.ja.md](frontend/AGENTS.ja.md)）を確認し、競合時は本ルートファイルを優先する。
3. 変更に伴う連動更新対象（`data/app-info.json` -> `sync-app-info.js`、`globals.css` -> `DESIGN.{md,ja.md}` + `docs/design-tokens.json`、依存追加 -> `data/license/*.json`、文書 -> EN/JA 対訳ペア）を、下表を使って特定する。

### 変更時の連動更新マップ (Change-Driven Update Map)

以下の記載は、元になる情報が変わるたびに古くなります。同じ変更セットで該当箇所をすべて更新してください。更新漏れがあると、右列の検査が失敗します。

| 変更内容 | 同時に更新する箇所 | 検査 |
|---|---|---|
| **バージョン更新**（`data/app-info.json`） | [リリース作業ガイド](docs/ja/release-guide.md) 第 2 節の全項目。`README`・`AGENTS`・`docs/{en,ja}/{index,configuration,user-guide,updating-and-rollback}.md`・`bug_report.yml` のバージョン表記と最新リリースへのリンクを含む | `check_app_info_sync.py` |
| **ORM モデル・ルーター／マウント・画面・フック・画像アセット・常設ガイド・必須アーカイブファイル・ライセンス収録数の増減** | `README`・`backend/AGENTS`・`DESIGN` 第 8 節・`docs/{en,ja}/{architecture,api-and-websocket,database,index,release-guide,testing-and-licensing}.md` の件数 | `check_docs_sync.py --require-full-tree`（`scripts/doc_facts.py`） |
| **CI マトリックス・Docker ベースイメージ・対応 Node.js／Python** | `pyproject.toml` の classifiers、`setup-ubuntu.sh`・`install-ubuntu-service.sh` の NodeSource 版、前掲ルール 10、`README` の動作要件、`getting-started.md` 第 1 節、`development.md` 第 6 節、`testing-and-licensing.md` 第 2 節 | `check_docs_sync.py --require-full-tree` |
| **`.env` の設定の追加・名前の変更・削除** | `backend/core/config.py`・`.env.example`・`backend/core/setting_registry.py`・`docs/{en,ja}/configuration.md`。アプリ上で変更可能な設定は、見出し・入力欄・検索の項目も含む。手順は [開発ガイド](docs/ja/development.md#adding-an-env-setting) | `check_config.py`（両言語の見出しと、設定リファレンスの表の設定名・範囲を含む）。検索の項目・入力欄・単位は `runtimeSettings.test.tsx` |
| **`pip-audit` の除外指定**（`ci.yml` の `--ignore-vuln`） | 文書内のすべての `pip-audit` コマンド。修正版の公開後は全箇所から削除する | `check_docs_sync.py --require-full-tree` |
| **対訳文書の編集** | `docs/{en,ja}/index.md` 双方の対応表の行と最終確認日 | 行の有無と日英の日付一致は自動検査。日付が最新かどうかは手動で確認 |

導出できる件数やバージョン表記を文書へ新しく書く場合は、`scripts/doc_facts.py` または `scripts/check_app_info_sync.py` にも登録するか、数値を書かないでください。

### 推測禁止ルール (No-Guessing Rule)

- ファイルパス、API エンドポイント、環境変数名、既定値、コマンド結果を記憶だけで記載・断言しないでください。
- 確認できない事項を勝手に補完せず、実コードまたは実コマンド出力から確認するか、設計判断が必要な点だけを端的な選択肢でユーザーへ確認してください。

### 未確認事項の標準報告フォーマット

ツール未導入・権限不足・対象 OS や実機環境の不在等により直接検証できない項目がある場合、「確認済み」「パス」と偽らず以下の統一形式で必ず明示してください:

```text
[Unverified: <検証できなかった項目>, reason: <ツール不足 / 権限 / OS環境 / 認証情報などの理由>, how to verify: <再現可能なコマンドまたは手動確認手順>]
```

### 標準完了報告テンプレート

作業完了時は以下の構成で簡潔に事実のみを報告してください:

```markdown
## 変更概要 (Summary)
- 作成・更新・削除した正確なファイルパス一覧
- 確認済みの変更内容の要約

## 実行済み検証 (Verification Executed)
- **最終編集後**に実行したコマンドと、出力された正確な件数・結果（推測・補完なし）

## 各種整合性チェック (Compliance Checks)
- コメント規約・日英文書同期 (`check_comments.py --strict`, `check_docs_sync.py --strict --require-full-tree`)
- i18n・SPDX・SSOT・デザイン・設定 (`check_i18n.py`, `check_spdx.py`, `check_app_info_sync.py`, `check_design.py`, `check_config.py`)

## 未確認・残課題 (Unverified / Residual Items)
- 該当があれば `[Unverified: ...]` を列挙、なければ「なし」
```

---

## 4. サブディレクトリガイドと必須検証コマンド

各ディレクトリ固有の詳細規約は以下に記載しています（競合時は本ファイルが優先されます）:
- [backend/AGENTS.ja.md](backend/AGENTS.ja.md)（[English](backend/AGENTS.md)）
- [frontend/AGENTS.ja.md](frontend/AGENTS.ja.md)（[English](frontend/AGENTS.md)）

```bash
# バックエンド静的解析・テスト（リポジトリルートから実行）
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off

# リポジトリ全体の静的整合性チェック群
python3 scripts/check_app_info_sync.py
python3 scripts/check_config.py
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_i18n.py
python3 scripts/check_design.py
python3 scripts/check_docs_sync.py --strict --require-full-tree

# コンテナ定義構文チェック（リポジトリルートから実行）
docker compose config --quiet

# フロントエンド検証（frontend/ 配下で実行）
npm ci && npm audit --audit-level=high && npm run sync-app-info && npx tsc --noEmit && npm run lint && npm run test:unit && npm run build && node scripts/validate-licenses.js && npm run sbom > /dev/null
```

**ゲートの区分**: 上記はすべての変更で、最終編集後に実行します。`dev`／`main` へのプッシュ前とリリース前には、`docker build -t sectortail:ci-test .` と `(cd frontend && npm run test:e2e)` も実行します。E2E は画面遷移・認証・起動処理を変更した場合にも必須です。全手順は [テストとライセンス](docs/ja/testing-and-licensing.md) 第 5 節にあります。環境の制約で実行できないゲートは `[Unverified: ...]` で報告してください。
