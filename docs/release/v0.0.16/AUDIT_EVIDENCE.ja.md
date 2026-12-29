# SectorTail v0.0.16 監査証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.16 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 範囲

すべて 2026-12-29 に、Linux 上の `v0.0.16` 候補のクリーンな複製で観測した結果です。実行できなかった項目は第 3 節に記載します。

---

## 2. 観測結果

| 検査 | 結果 |
|---|---|
| `check_app_info_sync.py` | OK、`version=0.0.16` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| Python 3.11 / 3.12 / 3.13 の `pytest` | 各 `1727 passed`、`1 skipped` |
| Windows 版 Python 3.12（Wine 上）の `pytest` | `1700 passed`、`25 skipped`。残る 3 件は、この環境にない Git または Node.js が必要 |
| `pip-audit`（依存定義 2 種） | 既知の脆弱性なし、`1 ignored`（`CVE-2026-137940`） |
| `npm ci`、`npm audit --audit-level=high` | 終了コード `0` |
| Node.js `20.18.3` / `22.24.0` の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0`、Vitest `334 passed` |
| Playwright E2E | `16 passed` |
| `check_config`、`check_comments --strict`、`check_spdx`、`check_i18n`、`check_design` | OK（各言語 `8117` キー） |
| `check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main` | OK、日英 `132` 組 |
| 配布アーカイブ | `1136` ファイル、`43` 画面、開発用ファイルの混入なし。展開物だけで全ルートをビルド |
| `Dockerfile` のフロントエンド工程 | コピー対象のファイルだけで `next build` が成功 |
| SBOM とチェックサム | Python・Node.js の CycloneDX 1.6、`sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### グループの再起動

実際のプロセス 2 つを、修正の前後で定時に再起動しました。2 台目のポートには、閉じている途中の接続が残ります。Linux はこれを 60 秒間保持します。

| コード | 結果 |
|---|---|
| 修正前 | 1 台目は起動し、2 台目は `port_in_use` で失敗 |
| `v0.0.16` | 両方起動。2 台目はポートが空いてから起動 |
| ほかのプログラムがポートを使用中 | これまでどおり `port_in_use` を報告 |

### 同じデータでの新旧の版の切り替え

| 手順 | 結果 |
|---|---|
| `v0.0.15` のデータで `v0.0.16` を起動 | 設定と履歴は変わらず、以前のバックアップをローカルと保存先の両方から復元できる |
| 別の場所だけに直接書き込み | ローカルには何も残らない |
| 「コードのみ」で `v0.0.15` へ戻す | すべてのバックアップが一覧に残る。「別の場所だけ」は、文書どおりローカルにも残る |
| 再び更新 | 別の場所にしかないバックアップを復元できる |

### 更新リハーサル

公開済みの `v0.0.15`・`v0.0.14`・`v0.0.13`・`v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` の配布アーカイブを別々に導入し、それぞれの本番用スーパーバイザーで起動しました。更新には各版自身のアップデータと、ローカルの配布サーバーを使っています。

| 手順 | `v0.0.15` | `v0.0.14` | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|---|---|
| オンライン更新の検知、チェックサムの検証、適用 | OK | OK | OK | OK | OK | OK | OK | OK |
| 取り込みの受信中は更新を拒否 | OK | OK | OK | OK | OK | OK | OK | OK |
| ワールド・バックアップ・ユーザー・`.env`・カスタム言語・オートメーションの維持 | OK | OK | OK | OK | OK | OK | OK | OK |
| バックアップ用のカラムとテーブルの追加と、新しいバックアップのローカルへの保存 | OK | OK | OK | OK | OK | OK | OK | OK |
| 全 43 画面が 200 を返す | OK | OK | OK | OK | OK | OK | OK | OK |
| 途中で止まっていたフォルダと圧縮ファイルを、残りだけ送って完了 | OK | OK | OK | OK | OK | OK | OK | OK |
| アプリで変えた設定が、再起動後も有効 | OK | OK | OK | OK | OK | OK | OK | OK |
| 「コード＋DB」のロールバックで元のスキーマとデータが復元し、監査ログにも記録 | OK | OK | OK | OK | OK | OK | OK | OK |
| 手動 ZIP 更新 | OK | OK | OK | OK | OK | OK | OK | OK |
| アプリケーションログにエラーがない | OK | OK | OK | OK | OK | OK | OK | OK |
| 「コードのみ」のロールバック後に再更新 | OK | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 |

`v0.0.14` と `v0.0.15` からの更新では、定義が変わらないため、Python・Node.js のパッケージの導入が省略されました。リハーサル後に変えたのはこのリリース文書だけで、配布アーカイブには含まれません。

---

## 3. 未検証の項目

- `[Unverified: Docker イメージのビルド, reason: Docker デーモンを利用できない, how to verify: GitHub Actions の Docker Build ジョブ]`
- `[Unverified: Windows の実環境と Android Termux, reason: Wine しか利用できない, how to verify: Windows の CI ジョブと Termux 実機]`
- `[Unverified: Google Drive・OneDrive・Dropbox・S3・NAS, reason: アカウントや機器がなく、模擬したサービスでのみ確認, how to verify: 使う保存先ごとに 1 回保存して復元する]`
- `[Unverified: 実際の Bedrock サーバーを含むグループの再起動, reason: 稼働中の環境には触れていない, how to verify: 更新後の定時のグループ再起動]`
- `[Unverified: スマホ実機・Firefox・Safari, reason: 実機がない, how to verify: それぞれでバックアップの設定を開く]`
- `[Unverified: タグ v0.0.16 での release.yml, reason: タグのプッシュはメンテナが行う, how to verify: Actions と公開アセット]`
