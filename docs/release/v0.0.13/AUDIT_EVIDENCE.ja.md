# SectorTail v0.0.13 監査証跡

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.13 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 範囲

すべて 2026-12-26 に、Linux 上の `v0.0.13` 候補のクリーンな複製で観測した結果です。実行できなかった項目は第 3 節に記載します。

---

## 2. 観測結果

| 検査 | 結果 |
|---|---|
| `check_app_info_sync.py` | OK、`version=0.0.13` |
| `ruff check backend scripts .github/scripts` | `All checks passed!` |
| Python `3.11.17` / `3.12.16` / `3.13.16` の `pytest` | 各 `1300 passed` |
| 時計が Windows と同じ 15.6 ミリ秒刻みで進む状態での取り込みのテスト | `139 passed` |
| Windows 版 Python `3.13.17`（Wine 11 上）での、取り込みと SFTP 隔離のテスト | `143 passed` |
| `pip-audit`（依存定義 2 種） | 既知の脆弱性なし、`1 ignored`（`CVE-2026-137940`） |
| `npm ci`、`npm audit --audit-level=high` | 終了コード `0` |
| Node.js `20.18.3` / `22.24.0` の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0`、Vitest `282 passed` |
| Playwright E2E | `14 passed` |
| `check_config`、`check_comments --strict`、`check_spdx`、`check_i18n`、`check_design` | OK（各言語 `7791` キー） |
| `check_docs_sync.py --strict --require-full-tree`、`--check-git-diff origin/main` | OK、日英 `114` 組 |
| 配布アーカイブ | `1086` ファイル、`43` 画面、開発用ファイルの混入なし。展開物だけで全ルートをビルド |
| `Dockerfile` のフロントエンド工程 | コピー対象のファイルだけで `next build` が成功 |
| SBOM とチェックサム | Python・Node.js の CycloneDX 1.6、`sha256sum -c` OK |
| Compose | `docker compose config --quiet` OK |

### 大きな取り込み

本番ビルドを、LAN のアドレスの HTTP で Chrome から開いて測定しました。ブラウザと SectorTail は同じパソコンで動かしています。

| 項目 | 100,004 ファイル（9.3 GB） | 20 GB の 1 ファイル |
|---|---|---|
| すべて送り終えるまで | 83 秒 | 125 秒 |
| 転送中の生存確認 | 182 回中 182 回成功、最大 0.74 秒 | 284 回中 284 回成功、最大 0.15 秒 |
| ブラウザのタブ／バックエンドの最大メモリ | 599 MB / 279 MB | 305 MB / 248 MB |
| 元データとの比較 | 全ファイルが一致 | サイズが一致 |

サーバーの再起動、通信断、一時停止、読めないファイル、複数の JAR、取り消しも、ブラウザで確認しました。

### 更新リハーサル

公開済みの `v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` の配布アーカイブを隔離環境に導入し、それぞれの本番用スーパーバイザーで起動しました。更新には各版自身のアップデータと、ローカルの配布サーバーを使っています。最後のコード変更の後、`v0.0.12` からのリハーサルを確定版のアーカイブで最初から繰り返しました。

| 手順 | `v0.0.12` | `v0.0.11` | `v0.0.10` | `v0.0.9` | `v0.0.8` |
|---|---|---|---|---|---|
| オンライン更新の検知、チェックサムの検証、適用 | OK | OK | OK | OK | OK |
| 取り込みの受信中は更新を拒否 | OK | OK | OK | OK | OK |
| ワールド・バックアップ・ユーザー・`.env`・カスタム言語・オートメーションの維持 | OK | OK | OK | OK | OK |
| 全 43 画面が 200 を返す | OK | OK | OK | OK | OK |
| 以前の版で途中だった取り込みを、残りだけ送って完了 | OK | OK | OK | OK | OK |
| 「コード＋DB」のロールバックで元のスキーマとデータが復元し、監査ログにも記録 | OK | OK | OK | OK | OK |
| 手動 ZIP 更新 | OK | OK | OK | OK | OK |
| アプリケーションログにエラーがない | OK | OK | OK | OK | OK |
| 「コードのみ」のロールバック後に再更新 | OK | 未実施 | 未実施 | 未実施 | 未実施 |

---

## 3. 未検証の項目

- `[Unverified: Docker イメージのビルド, reason: Docker デーモンを利用できない, how to verify: GitHub Actions の Docker Build ジョブ]`
- `[Unverified: Windows の実環境と Android Termux, reason: Wine 上で一部のテストを実行できただけ, how to verify: Windows の CI ジョブと Termux 実機]`
- `[Unverified: スマホ実機・Firefox・Safari・OS のフォルダ選択画面, reason: 実機がない、または自動操作できない, how to verify: それぞれで小さなフォルダを取り込む]`
- `[Unverified: 100 GB の転送, reason: このパソコンにテスト用の空き容量がない, how to verify: ステージング環境で同規模のフォルダを取り込む]`
- `[Unverified: タグ v0.0.13 での release.yml, reason: タグのプッシュはメンテナが行う, how to verify: Actions と公開アセット]`
