# SectorTail — Claude Code 用ガイド (`CLAUDE.md`)

@AGENTS.md

上で取り込んだ `AGENTS.md` が、このリポジトリの規約の正本です。Antigravity など他のツールも同じファイルに従います。
本書は Claude Code 向けの入口で、要点と参照先だけを載せています。本書と `AGENTS.md` が食い違う場合は `AGENTS.md` を優先し、食い違いをユーザーへ報告してください。

`backend/AGENTS.md` と `frontend/AGENTS.md` は自動では読み込まれません。該当ディレクトリを調査・編集する前に、必ず Read で開いてください。

---

## 1. プロジェクト概要

SectorTail は、Minecraft サーバーをブラウザから管理するセルフホスト型の Web アプリです（GPL-3.0-or-later）。
Ubuntu / Linux、Windows 10/11、Docker、Android Termux（実験的対応）で動作します。

| 領域 | 技術 |
|---|---|
| バックエンド | Python 3.11+、FastAPI、Pydantic v2、非同期 SQLAlchemy 2.x、SQLite（WAL） |
| フロントエンド | Next.js 16（App Router）、React 19、TypeScript、Tailwind CSS v4、Framer Motion、`@serwist/next` |
| テスト・静的解析 | pytest、ruff、Vitest、Playwright、ESLint、`scripts/check_*.py` |

| パス | 内容 |
|---|---|
| `backend/routers/`・`services/`・`core/` | API ルーター、業務ロジック、設定・認証・ログ基盤 |
| `backend/models.py`・`database.py` | ORM モデル、起動時マイグレーション（`_run_migrations`） |
| `backend/tests/` | pytest |
| `frontend/src/app/`・`components/`・`hooks/`・`contexts/`・`lib/` | 画面、UI 部品、カスタムフック、Context、API クライアント等 |
| `frontend/src/__tests__/`・`frontend/e2e/` | Vitest、Playwright スモークテスト |
| `data/app-info.json`・`data/lang/`・`data/license/` | アプリ情報の正本、日英辞書、依存ライセンス情報 |
| `scripts/` | 静的チェック、復旧・起動補助 |
| `docs/en/`・`docs/ja/` | 日英対訳の恒久ガイド |
| `docs/release/vX.Y.Z/` | 版ごとのリリース記録。過去の版は変更しない |

`servers/`、`backups/`、`logs/`、`java_runtimes/`、`data/java/`、`data/tunnels/`、`data/sector_tail.db*`、`.env` は利用者の稼働データや秘密情報です。明示的な依頼なしに読み書き・削除しないでください。

---

## 2. 検証コマンド

### 作業中の素早い確認

```bash
# リポジトリルートから実行
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests/<対象ファイル>.py

# frontend/ から実行
npx tsc --noEmit
npm run lint
npm run test:unit -- src/__tests__/<対象ファイル>
npm run build
```

### 完了前

最終編集後に、`AGENTS.md` 第4節の全ゲートを実行します。コマンドの正本は同節です。

- 仮想環境はルートの `.venv` だけを使います。
- `pip-audit` の除外指定は `.github/workflows/ci.yml` が基準です。新しい CVE で失敗した場合は報告し、除外指定を独断で追加しないでください。
- E2E（`npm run test:e2e`）は、画面遷移・認証・起動処理を変えたときと、`dev`／`main` へのプッシュ前に実行します。プッシュ前とリリース前には `docker build` も実行します。一時 DB と空きポートを使うため、稼働データには触れません。
- 検証後に `git status -s` を確認し、ツールが書き換えただけの差分（`frontend/next-env.d.ts`、`data/license/validation-report.json` など）を戻します。自分の実行で生じたと確認できない差分は戻さず、報告します。
- 実行していない検査を合格扱いにしません。`AGENTS.md` 第3節の `[Unverified: ...]` 形式で報告します。

---

## 3. 毎回守るルール（要点）

詳細と例外は `AGENTS.md` 第2節にあります。

1. **推測しない**: パス、API、環境変数、既定値、実行結果は、実ファイルか実行結果で確認してから書く。
2. **バージョン等の正本は `data/app-info.json`**: 変更後は `node frontend/scripts/sync-app-info.js` を実行する。同期先のファイルは手で編集しない。文書内のバージョン表記とリンクは自動同期されないため、`docs/ja/release-guide.md` 第2節に沿って更新する。
3. **UI 文言は日英同時**: `data/lang/en_US.json` と `ja_JP.json` の両方に同じキーを追加し、`t('key')` で参照する。
4. **色を直書きしない**: `@theme` トークンと `.card-puffy` / `.btn-puffy*` を使い、`dark:` を併記する。`globals.css` のトークンを変えたら、`DESIGN.md`、`DESIGN.ja.md`、`docs/design-tokens.json` も更新する。
5. **ソースには SPDX ヘッダーと日英コメント**: `EN:` と `JA:` を併記し、理由を現在形で書く。作業番号、過去との比較、死にコードは残さない。
6. **セキュリティ境界を弱めない**: パス隔離、SSRF 検証、CSRF、再認証、秘密情報のログ非出力を維持する。`python-jose` と `passlib` は使わない。
7. **ログ**: `print()` と `console.*` を直接使わず、`get_logger(...)` と `@/lib/logger` を使う。Minecraft の出力はシステムログに混ぜない。
8. **対訳文書は両言語を同じ変更で更新する**: `docs/{en,ja}/index.md` の最終確認日も更新する。件数・対応バージョン・除外指定が変わる作業では、`AGENTS.md` 第3節の「Change-Driven Update Map」で連動箇所を確認する。
9. **配布と更新の対象**: 稼働データを同期対象に加えない。Mojang の権利資産を Git や配布 ZIP に含めない。
10. **互換性**: Ubuntu / Windows、Python 3.11〜3.13、Node.js 20.18 / 22 のクリーン環境で動くようにする。テキスト入出力には `encoding="utf-8"` を付ける。
11. **既存機能を壊さない**: 変更前に既存テストを読み、明示的な依頼なしに API・CLI・権限の挙動を変えない。

---

## 4. 作業別の必読文書

編集を始める前に、該当する文書を読んでください。英語版は `docs/en/` の同名ファイルです。

| 作業 | 先に読むもの |
|---|---|
| バックエンド全般 | `backend/AGENTS.md` |
| API・WebSocket | `docs/ja/api-and-websocket.md` |
| DB モデル・マイグレーション | `docs/ja/database.md` |
| 認証・権限・外部通信・ファイル操作 | `docs/ja/security-model.md` |
| 環境変数・設定 | `docs/ja/configuration.md`、`.env.example` |
| フロントエンド全般 | `frontend/AGENTS.md` |
| UI・スタイル | `DESIGN.ja.md`、`frontend/src/app/globals.css` |
| UI 文言・i18n | `docs/ja/development.md`、`docs/ja/glossary.md` |
| インポート・バックアップ | `docs/ja/import-and-backup.md` |
| スケジューラ・監視・通知 | `docs/ja/automation-and-monitoring.md` |
| 更新・ロールバック・配布 ZIP | `docs/ja/updating-and-rollback.md`、`backend/services/update_archive.py` |
| 導入・起動スクリプト・Docker | `docs/ja/deployment.md`、`docs/ja/operations.md` |
| 管理者の緊急回復 | `docs/ja/admin-recovery.md` |
| テスト・依存・ライセンス | `docs/ja/testing-and-licensing.md`、`NOTICE` |
| リリース・CHANGELOG | `docs/ja/release-guide.md`、`CHANGELOG.ja.md`、最新の `docs/release/vX.Y.Z/` |
| 文書の追加・編集 | `docs/ja/index.md`（対訳表と同期ルール） |
| 全体構造の把握 | `docs/ja/architecture.md` |

---

## 5. 他ツールとの併用と Git

- 作業前に `git status -s` を確認します。覚えのない変更は他のツールかユーザーの作業とみなし、戻したり上書きしたりしないでください。
- `AGENTS.md` 系のファイルと他ツール用の設定は、明示的な依頼なしに変更しないでください。共通の規約を変える必要があれば、本書だけに書かず `AGENTS.md` の変更を提案します。
- 依頼と無関係な文書の誤りや矛盾を見つけたら、修正せずに報告します。
- 日常の作業は `dev` ブランチで行い、`main` へは PR 経由で反映します。
- コミット、プッシュ、PR 作成、タグ付けは、ユーザーに求められた場合だけ行います。
- リリース時は `CHANGELOG.md` と `CHANGELOG.ja.md` の `[Unreleased]` を、同じ変更で日付付きの版へ移します。公開済みのタグと配布物は差し替えません。
