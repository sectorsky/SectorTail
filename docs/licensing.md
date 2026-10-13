# OSS ライセンス自動抽出・統合システム (開発者向け手順書)

> [English version](./licensing.en.md)

本ドキュメントは、SectorTail が利用するオープンソースソフトウェア (OSS) のライセンス情報を
自動抽出し、`data/license/` 配下の JSON として統合出力する仕組みの開発者向け手順書です。

> [!NOTE]
> SectorTail 本体のライセンスは **GNU General Public License version 3 以降 (GPL-3.0-or-later)** です（詳細はルートの `LICENSE` を参照）。本ドキュメントは、SectorTail が利用・同梱するサードパーティ OSS のライセンス帰属表示（Attribution）の管理手順を説明するものです。

---

## 1. 目的と法的背景

GitHub 等でパブリックリポジトリとして公開するにあたり、利用している OSS のライセンス条文を
明記する義務を自動的に満たすことを目的とします。特に以下のコンプライアンス要件を担保します。

- **帰属表示**: MIT / BSD / Apache 等の著作権表示 (Copyright 行) とライセンス条文の保持
- **NOTICE の保持**: Apache-2.0 §4(d) に基づく帰属表示ファイル (NOTICE) の保持・出力
- **複数ライセンスの完全性**: `A OR B` / `A AND B` 表記のパッケージで、
  選択肢・追加条項を含む全ライセンス本文を出力
- **内包ライブラリの表示**: パッケージが第三者ライブラリを内包 (vendored / bundled) する場合、
  そのライセンス情報も列挙
- **切り詰め防止**: ライセンス本文の途中欠落を生成後バリデーションで検出

## 2. システム構成

| 対象 | 実行ディレクトリ | 抽出ツール | 抽出対象 |
|---|---|---|---|
| フロントエンド | `frontend/` | license-checker-rseidelsohn (devDependencies 固定) | `node_modules/` 内の直接依存パッケージ |
| バックエンド (PC & Termux) | `backend/` | pip-licenses (`requirements-dev.txt` に固定) | 仮想環境にインストール済みの全パッケージ |
| 統合制御 | `frontend/scripts/` | `generate-licenses.js` | 両ツールの実行、本文読み取り、クレンジング |
| 検証 | `frontend/scripts/` | `validate-licenses.js` | 生成 JSON の完全性検証 |

### Termux パッケージ抽出のアプローチ

pip-licenses は「実行環境にインストールされている全パッケージ」をスキャンする仕様のため、
PC の開発環境 (venv) に標準要件と Termux 専用要件の両方をインストールしてから抽出します
(アプローチA)。これにより、コード変更なしで Termux 用パッケージのライセンス本文も
同一 JSON に含めることができます。

## 3. 前提条件

- Node.js 20 以上 / npm
- Python 3.11 以上
- `frontend/` で `npm ci` が完了していること
- `backend/` で仮想環境を構築し、開発用依存をインストール済みであること

## 4. 実行手順

### Step 1: バックエンド仮想環境の構築と依存インストール

**Ubuntu / Termux:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

**Windows (PowerShell):**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

> `requirements-dev.txt` は `requirements.txt`・`requirements-termux.txt` への参照と
> `pip-licenses` (バージョン固定) を含みます。
> **Termux 上で作業する場合**は `requirements-dev.txt` 内の
> `-r requirements.txt` 行をコメントアウトしてください
> (Termux ではインストール不能なパッケージを含むため)。

### Step 2: ライセンス JSON の生成と検証

```bash
cd frontend
npm run licenses
```

`npm run licenses` は `generate-licenses` (生成) と `validate-licenses` (検証) を
連続実行します。個別に実行することも可能です。

```bash
npm run generate-licenses   # 生成のみ
npm run validate-licenses   # 検証のみ
```

### Step 3: コミット

`data/license/` 配下の JSON が更新されるため、依存関係の追加・更新時は
必ずコミットに含めてください (運用ルール参照)。

### 出力言語の切り替え

スクリプトの console 出力は `LICENSE_TOOL_LANG` 環境変数または `--lang` 引数で
切り替えられます (既定: 英語)。

```bash
# 環境変数 (Ubuntu / Termux)
LICENSE_TOOL_LANG=ja npm run licenses

# 環境変数 (Windows PowerShell)
$env:LICENSE_TOOL_LANG = "ja"; npm run licenses

# 引数
node scripts/generate-licenses.js --lang ja
```

## 5. 出力スキーマ定義

### 5.1 `data/license/node-licenses.json` (オブジェクト形式)

`パッケージ名@バージョン` をキーとするオブジェクト。

| フィールド | 型 | 説明 |
|---|---|---|
| `licenses` | string | ライセンス名 (例: `MIT`、`(MPL-2.0 OR Apache-2.0)`) |
| `repository` | string | リポジトリ URL |
| `publisher` | string | 発行者・作者名 |
| `email` | string | 連絡先メールアドレス |
| `licenseText` | string \| null | ライセンス条文 (生文)。複数ファイル時は `===== <ファイル名> =====` 区切りで連結。**欠落時は null** |
| `licenseTextMissing` | boolean | (任意) 本文欠落フラグ。欠落時のみ `true` で出力 |
| `licenseFiles` | string[] | (任意) 読み取ったライセンス系ファイル名一覧 (パスではなくファイル名のみ) |
| `noticeText` | string | (任意) NOTICE ファイル本文。存在時のみ出力 |
| `bundledLicenses` | object[] | (任意) 内包ライブラリ `[{ name, licenseText }]`。検出時のみ出力 |
| `copyrightHolder` | string | (任意) LGPL/GPL 系で本文に著作権表示が無い場合の補完著作権者 |
| `copyrightMissing` | boolean | (任意) 上記補完でも特定不能の場合に `true` |

> セキュリティ要件により、`path` / `licenseFile` (ローカル絶対パス) は出力に含まれません。

### 5.2 `data/license/python-licenses.json` (配列形式)

| フィールド | 型 | 説明 |
|---|---|---|
| `Name` | string | パッケージ名 |
| `Version` | string | バージョン |
| `License` | string | ライセンス名 (例: `Apache-2.0 OR BSD-3-Clause`) |
| `URL` | string | プロジェクト URL |
| `LicenseText` | string \| null | ライセンス条文 (生文)。PEP 639 形式の `licenses/` 配下を含む全ファイルを連結。**欠落時は null** |
| `licenseTextMissing` | boolean | (任意) 本文欠落フラグ。欠落時のみ `true` で出力 |
| `LicenseFiles` | string[] | (任意) dist-info 内で読み取ったライセンス系ファイル名一覧 |
| `NoticeText` | string | (任意) NOTICE 本文。Apache-2.0 §4(d) 準拠。存在時のみ出力 (空文字は出力しない) |
| `bundledLicenses` | object[] | (任意) 内包ライブラリ `[{ name, licenseText }]` (vendor/ _vendor/ 等を走査) |
| `CopyrightHolder` | string | (任意) LGPL/GPL 系の補完著作権者 (dist-info `METADATA` の Author/Maintainer 由来) |
| `copyrightMissing` | boolean | (任意) 補完でも特定不能の場合に `true` |

> セキュリティ要件により、`LicenseFile` / `NoticeFile` (ローカル絶対パス) は
> 本文読み取り後に削除され、出力に含まれません。

### 5.3 `data/license/validation-report.json` (機械可読レポート)

```json
{
  "generatedAt": "ISO-8601 タイムスタンプ",
  "summary": { "packages": 685, "errors": 0, "warnings": 0 },
  "issues": [
    {
      "ecosystem": "node | python",
      "package": "パッケージ名",
      "severity": "ERROR | WARN",
      "code": "検出コード",
      "detail": "詳細 (言語中立の機械可読テキスト)"
    }
  ]
}
```

### 5.4 UI 表示用 i18n キー

ライセンス本文が欠落しているパッケージ (`licenseText: null` + `licenseTextMissing: true`) の
表示文言は、`data/lang/ja_JP.json` / `en_US.json` の `licenses.missing_text` キーで
解決してください (UI 実装は別タスク)。生成 JSON には表示文言を埋め込みません。

## 6. バリデーション

`npm run validate-licenses` は以下を検査します。

| 検査内容 | 重要度 |
|---|---|
| 本文が null / 空 / 50 文字未満 | ERROR |
| `UNLICENSED` / `UNKNOWN` ライセンス | ERROR |
| MIT/BSD/Apache 系で `copyright` 非含有 | WARN |
| 免責条項キーワード (`WARRANTY` / `LIABILITY` / `保証`) 非含有 (上記系統) | WARN |
| 疑似切り詰め (末尾 200 文字が既知終端パターンに非マッチ) | WARN |
| `copyrightMissing: true` | WARN |
| 複数ライセンス表記に対し収集ファイル数が不足 | WARN |

終了コードは **ERROR 1 件以上で 1**、WARN のみまたは全パスで **0** です。
CI に組み込む場合は `npm run licenses` を実行してください。

- **ERROR が出た場合**: 対象パッケージにライセンスファイルが同梱されているか確認してください。
  同梱がない (例: `client-only`) 場合は上流パッケージの仕様であり、UI 側で
  `licenses.missing_text` を表示する運用となります。
- **WARN が出た場合**: `validation-report.json` の `code` / `detail` を確認し、
  本文の完全性に問題がないか個別に点検してください。

## 7. トラブルシューティング

### `ENOBUFS` エラーが発生する

`execSync` のバッファ上限 (64MB) を超過した場合です。本スクリプトは自動的に
一時ファイル (`os.tmpdir()` 配下) へのリダイレクトにフォールバックするため、
通常は追加対応なしで完了します。それでも失敗する場合は Node.js を最新 LTS に
更新してください。

### 「必須ツールが見つかりません」と表示される

- Node 側: `frontend/` で `npm ci` を実行してください
  (`license-checker-rseidelsohn` が devDependencies に固定されています)。
- Python 側: `backend/` の venv で `pip install -r requirements-dev.txt` を
  実行してください (`pip-licenses` が含まれます)。

### 「バックエンドの仮想環境が見つかりません」と表示される

`backend/.venv` が存在しません。上記 Step 1 の手順で仮想環境を構築してください。
Windows は `.venv/Scripts/python.exe`、Ubuntu / Termux は `.venv/bin/python` を
自動解決します。venv が無い場合はグローバルの `python3` / `python` にフォールバックします。

### Windows で出力が文字化けする / JSON パースに失敗する

本スクリプトは子プロセス起動時に `PYTHONIOENCODING=utf-8` と `PYTHONUTF8=1` を
強制するため、通常は発生しません。手動で pip-licenses を実行する場合は
`chcp 65001` 実行後に `python -m piplicenses ...` としてください。

## 8. 運用ルール

1. 依存パッケージの追加・更新・削除を行ったら、必ず `npm run licenses` を実行し、
   更新された `data/license/*.json` をコミットに含めること。
2. `validate-licenses` で ERROR が残存する状態でのコミットは避けること。
3. 生成 JSON にローカル絶対パスや表示用文言 (日本語・英語) が混入していないことを
   確認すること (スクリプトが自動で排除します)。
4. `data/lang/ja_JP.json` / `en_US.json` の `license_tool.*` / `licenses.*` キーを
   変更する場合は、必ず 1:1 対称性を維持すること。
