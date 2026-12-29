# SectorTail v0.0.16 リリースチェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.16 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. 判定ルール

`[Automated]` は最終編集後の合格を必須とします。`[Human]` は、GitHub や実機での作業が完了するまで未チェックのまま管理します。

---

## 2. ゲート 1 — コードとテスト

- [x] `[Automated]` `version=0.0.16` が全派生ファイルと一致（`check_app_info_sync.py`）。
- [x] `[Automated]` Python 3.11・3.12・3.13 の `pytest` が通過（各 **1727** 件）。
- [x] `[Automated]` Node.js 20.18・22 でフロントエンドの検査とビルドが通過（Vitest **334** 件）。
- [x] `[Automated]` Playwright E2E が通過（**16** 件）。
- [x] `[Automated]` `pip-audit` と `npm audit --audit-level=high` が通過。

---

## 3. ゲート 2 — 更新と配布物

- [x] `[Automated]` `v0.0.15`・`v0.0.14`・`v0.0.13`・`v0.0.12`・`v0.0.11`・`v0.0.10`・`v0.0.9`・`v0.0.8` からのオンライン更新、「コード＋DB」のロールバック、ZIP での再更新が成功。
- [x] `[Automated]` `SectorTail-v0.0.16.zip` が全 **43** 画面を収録し、展開物だけでビルドが成功。

---

## 4. ゲート 3 — 文書

- [x] `[Automated]` `CHANGELOG`、画面写真 5 枚を含む `README`、各ガイド、リリース文書 6 組を日英で更新。
- [x] `[Automated]` `--check-git-diff origin/main` を含む静的監査がすべて通過。

---

## 5. ゲート 4 — GitHub とリリース後

- [ ] `[Human]` `dev` をプッシュして `main` 向け PR を作成し、Windows と Docker ビルドを含む `CI gate` が緑になることを確認する。
- [ ] `[Human]` `dev` を削除せずにマージし、`main` でタグ `v0.0.16` を作成してプッシュする。
- [ ] `[Human]` [`release.yml`](../../../.github/workflows/release.yml) が 5 アセットを公開したことを確認し、リリースノートを編集して **Set as the latest release** を有効のままにする。
- [ ] `[Human]` 実際の `v0.0.15` 環境を `/admin/update` から更新し、グループの定時の再起動で全サーバーが起動することを確認する。
- [ ] `[Human]` 「別の場所だけ」を本格的に使う前に、実際の保存先で 1 回保存し、復元できることを確認する。
