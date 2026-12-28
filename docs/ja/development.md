# 開発環境・コーディング規約・i18n ガイド (`docs/ja/development.md`)

> **Language / 言語**: [English](../en/development.md) | **日本語**

本ガイドでは、開発環境の構築、デバッグ手順、日英 2 言語ソースコメントおよび SPDX ヘッダー規約、国際化（i18n）ルール、ならびに UI 実装方針を解説します。

---

## 1. ローカル開発環境の構築

SectorTail はリポジトリルート直下の **統一 `.venv`**（`backend/requirements.txt`、Android Termux 実験環境では `backend/requirements-termux.txt`）と `frontend/` 配下の Node.js `20.9+` を使用します（`20.9` は導入下限です。開発には CI 検証済みの `20.18` または `22` を使用してください）。

```bash
# Ubuntu / Linux 向け開発環境セットアップと起動
bash setup-ubuntu.sh
.venv/bin/python -m pip install -r backend/requirements-dev.txt
bash start-ubuntu-dev.sh
```

```bat
REM Windows 向け開発環境セットアップと起動 (事前に setup-windows.ps1 を実行済みであること)
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
start-windows-dev.bat
```

- 起動スクリプトは既存の `.env` を保護しつつ未作成時のみ `scripts/init_env.py` で `.env` を初期化します。
- `backend/.venv` のような重複仮想環境は作らず、テスト・リンター・起動コマンドはすべてルート直下の `.venv` で統一実行します。

---

## 2. デバッグとログ確認手順

- **API リロードと Swagger UI**: 隔離された開発環境でのみ `.env` に `APP_DEBUG=true` を指定すると `/api/docs`（Swagger UI）、`/api/redoc`、`/openapi.json`、および `backend/main.py` 直接起動時の Uvicorn 自動リロードが有効になります（本番環境では必ず `APP_DEBUG=false`）。
- **構造化ログの確認**: `LOG_LEVEL=DEBUG` 指定時は `logs/app/api_YYYY-MM-DD.log` に詳細ログが出力され、ブラウザ上の `@/lib/logger` エラーは `logs/client/frontend_YYYY-MM-DD.log` へ集約されます。
- **ロギング禁止事項**: バックエンドでの生 `print()` およびフロントエンド（`@/lib/logger` 内部を除く）での生 `console.*` は禁止です。また Minecraft サーバー出力をシステムロガーへ混入させてはなりません。

---

## 3. ソースコードコメント規約と SPDX ヘッダー

すべての追跡対象コードおよびスクリプトは以下の品質基準を満たす必要があります:

- **著作権表記と SPDX ヘッダー**: 新規作成・変更ファイルの先頭 15 行以内に `Copyright (C) 2026 SectorSky` と `SPDX-License-Identifier: GPL-3.0-or-later` を記載します（`python3 scripts/check_spdx.py`）。
- **日英 2 言語併記 (`EN:` / `JA:`)**:
  - ファイル先頭モジュールコメント、クラス・主要関数・カスタムフックの Docstring / JSDoc、および重要インラインコメントは英語（`EN:`）と日本語（`JA:`）を併記します。
  - 単なる構文の説明ではなく、「なぜその制約・ロック・OS 分岐が必要か」を現在形で明記します。
- **禁止表現（CI・監査で検査）**:
  - 開発途中の仮管理番号、過去の改修経緯との比較表現、およびコメントアウトされた不要コード（Dead Code）を残さないでください。
- コミット前に必ず以下の厳格検査を実行します:

```bash
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
```

---

<a id="internationalization-i18n"></a>
## 4. 国際化 (i18n) 更新ルール

SectorTail は標準辞書 [en_US.json](../../data/lang/en_US.json) と [ja_JP.json](../../data/lang/ja_JP.json)、およびフォールバック辞書 [i18nFallbacks.ts](../../frontend/src/contexts/i18nFallbacks.ts) を持ちます:

- **UI 文言ハードコード禁止**: 新しい表示文言は両言語 JSON へ同一キーで同時追加し、`t('section.key')` 経由で参照します。
- **バックエンド翻訳可能エラー**: フロントエンド側でユーザーの言語設定（`language_preference`）に応じて表示できるよう、`i18n:` キー形式で返却します。
- **カスタム言語パック保護**: 管理対象は `en_US.json` と `ja_JP.json`（`BUILTIN_LANG_FILES`）のみであり、`data/lang/` 配下のユーザー追加言語ファイルを破壊しない設計を維持します。
- **自動対称性・露出防止検証**: 作業後に必ず以下を実行してキー一致、プレースホルダー整合、フォールバック対称性、静的・動的キー参照、`extractErrorMessage(..., t)` の第3引数渡し、および `.last_error` の生キー露出防止を確認します:

```bash
python3 scripts/check_i18n.py
```

---

## 5. UI デザインとコンポーネント分割ルール

- **参照正本**: UI 実装前に必ず [DESIGN.ja.md](../../DESIGN.ja.md)、[docs/design-tokens.json](../../docs/design-tokens.json)、および [globals.css](../../frontend/src/app/globals.css) を確認してください。
- **設計原則**: HEX 直書きや `bg-[#...]` を禁止し（`python3 scripts/check_design.py`）、`dark:` バリアントを必須とし、`.card-puffy` / `.btn-puffy*` / `LoadingSpinner` / `.loading-dot` と `opacity` 減色 Disabled を徹底します。1 コンポーネントが 300 行を超える場合は `frontend/src/hooks/` 配下へフック分割し（`check_design.py` が検査し、`OVERSIZED_COMPONENT_BASELINE` に登録済みの既存超過ファイルは行数の増加を禁止）、`globals.css` 更新時は `DESIGN.{md,ja.md}` と `docs/design-tokens.json` も同時に更新します。

---

## 6. クロスプラットフォーム・クリーン CI 互換チェックリスト

ローカル環境（既存の `.env` / `./data/` や新しい Node.js 版）だけで通過し GitHub Actions（Ubuntu / Windows クリーンランナー・Python `3.11`/`3.12`/`3.13`・Node.js `20.18`/`22`・Docker `node:22-bookworm-slim`）で失敗する事象を防ぐため、コミット前に以下を徹底します:

- **クリーン環境独立性**: 事前に作られた `./data/`・`./servers/`・キャッシュ済み Mojang JAR・`.env` に依存せず、SQLite テーブルを遅延初期化（`ensure_server_indexed` / `init_db`）し、バニラ資産未取得環境でも第4段階アイテムモデル解決が 2D スプライトと 3D ブロックを正確に判別できるよう実装します。バックグラウンド処理では `database.AsyncSessionLocal` を動的解決して補助進捗通知は例外保護します。
- **Windows UTF-8・NTFS・ソケット・Python 3.11 互換**: Python 3.12+ 専用引数（`shutil.rmtree(..., onexc=...)` 等）は `sys.version_info >= (3, 12)` で分岐して 3.11 用 `onerror=` を維持し、すべてのテキスト `open()` / `.read_text()` / `.write_text()` に `encoding="utf-8"` を指定し CLI `sys.stdout`/`sys.stderr` を UTF-8 再設定します。さらに `contextlib.closing(sqlite3.connect(...))` の徹底、`os.name == "nt"` での `ZipFile` 都度クローズ（`[WinError 32]` ロック回避）、`SO_EXCLUSIVEADDRUSE`＋ループバック検査、TCP 接続確立失敗と通信タイムアウトの分離、更新前後依存マニフェスト比較の CRLF 正規化、展開時 Windows 予約デバイス名（`CON`, `NUL` 等）・`:` サニタイズ、およびテスト内の `if os.name != "nt":` 分岐を守ります。
- **Node.js `20.18` / `22` と最小ロックファイル整合**: `frontend/package.json` の全 `dependencies` / `devDependencies` / `overrides` が Node `20.18` / `22` の `engines` 要件（`22.13+` 専用メジャー等を混入させないこと）を満たすことを確認し、`frontend/package-lock.json` の差分を `lockfileVersion: 3` の最小範囲に保ちます（新しい npm CLI 由来の不要な `inBundle` 差分を排除）。CJS 設定ファイルからの ESM パッケージ読込には非同期 `await import(...)` を用い、依存変更時は `npm ci`・`npm audit --audit-level=high`（High/Critical 脆弱性 0 件）・`npm run sbom`・`npm run licenses`（`node scripts/validate-licenses.js` でエラー・警告 0 件）を同期実行します。
- **Windows CI npm キャッシュ隔離とプッシュ前全ゲート確認**: `.github/workflows/ci.yml` では Windows（`runner.os == 'Windows'`）のみ `actions/setup-node` の共有キャッシュを無効化し、試行毎の `RUNNER_TEMP` `--cache`・`--maxsockets=4`・`robocopy` によるクリーン再試行で厳格な `npm ci` を維持します（`npm install` や `--force` への緩和禁止）。コミット・プッシュ前にはバックエンド・フロントエンド・コンテナ構文・全 7 種の静的監査スクリプト（`check_comments.py --strict`、`check_docs_sync.py --strict --require-full-tree` 等）をすべて実行し、`git status -s` で `frontend/next-env.d.ts` 等の不要差分や一時ファイルが残っていないことを確認します。バージョン確定から GitHub Releases への公開作業までは [リリース作業ガイド](release-guide.md) に従ってください。
- **初期リリース基準のコメント・文書衛生**: `EN:` / `JA:` コメントは現在形で設計理由（Why）のみを記述し、コメントアウト残骸や改修履歴表現を含めず以下で検証します:

```bash
python3 scripts/check_comments.py --strict
python3 scripts/check_docs_sync.py --strict --require-full-tree
```

---

<a id="adding-an-env-setting"></a>
## 7. `.env` の設定を追加・変更する手順

`.env` を初期値とする設定の多くは、アプリ上でも変更できます。対象は [setting_registry.py](../../backend/core/setting_registry.py) で決まり、保存した変更は [runtime_settings.py](../../backend/services/runtime_settings.py) が `.env` の値の上に適用します。

### 変更できる場所を決める

- **アプリ上で変更可能 (`APP_SETTINGS`)**: 間違えても同じ画面で直せて、再起動なしで反映できる設定です。秘密の値と、公開範囲を広げる設定には `protected=True` を付けます。変更には、管理者であることと再認証が必要になります。
- **`.env` のみ (`ENV_ONLY_SETTINGS`)**: 間違えると、起動できない、利用者がログインできない、防御が弱まる、更新の入手元が変わる、のいずれかになる設定です。設定画面に表示する理由を選びます。

### 手順

1. [config.py](../../backend/core/config.py) に、既定値と検証を含めて設定を定義します。フロントエンドだけが読む変数は、代わりに [check_config.py](../../scripts/check_config.py) の `FRONTEND_KNOWN_ENV_VARS` に追加します。
2. [`.env.example`](../../.env.example) に、`EN:` / `JA:` のコメントを付けて追加します。アプリ上で変更可能な場合は、直前に `# [app: <screen> / <画面>]` を書きます。
3. `setting_registry.py` で分類します。ここで決める範囲はアプリでの変更だけに適用され、既定値を含む必要があります。
4. アプリ上で変更可能な場合は、次も追加します。
   - 両言語ファイルの `runtime_settings.fields.<NAME>` に、見出しと説明
   - 数値に単位がある場合は、[runtimeSettings.ts](../../frontend/src/lib/runtimeSettings.ts) に単位
   - 利用者が探しそうな画面に、`<RuntimeSettingField name="<NAME>" />`
   - 検索で見つかるように、[adminSettingsIndex.ts](../../frontend/src/lib/adminSettingsIndex.ts) に項目
5. `settings.<NAME>` は、必要になった時点で読みます。モジュールの定数やループの前で控えた値には、アプリでの変更が反映されません。動作中のサービスの再起動が必要な場合は、SFTP と同じように `update_runtime_settings`（[settings.py](../../backend/routers/settings.py)）で行います。
6. [環境変数と設定リファレンス](configuration.md) に、両言語とも記載します。第 2 節か第 3 節に既定値と説明を、変更できる場所の表に設定名と範囲を書きます。

設定を削除するときは、上のすべての場所から取り除きます。利用者の `.env` に残った行は無視され、起動に影響しません。

### 検証

```bash
python3 scripts/check_config.py
python3 scripts/check_i18n.py
.venv/bin/python -m pytest -W default backend/tests/test_runtime_settings.py backend/tests/test_config.py
(cd frontend && npm run test:unit -- src/__tests__/runtimeSettings.test.tsx)
```

上のすべての手順を、次のように検査します。

| 漏れや消し忘れ | 報告する検査 |
|---|---|
| `.env.example` の項目、`[app: ...]` の印、分類 | `check_config.py` |
| 両言語の見出し、選択肢の名前、理由の説明 | `check_config.py` |
| 両言語の設定リファレンスの説明、表の行、範囲 | `check_config.py` |
| 存在しない設定の参照 | `check_config.py` |
| アプリで選べる範囲から外れた既定値 | `test_runtime_settings.py` |
| 検索の項目、画面の入力欄、数値の単位 | `runtimeSettings.test.tsx` |

文言の分かりやすさや置き場所が適切かどうかは判定できないため、画面も確かめてください。
