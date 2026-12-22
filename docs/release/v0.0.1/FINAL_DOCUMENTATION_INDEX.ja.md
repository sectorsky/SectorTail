# SectorTail v0.0.1 最終ドキュメント索引

**Language / 言語**: [English](FINAL_DOCUMENTATION_INDEX.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **`v0.0.1` 時点の記録**: 最新の索引は [docs/ja/index.md](../../ja/index.md) です。`v0.0.1` の各記録で件数が異なるのは、計測した時点が違うためです。対訳ペア数は `36`（初回監査 `2026-11-28`）→ `38`（整理後 `2026-11-28`）→ `39`（`2026-12-02` 以降）、配布 ZIP は `774` 件（`2026-11-28`）→ `820` 件（`2026-12-06`）、ORM モデルは `37`（基準時）→ `38`（`2026-11-28`）→ `43`（`v0.0.1` タグ）です。

---

## 1. ドキュメント網羅性・日英対応サマリー (`2026-12-02`)

| 日英対応ステータス区分 | 件数 | 内訳 |
|---|---|---|
| **両言語が存在し、内容一致を確認済み** | **39 ペア（78 ファイル）** | ルート直下 `7` ペア ＋ サブディレクトリ `AGENTS` `2` ペア ＋ `docs/{en,ja}/` `18` ペア ＋ `docs/release/v0.0.1/` `12` ペア |
| **両言語が存在するが内容差異あり** | **0 件** | 最終監査修正により構造・記述差異ゼロを達成 |
| **日本語版のみ** | **0 件** | すべての日本語文書に検証済み英語版が存在 |
| **英語版のみ** | **0 件** | すべての英語文書に検証済み日本語版が存在 |
| **廃止・統合済み** | **9 旧ファイル** | `docs/{en,ja}/` および `DESIGN.{md,ja.md}` へ統合移設済み（リンク切れ残存ゼロ） |
| **対象外（単一ファイル・データ・画像等）** | **57 ファイル** | 機械可読 JSON・`LICENSE`・`NOTICE`・`.env.example`（`7` 件）、単一ファイル `.github/` テンプレート（`4` 件）、PNG/SVG アセット（`46` 件） |

---

## 2. 同期済みバイリンガル正式ドキュメント台帳（`39` ペア）

### 2.1 リポジトリルートおよびサブディレクトリガイド（`9` ペア）

| 英語版ファイル | 日本語版ファイル | 対象読者 | 状態 | `README` 導線 | `AGENTS` 導線 | 最終確認日 |
|---|---|---|---|---|---|---|
| [`README.md`](../../../README.md) | [`README.ja.md`](../../../README.ja.md) | 全訪問者・利用者・開発者 | 内容一致確認済 | 起点 (Root) | Section 1 (`#1`) | 2026-11-28 |
| [`AGENTS.md`](../../../AGENTS.md) | [`AGENTS.ja.md`](../../../AGENTS.ja.md) | AI エージェント・貢献者 | 内容一致確認済 | ドキュメント案内 | 起点 (Root) | 2026-11-28 |
| [`backend/AGENTS.md`](../../../backend/AGENTS.md) | [`backend/AGENTS.ja.md`](../../../backend/AGENTS.ja.md) | バックエンド AI・開発者 | 内容一致確認済 | ドキュメント案内 | 必読順序＋Section 4 | 2026-11-28 |
| [`frontend/AGENTS.md`](../../../frontend/AGENTS.md) | [`frontend/AGENTS.ja.md`](../../../frontend/AGENTS.ja.md) | フロントエンド AI・開発者 | 内容一致確認済 | ドキュメント案内 | 必読順序＋Section 4 | 2026-11-28 |
| [`DESIGN.md`](../../../DESIGN.md) | [`DESIGN.ja.md`](../../../DESIGN.ja.md) | UI 開発者・デザイナー | 内容一致確認済 | 画面プレビュー＋案内 | Section 1 (`#10`) | 2026-11-28 |
| [`CONTRIBUTING.md`](../../../CONTRIBUTING.md) | [`CONTRIBUTING.ja.md`](../../../CONTRIBUTING.ja.md) | 外部貢献者 | 内容一致確認済 | 開発・貢献＋案内 | Section 1 経由 | 2026-11-28 |
| [`SECURITY.md`](../../../SECURITY.md) | [`SECURITY.ja.md`](../../../SECURITY.ja.md) | 利用者・脆弱性報告者 | 内容一致確認済 | セキュリティ報告＋案内 | Section 1 (`#8`) | 2026-11-28 |
| [`CODE_OF_CONDUCT.md`](../../../CODE_OF_CONDUCT.md) | [`CODE_OF_CONDUCT.ja.md`](../../../CODE_OF_CONDUCT.ja.md) | コミュニティ参加者 | 内容一致確認済 | 開発・貢献＋案内 | `CONTRIBUTING` 経由 | 2026-11-28 |
| [`CHANGELOG.md`](../../../CHANGELOG.md) | [`CHANGELOG.ja.md`](../../../CHANGELOG.ja.md) | 利用者・運用者 | 内容一致確認済 | ドキュメント案内 | `index` 経由 | 2026-11-28 |

### 2.2 トピック別常設ドキュメント（`docs/en/`・`docs/ja/`、`18` ペア）

| 英語版ファイル | 日本語版ファイル | 対象読者 | 状態 | `README` 導線 | `AGENTS` 導線 | 最終確認日 |
|---|---|---|---|---|---|---|
| [`docs/en/index.md`](../../en/index.md) | [`docs/ja/index.md`](../../ja/index.md) | 全読者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#12`) | 2026-11-28 |
| [`docs/en/getting-started.md`](../../en/getting-started.md) | [`docs/ja/getting-started.md`](../../ja/getting-started.md) | 利用者・導入担当者 | 内容一致確認済 | ドキュメント案内 | `index` 経由 | 2026-11-28 |
| [`docs/en/user-guide.md`](../../en/user-guide.md) | [`docs/ja/user-guide.md`](../../ja/user-guide.md) | 利用者 | 内容一致確認済 | 主な機能＋案内 | Section 1 (`#4`) | 2026-11-28 |
| [`docs/en/import-and-backup.md`](../../en/import-and-backup.md) | [`docs/ja/import-and-backup.md`](../../ja/import-and-backup.md) | 利用者・運用者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#4`＋マップ) | 2026-11-28 |
| [`docs/en/automation-and-monitoring.md`](../../en/automation-and-monitoring.md) | [`docs/ja/automation-and-monitoring.md`](../../ja/automation-and-monitoring.md) | 利用者・運用者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#4`＋マップ) | 2026-11-28 |
| [`docs/en/deployment.md`](../../en/deployment.md) | [`docs/ja/deployment.md`](../../ja/deployment.md) | 運用・構築担当者 | 内容一致確認済 | ドキュメント案内＋FAQ | `index` 経由 | 2026-11-28 |
| [`docs/en/operations.md`](../../en/operations.md) | [`docs/ja/operations.md`](../../ja/operations.md) | 運用・保守担当者 | 内容一致確認済 | ドキュメント案内＋FAQ | `index` 経由 | 2026-11-28 |
| [`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md) | [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) | 運用・リリース担当者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#13`) | 2026-11-28 |
| [`docs/en/release-guide.md`](../../en/release-guide.md) | [`docs/ja/release-guide.md`](../../ja/release-guide.md) | リリース担当者・メンテナ | 内容一致確認済 | ドキュメント案内 | Section 1 (`#13`＋マップ) | 2026-12-02 |
| [`docs/en/troubleshooting-and-faq.md`](../../en/troubleshooting-and-faq.md) | [`docs/ja/troubleshooting-and-faq.md`](../../ja/troubleshooting-and-faq.md) | 利用者・運用者 | 内容一致確認済 | ドキュメント案内＋FAQ | `index` 経由 | 2026-11-28 |
| [`docs/en/architecture.md`](../../en/architecture.md) | [`docs/ja/architecture.md`](../../ja/architecture.md) | 開発者・AI エージェント | 内容一致確認済 | ドキュメント案内 | Section 1 (`#1`, `#3`) | 2026-11-28 |
| [`docs/en/development.md`](../../en/development.md) | [`docs/ja/development.md`](../../ja/development.md) | 開発者・AI エージェント | 内容一致確認済 | 開発・貢献＋案内 | Section 1 (`#6`, `#9`) | 2026-11-28 |
| [`docs/en/api-and-websocket.md`](../../en/api-and-websocket.md) | [`docs/ja/api-and-websocket.md`](../../ja/api-and-websocket.md) | 開発者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#5`) | 2026-11-28 |
| [`docs/en/database.md`](../../en/database.md) | [`docs/ja/database.md`](../../ja/database.md) | 開発者 | 内容一致確認済 | ドキュメント案内 | Section 1 (`#5`) | 2026-11-28 |
| [`docs/en/configuration.md`](../../en/configuration.md) | [`docs/ja/configuration.md`](../../ja/configuration.md) | 導入・運用・開発者 | 内容一致確認済 | ドキュメント案内 | `index` 経由 | 2026-11-28 |
| [`docs/en/security-model.md`](../../en/security-model.md) | [`docs/ja/security-model.md`](../../ja/security-model.md) | 運用・監査・開発者 | 内容一致確認済 | セキュリティ報告＋案内 | Section 1 (`#8`) | 2026-11-28 |
| [`docs/en/testing-and-licensing.md`](../../en/testing-and-licensing.md) | [`docs/ja/testing-and-licensing.md`](../../ja/testing-and-licensing.md) | 開発者・QA | 内容一致確認済 | 開発・貢献＋案内 | Section 1 (`#7`, `#11`) | 2026-11-28 |
| [`docs/en/glossary.md`](../../en/glossary.md) | [`docs/ja/glossary.md`](../../ja/glossary.md) | 翻訳者・AI・開発者 | 内容一致確認済 | ドキュメント案内 | 必読順序＋`index` | 2026-11-28 |

### 2.3 リリース記録および最終監査報告書（`docs/release/v0.0.1/`、`12` ペア）

| 英語版ファイル | 日本語版ファイル | 主な用途・対象読者 | 状態 | 到達導線 | 最終確認日 |
|---|---|---|---|---|---|
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](IMPLEMENTATION_PLAN.ja.md) | リリース担当・AI | Phase 0 基準計画（リンク修正済） | `index`＋文書群バー | 2026-11-28 |
| [`TEST_PLAN.md`](TEST_PLAN.md) | [`TEST_PLAN.ja.md`](TEST_PLAN.ja.md) | QA・開発者 | Phase 0 基準計画（リンク修正済） | `index`＋文書群バー | 2026-11-28 |
| [`DOCUMENTATION_PLAN.md`](DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](DOCUMENTATION_PLAN.ja.md) | ライター・AI | Phase 0 基準計画（リンク修正済） | `index`＋文書群バー | 2026-11-28 |
| [`README_IMPROVEMENT_PLAN.md`](README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](README_IMPROVEMENT_PLAN.ja.md) | メンテナ | Phase 0 基準計画（リンク修正済） | `index`＋文書群バー | 2026-11-28 |
| [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](RELEASE_CHECKLIST.ja.md) | リリース担当 | 運用中 Go/No-Go ゲート | `index`＋文書群バー | 2026-11-28 |
| [`RISK_REGISTER.md`](RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](RISK_REGISTER.ja.md) | メンテナ・セキュリティ | 運用中リスク管理台帳 | `index`＋文書群バー | 2026-11-28 |
| [`AUDIT_EVIDENCE.md`](AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](AUDIT_EVIDENCE.ja.md) | 監査担当 | Phase 0 基準監査（リンク修正済） | `index`＋文書群バー | 2026-11-28 |
| [`DOCUMENTATION_FINAL_AUDIT.md`](DOCUMENTATION_FINAL_AUDIT.md) | [`DOCUMENTATION_FINAL_AUDIT.ja.md`](DOCUMENTATION_FINAL_AUDIT.ja.md) | メンテナ・監査担当 | 内容一致確認済（文書監査） | `index`＋文書群バー | 2026-11-28 |
| [`README_IMPROVEMENT_REPORT.md`](README_IMPROVEMENT_REPORT.md) | [`README_IMPROVEMENT_REPORT.ja.md`](README_IMPROVEMENT_REPORT.ja.md) | メンテナ | 内容一致確認済（README 報告） | `index`＋文書群バー | 2026-11-28 |
| [`FINAL_DOCUMENTATION_INDEX.md`](FINAL_DOCUMENTATION_INDEX.md) | [`FINAL_DOCUMENTATION_INDEX.ja.md`](FINAL_DOCUMENTATION_INDEX.ja.md) | 全読者・AI | 内容一致確認済（総合索引） | `README`・`AGENTS` 直結 | 2026-11-28 |
| [`FINAL_RELEASE_AUDIT.md`](FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 内容一致確認済（最終リリース監査） | `README`・`AGENTS` 直結 | 2026-11-28 |
| [`FINAL_CLEANUP_REPORT.md`](FINAL_CLEANUP_REPORT.md) | [`FINAL_CLEANUP_REPORT.ja.md`](FINAL_CLEANUP_REPORT.ja.md) | メンテナ・監査担当 | 内容一致確認済（クリーンアップ報告） | `README`＋文書群バー | 2026-11-28 |

---

## 3. 廃止・統合済み旧ファイルおよび対象外アセット

- **廃止・統合済み旧ファイル（削除済）**:
  - `docs/CONFIGURATION.md` → [`docs/en/configuration.md`](../../en/configuration.md) / [`docs/ja/configuration.md`](../../ja/configuration.md) へ統合
  - `docs/logging.md` → [`docs/en/operations.md`](../../en/operations.md) / [`docs/ja/operations.md`](../../ja/operations.md) へ統合
  - `docs/commenting.md`・`docs/commenting.en.md` → [`docs/en/development.md`](../../en/development.md) / [`docs/ja/development.md`](../../ja/development.md) へ統合
  - `docs/licensing.md`・`docs/licensing.en.md` → [`docs/en/testing-and-licensing.md`](../../en/testing-and-licensing.md) / [`docs/ja/testing-and-licensing.md`](../../ja/testing-and-licensing.md) へ統合
  - `docs/releasing.md`・`docs/releasing.en.md` → [`docs/en/updating-and-rollback.md`](../../en/updating-and-rollback.md) / [`docs/ja/updating-and-rollback.md`](../../ja/updating-and-rollback.md) および [`docs/en/release-guide.md`](../../en/release-guide.md) / [`docs/ja/release-guide.md`](../../ja/release-guide.md) へ統合
  - `frontend/public/images/README.md` → 公開アセット領域から削除し、一覧を [`DESIGN.md`](../../../DESIGN.md) / [`DESIGN.ja.md`](../../../DESIGN.ja.md) へ移設
- **対象外・日英単一ファイル・機械可読データ**:
  - 法務・SSOT データ: [`LICENSE`](../../../LICENSE), [`NOTICE`](../../../NOTICE), [`data/app-info.json`](../../../data/app-info.json), [`docs/design-tokens.json`](../../../docs/design-tokens.json), [`data/license/node-licenses.json`](../../../data/license/node-licenses.json), [`data/license/python-licenses.json`](../../../data/license/python-licenses.json), [`.env.example`](../../../.env.example)。
  - 単一ファイルバイリンガル GitHub テンプレート: [`.github/pull_request_template.md`](../../../.github/pull_request_template.md), [`.github/ISSUE_TEMPLATE/bug_report.yml`](../../../.github/ISSUE_TEMPLATE/bug_report.yml), [`.github/ISSUE_TEMPLATE/feature_request.yml`](../../../.github/ISSUE_TEMPLATE/feature_request.yml), [`.github/ISSUE_TEMPLATE/config.yml`](../../../.github/ISSUE_TEMPLATE/config.yml)。
  - 画像アセット（`46` 件）: `docs/assets/screenshots/` 配下の実写 PNG 5 件および `frontend/public/images/` 配下の SVG/PNG 41 件。

---

## 4. 導線・リンク網羅性チェック総括

- **`README.md` および `README.ja.md`**: すべてのルートガバナンス文書（`CONTRIBUTING`, `CODE_OF_CONDUCT`, `SECURITY`, `DESIGN`, `CHANGELOG`, `AGENTS`, `LICENSE`, `NOTICE`）、全 `docs/{en,ja}/` トピック（直接または `docs/{en,ja}/index.md` 経由）、および `FINAL_DOCUMENTATION_INDEX.{md,ja.md}` へ到達可能。
- **`AGENTS.md` および `AGENTS.ja.md`**: 必須 13 領域、`backend/AGENTS.{md,ja.md}`、`frontend/AGENTS.{md,ja.md}`、`docs/{en,ja}/glossary.md`、および `FINAL_DOCUMENTATION_INDEX.{md,ja.md}` へ迷いなく到達可能。
- **相互言語切替**: 全 `39` ペアすべてが先頭 25 行以内の Markdown 言語切替リンクを有し、`python3 scripts/check_docs_sync.py --strict --require-full-tree` で機械検証されています。
