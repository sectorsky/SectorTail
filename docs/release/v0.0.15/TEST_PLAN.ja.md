# SectorTail v0.0.15 テスト計画書

**Language / 言語**: [English](TEST_PLAN.md) | **日本語**

**v0.0.15 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 目的

`v0.0.15` の自動検証と、手動確認の範囲を定めます。実測結果は [監査証跡](AUDIT_EVIDENCE.ja.md) に記録します。

---

## 2. 追加・更新したテスト

- **[`test_runtime_settings.py`](../../../backend/tests/test_runtime_settings.py)**: 範囲、保存と初期値への復帰、`.env` が変わらないこと、再起動、使えない保存値、権限と再認証、キーの暗号化と伏せ字、監査記録、SFTP の再起動、進行中の転送、ワールドの圧縮ファイル、開放するポート。
- **[`runtimeSettings.test.tsx`](../../../frontend/src/__tests__/runtimeSettings.test.tsx)**: 変更済みの印、単位、未保存の編集、秘密の値、変更できない欄、検索、日英の文言。
- **[`test_config.py`](../../../backend/tests/test_config.py)**: 強化した検査が、漏れを種類ごとに報告すること。
- **[`test_system_update.py`](../../../backend/tests/test_system_update.py)**: `0.0.15` が `0.0.14` より新しいと判定されること、パッケージの導入が不要なこと、同期とロールバックでサーバーと `.env` に触れないこと。
- **[`smoke.spec.ts`](../../../frontend/e2e/smoke.spec.ts)**: 実際のブラウザで、設定を検索して保存し、再読み込み後も残り、初期値に戻せること。

---

## 3. 必須ゲート

| ゲート | 合格基準 |
|---|---|
| `ruff`、Python 3.11 / 3.12 / 3.13 の `pytest` | 終了コード `0` |
| Windows 版 Python での `pytest` | 製品に原因のある失敗がない |
| 静的監査（`--check-git-diff origin/main` を含む） | 指摘 0 件 |
| Node.js 20.18 / 22 の `tsc`・ESLint・Vitest・`next build`・ライセンス検証 | 終了コード `0` |
| Playwright E2E | 全件通過 |
| 配布アーカイブ、展開物の `next build`、`Dockerfile` のフロントエンド工程 | 全画面を収録し、開発用ファイルを含まない |
| `v0.0.8`〜`v0.0.14` からの更新リハーサル | 更新・ロールバック・ZIP 更新が成功し、データと設定が保たれる |
| 設定を変えながらの SFTP の実接続 | 新しいポートだけが応答し、失敗時は理由を示す |

---

## 4. CI または人が確認する項目

- Docker イメージのビルドと Windows ランナー（GitHub Actions）。
- スマホ実機、Firefox、Safari、Android Termux。
- タグ `v0.0.15` での `release.yml` と公開アセット。
