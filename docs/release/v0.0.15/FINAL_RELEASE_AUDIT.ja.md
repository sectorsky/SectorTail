# SectorTail v0.0.15 最終リリース監査

**Language / 言語**: [English](FINAL_RELEASE_AUDIT.md) | **日本語**

**v0.0.15 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 判定

**`READY FOR COMMIT, PR, TAG & GITHUB RELEASE`**。ただし、`dev` と PR の `CI gate` が、Windows と Docker ビルドを含めて通過することを条件とします。

- **テスト**: ローカルの全ゲートが通過しました。詳細は [監査証跡](AUDIT_EVIDENCE.ja.md) を参照してください。
- **更新**: `v0.0.8`〜`v0.0.14` は `/admin/update` から直接更新でき、「コード＋DB」のロールバックで元の状態へ戻せます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 領域別の監査結果

| 領域 | 判定 | 根拠 |
|---|---|---|
| アプリ上での設定変更 | **PASS** | テスト、E2E、再起動を挟んだ動作中の環境での確認 |
| 重要な設定の保護 | **PASS** | 役割・再認証・暗号化・伏せ字・監査記録のテスト |
| `.env` に残す設定 | **PASS** | 全設定の分類と、`check_config.py` による検査 |
| 効いていなかった設定と不具合の修正 | **PASS** | 記録の日数・ログの設定・ワールドの圧縮ファイル・開放するポートのテスト |
| 画面（両テーマ、日英、スマホの幅） | **PASS** | 部品のテスト、E2E、ブラウザでの表示 |
| 更新 | **PASS** | テストと、`v0.0.8`・`v0.0.9`・`v0.0.10`・`v0.0.11`・`v0.0.12`・`v0.0.13`・`v0.0.14` からのリハーサル |
| 依存とライセンス | **PASS** | パッケージの変更なし。`pip-audit`、`npm audit`、ライセンス検証 |
| 配布物と文書 | **PASS** | アーカイブの事前検証、展開物のビルド、静的監査 |

---

## 3. 残っている項目

- `[Unverified: Docker イメージのビルド・Windows・Termux・スマホ実機・Firefox・Safari・タグ v0.0.15 での release.yml, reason: この環境では実行できない, how to verify: 監査証跡に記載の GitHub Actions とステージング環境]`
