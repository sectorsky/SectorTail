# SectorTail v0.0.15 監査証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.15 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 範囲

すべて 2026-12-28 に、Linux 上の `v0.0.15` 候補のクリーンな複製で観測した結果です。実行できなかった項目は第 3 節に記載します。

---

## 2. 観測結果

| 検査 | 結果 |
|---|---|
| `check_app_info_sync.py` | OK、`version=0.0.15` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| Python 3.11 / 3.12 / 3.13 の `pytest` | 各 `1423 passed` |
| Windows 版 Python 3.13（Wine 上）の `pytest` | `1403 passed`、`17 skipped`。残る 3 件は、この環境にない Git または Node.js が必要 |
| `pip-audit`（依存定義 2 種） | 既知の脆弱性なし、`1 ignored`（`CVE-2026-137940`） |
| `npm ci`、`npm audit --audit-level=high` | 終了コード `0` |
| Node.js `20.18.3` / `22.22.0` の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0`、Vitest `325 passed` |
| Playwright E2E | `15 passed` |
| `check_config`、`check_comments --strict`、`check_spdx`、`check_i18n`、`check_design` | OK（各言語 `7968` キー） |
| `check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main` | OK、日英 `126` 組 |
| 配布アーカイブ | `1111` ファイル、`43` 画面、開発用ファイルの混入なし。展開物だけで全ルートをビルド |
| `Dockerfile` のフロントエンド工程 | コピー対象のファイルだけで `next build` が成功 |
| SBOM とチェックサム | Python・Node.js の CycloneDX 1.6、`sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### 動作中の環境での設定変更

版番号を上げる前の本番ビルドで観測しました。その後の変更は、値と検索欄の表示・テスト・検査・文書だけです。

| 項目 | 結果 |
|---|---|
| SFTP を有効にし、ポートを変更 | 新しいポートで実際に接続でき、以前のポートは拒否 |
| ほかのプログラムが使用中の SFTP ポート | 値は保存され、SFTP が理由を表示。空いているポートに変えると復旧 |
| 本人確認なしでの、保護された設定の変更 | `403` で拒否し、何も保存しない |
| SectorTail の再起動 | 変更した設定、暗号化したキー、ログレベルがいずれも有効 |
| ログ・監査記録・DB ファイルでのキーの検索 | 見つからない |
| スマホ・タブレット・PC の幅と、両テーマ | はみ出しとブラウザのエラーなし |

### 更新リハーサル

公開済みの `v0.0.14`・`v0.0.13`・`v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` の配布アーカイブを別々に導入し、それぞれの本番用スーパーバイザーで起動しました。更新には各版自身のアップデータと、ローカルの配布サーバーを使っています。`.env` には、廃止した設定と `METRICS_RETENTION_DAYS=45` を残しました。

| 手順 | `v0.0.14` | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|---|
| オンライン更新の検知、チェックサムの検証、適用 | OK | OK | OK | OK | OK | OK | OK |
| 取り込みの受信中は更新を拒否 | OK | OK | OK | OK | OK | OK | OK |
| ワールド・バックアップ・ユーザー・`.env`・カスタム言語・オートメーションの維持 | OK | OK | OK | OK | OK | OK | OK |
| 全 43 画面が 200 を返す | OK | OK | OK | OK | OK | OK | OK |
| 途中で止まっていたフォルダと圧縮ファイルを、残りだけ送って完了 | OK | OK | OK | OK | OK | OK | OK |
| 旧版で保存したバックアップの数を維持し、`.env` の `METRICS_RETENTION_DAYS` を適用 | OK | OK | OK | OK | OK | OK | OK |
| 更新後にアプリで変えた設定が、再起動後も有効。キーは暗号化して保存 | OK | OK | OK | OK | OK | OK | OK |
| ワールドの圧縮ファイルの取り込み | OK | OK | OK | OK | OK | OK | OK |
| 「コード＋DB」のロールバックで元のスキーマとデータが復元し、監査ログにも記録 | OK | OK | OK | OK | OK | OK | OK |
| 手動 ZIP 更新 | OK | OK | OK | OK | OK | OK | OK |
| アプリケーションログにエラーがない | OK | OK | OK | OK | OK | OK | OK |
| 「コードのみ」のロールバック後に再更新し、アプリで変えた設定が再び有効 | OK | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 |

`v0.0.14` からの更新では、定義が変わらないため、Python・Node.js のパッケージの導入が省略されました。リハーサル後の変更は、更新ガイドのロールバックに関する注記の書き直しだけです。

速い環境でしか通らないテストを見つけるため、バックエンドの全テストを、コミットとスレッドの前後、お知らせの作成前にそれぞれ人工的な遅延を入れて実行しました。どちらも `1423 passed` です。

---

## 3. 未検証の項目

- `[Unverified: Docker イメージのビルド, reason: Docker デーモンを利用できない, how to verify: GitHub Actions の Docker Build ジョブ]`
- `[Unverified: Windows の実環境と Android Termux, reason: Wine しか利用できない, how to verify: Windows の CI ジョブと Termux 実機]`
- `[Unverified: スマホ実機・Firefox・Safari, reason: 実機がない, how to verify: それぞれで設定を 1 つ変える]`
- `[Unverified: タグ v0.0.15 での release.yml, reason: タグのプッシュはメンテナが行う, how to verify: Actions と公開アセット]`
