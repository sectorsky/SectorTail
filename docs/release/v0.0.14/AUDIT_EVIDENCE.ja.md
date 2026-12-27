# SectorTail v0.0.14 監査証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.14 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 範囲

すべて 2026-12-27 と 2026-12-28 に、Linux 上の `v0.0.14` 候補のクリーンな複製で観測した結果です。実行できなかった項目は第 3 節に記載します。

---

## 2. 観測結果

| 検査 | 結果 |
|---|---|
| `check_app_info_sync.py` | OK、`version=0.0.14` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| Python 3.11 / 3.12 / 3.13 の `pytest` | 各 `1374 passed` |
| 時計が Windows と同じ 15.6 ミリ秒刻みで進む状態での、送信・取り込み・削除のテスト | `254 passed` |
| Windows 版 Python 3.12（Wine 上）の `pytest` | `1354 passed`、`17 skipped`。残る 3 件は、この環境にない Git または Node.js が必要 |
| `pip-audit`（依存定義 2 種） | 既知の脆弱性なし、`1 ignored`（`CVE-2026-137940`） |
| `npm ci`、`npm audit --audit-level=high` | 終了コード `0` |
| Node.js `20.18.3` / `22.21.1` の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0`、Vitest `312 passed` |
| Playwright E2E | `15 passed` |
| `check_config`、`check_comments --strict`、`check_spdx`、`check_i18n`、`check_design` | OK（各言語 `7858` キー） |
| `check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main` | OK、日英 `120` 組 |
| 配布アーカイブ | `1097` ファイル、`43` 画面、開発用ファイルの混入なし。展開物だけで全ルートをビルド |
| `Dockerfile` のフロントエンド工程 | コピー対象のファイルだけで `next build` が成功 |
| SBOM とチェックサム | Python・Node.js の CycloneDX 1.6、`sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### 大きな送信

本番ビルドを、SectorTail と同じパソコンの Chrome で開いて測定しました。測定は 2026-12-27 で、削除・サーバーグループ・お知らせ・待機画面の最後の変更より前に行っています。

| 項目 | 結果 | 生存確認の最大応答時間 | ブラウザのタブのメモリ |
|---|---|---|---|
| 30 万ファイル（4.9 GB）をフォルダで送り、すべて上書き | 250 秒、全ファイルが一致 | 0.97 秒 | 357 MB |
| 30 万ファイルを個別に選択 | 474 秒、全ファイルが一致 | 2.4 秒。原因は測定後に修正 | 1,424 MB |
| 300 GB の 1 ファイル | 37 分。ドライブの空きが足りないため、受け取った部分を照合してから解放。照合の記録がある 273.8 GB に不一致なし | 0.17 秒 | 255 MB |
| 20 GB の 1 ファイル | ファイル全体のハッシュが一致 | 4.3 秒。原因は測定後に修正 | 139 MB |
| 5 万ファイルの取り込み（フォルダと圧縮ファイル） | どちらも全ファイルが一致 | 未計測 | 未計測 |

一時停止、SectorTail の強制再起動、通信断、タブを閉じた後の再開を含めて測定しました。30 万ファイルのサーバーの削除には 0.8 秒で応答し、強制再起動を挟んでも最後まで完了しました。

### 更新リハーサル

公開済みの `v0.0.13`・`v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` の配布アーカイブを別々に導入し、それぞれの本番用スーパーバイザーで起動しました。更新には各版自身のアップデータと、ローカルの配布サーバーを使っています。`.env` には、廃止した 2 つの設定を残しました。

| 手順 | `v0.0.13` | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|---|
| オンライン更新の検知、チェックサムの検証、適用 | OK | OK | OK | OK | OK | OK |
| 取り込みの受信中は更新を拒否 | OK | OK | OK | OK | OK | OK |
| ワールド・バックアップ・ユーザー・`.env`・カスタム言語・オートメーションの維持 | OK | OK | OK | OK | OK | OK |
| 全 43 画面が 200、旧スケジューラーの URL が 404 を返す | OK | OK | OK | OK | OK | OK |
| 途中で止まっていたフォルダと圧縮ファイルを、残りだけ送って完了 | OK | OK | OK | OK | OK | OK |
| ファイルマネージャーの送信と、ファイルを含むサーバーの削除 | OK | OK | OK | OK | OK | OK |
| 「コード＋DB」のロールバックで元のスキーマとデータが復元し、監査ログにも記録 | OK | OK | OK | OK | OK | OK |
| 手動 ZIP 更新 | OK | OK | OK | OK | OK | OK |
| アプリケーションログにエラーがない | OK | OK | OK | OK | OK | OK |
| 「コードのみ」のロールバック後に再更新 | OK | 未実施 | 未実施 | 未実施 | 未実施 | 未実施 |

---

## 3. 未検証の項目

- `[Unverified: Docker イメージのビルド, reason: Docker デーモンを利用できない, how to verify: GitHub Actions の Docker Build ジョブ]`
- `[Unverified: Windows の実環境と Android Termux, reason: Wine しか利用できない, how to verify: Windows の CI ジョブと Termux 実機]`
- `[Unverified: スマホ実機・Firefox・Safari, reason: 実機がない, how to verify: それぞれで数個のファイルを送る]`
- `[Unverified: タグ v0.0.14 での release.yml, reason: タグのプッシュはメンテナが行う, how to verify: Actions と公開アセット]`
