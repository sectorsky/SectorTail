# SectorTail v0.0.12 監査証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.12 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 範囲

すべて 2026-12-25 に、Linux 上の `v0.0.12` 候補のクリーンな複製で観測した結果です。実行できなかった項目は第 3 節に記載します。

---

## 2. 観測結果

| 検査 | 結果 |
|---|---|
| `check_app_info_sync.py` | OK、`version=0.0.12` |
| `ruff check backend scripts` | `All checks passed!` |
| Python `3.11.17` / `3.12.16` / `3.13.16` の `pytest` | 各 `1256 passed` |
| 時計が Windows と同じ 15.6 ミリ秒刻みで進む状態での `pytest` | `1256 passed` |
| `pip-audit`（依存定義 2 種） | 既知の脆弱性なし、`1 ignored`（`CVE-2026-137940`） |
| `npm ci`、`npm audit --audit-level=high` | 終了コード `0` |
| Node.js `20.18.3` / `22.24.0` の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0`、Vitest `261 passed` |
| Playwright E2E | `13 passed` |
| `check_config`、`check_comments --strict`、`check_spdx`、`check_i18n`、`check_design` | OK（各言語 `7740` キー） |
| `check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main` | OK、日英 `108` 組 |
| 配布アーカイブ | `1072` ファイル、`43` 画面、開発用ファイルの混入なし。展開物だけで全ルートをビルド |
| `Dockerfile` のフロントエンド工程 | コピー対象のファイルだけで `npm ci` と `next build` が成功 |
| SBOM とチェックサム | Python・Node.js の CycloneDX 1.6、`sha256sum -c` OK |
| シェル構文と Compose | `12` スクリプトの `bash -n`、`docker compose config --quiet` OK |

### 更新リハーサル

公開済みの `v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` の配布アーカイブを隔離環境に導入し、それぞれの本番用スーパーバイザーで起動しました。更新には各版自身のアップデータと、ローカルの配布サーバーを使っています。

| 手順 | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|
| オンライン更新の検知、チェックサムの検証、適用 | OK | OK | OK | OK |
| ワールド・バックアップ・ユーザー・設定・オートメーションの維持 | OK | OK | OK | OK |
| 新しいテーブルとカラムの追加、全画面が 200 を返す | OK | OK | OK | OK |
| 「コード＋DB」のロールバックで元のスキーマとデータが復元し、監査ログと通知にも記録 | OK | OK | OK | OK |
| 手動 ZIP 更新 | OK | OK | OK | OK |
| 更新後にサーバーグループとそのオートメーションを作成 | OK | OK | OK | OK |
| アプリケーションログにエラーがない | OK | OK | OK | OK |
| 「コードのみ」のロールバック後に再更新 | OK | OK | 未実施 | 未実施 |

---

## 3. 未検証の項目

- `[Unverified: Docker イメージのビルド, reason: Docker デーモンを利用できない, how to verify: GitHub Actions の security-and-container ジョブ]`
- `[Unverified: Windows と Android Termux, reason: Linux 環境のみ, how to verify: Windows の CI ジョブと Termux 実機]`
- `[Unverified: 実際の Minecraft サーバー・ルーター・Discord 送信, reason: サーバー・機器・トークンがない, how to verify: ステージング環境]`
- `[Unverified: タグ v0.0.12 での release.yml, reason: タグのプッシュはメンテナが行う, how to verify: Actions と公開アセット]`
