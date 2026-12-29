# SectorTail v0.0.16 最終リリース監査

**Language / 言語**: [English](FINAL_RELEASE_AUDIT.md) | **日本語**

**v0.0.16 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 判定

**`READY FOR COMMIT, PR, TAG & GITHUB RELEASE`**。ただし、`dev` と PR の `CI gate` が、Windows と Docker ビルドを含めて通過することを条件とします。

- **テスト**: ローカルの全ゲートが通過しました。詳細は [監査証跡](AUDIT_EVIDENCE.ja.md) を参照してください。
- **更新**: `v0.0.8`〜`v0.0.15` は `/admin/update` から直接更新でき、「コード＋DB」のロールバックで元の状態へ戻せます。`v0.0.1`〜`v0.0.7` は、一度だけ CLI／インストーラ／Docker での更新が必要です。

---

## 2. 領域別の監査結果

| 領域 | 判定 | 根拠 |
|---|---|---|
| 別の場所だけに残すバックアップ | **PASS** | 模擬したサービスでのテストと、動作中の環境でのローカルフォルダへの保存 |
| 別の場所からの復元 | **PASS** | 照合・中断・上限のテスト |
| グループの再起動とポート | **PASS** | 修正の前後での、実際のプロセスを使ったテスト |
| 接続情報の保護 | **PASS** | 暗号化・伏せ字・削除のテスト |
| 別のディスクへの Modpack の導入 | **PASS** | 2 種類の配布元のテストと、実際の 2 つのファイルシステムの間での実行 |
| 更新 | **PASS** | テスト、同じデータでの新旧の版の切り替え、`v0.0.15`・`v0.0.14`・`v0.0.13`・`v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` からのリハーサル |
| 依存とライセンス | **PASS** | パッケージの変更なし。`pip-audit`、`npm audit`、ライセンス検証 |
| 配布物と文書 | **PASS** | アーカイブの事前検証、展開物のビルド、静的監査 |

---

## 3. 残っている項目

- `[Unverified: Docker イメージのビルド・Windows・Termux・実際のクラウドと NAS・実際の Bedrock を含むグループ・スマホ実機・Firefox・Safari・タグ v0.0.16 での release.yml, reason: この環境では実行できない, how to verify: 監査証跡に記載の GitHub Actions とステージング環境]`
