# SectorTail v0.0.1 ドキュメント体系・日英同期整備計画書

**Language / 言語**: [English](DOCUMENTATION_PLAN.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **Phase 0 基準計画スナップショット（`2026-11-25` 作成）**: 本ファイルは Phase 7 構築前の設計計画です。統合削除済みの旧ドキュメント（`docs/CONFIGURATION.md`, `docs/logging.md`, `docs/commenting*.md`, `docs/licensing*.md`, `docs/releasing*.md`, `frontend/public/images/README.md`）への参照はリンク切れ防止のためインラインコード表記（`...`）へ変換しています。完了後の最新文書一覧（全 `39` ペア、`2026-12-02` 時点）は [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) および [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) をご参照ください。

---

## 1. ドキュメント構成と命名規約

SectorTail の公式ドキュメントは、人間と特定の AI モデル／IDE に依存しない開発支援エージェントの双方が等しく利用できる、完全対称な日英バイリンガル情報基盤として整備する。

1. **リポジトリ直下の入口・ガバナンス文書ペア**（英語 `*.md` と日本語 `*.ja.md`、冒頭に相互言語リンクを配置）：
   - 人間向け総合入口: `README.md` / `README.ja.md`
   - AI エージェント向け入口: `AGENTS.md` / `AGENTS.ja.md`
   - UI デザインガイドライン正本: `DESIGN.md` / `DESIGN.ja.md` ＋ [`docs/design-tokens.json`](../../../docs/design-tokens.json)
   - コミュニティ・セキュリティ規定: `CONTRIBUTING.md` / `CONTRIBUTING.ja.md`、`SECURITY.md` / `SECURITY.ja.md`、`CODE_OF_CONDUCT.md` / `CODE_OF_CONDUCT.ja.md`、`CHANGELOG.md` / `CHANGELOG.ja.md`、[`LICENSE`](../../../LICENSE)、`NOTICE`。
2. **サブディレクトリ単位の AI ガイド（適用範囲限定＋上位優先明記）**：
   - `backend/AGENTS.md` / `backend/AGENTS.ja.md` — バックエンド固有規約のみ（SQLAlchemy async、`joserfc`/`argon2-cffi`、[`backend/core/logging.py`](../../../backend/core/logging.py) ロガー名前空間、`resolve_within` 境界検査、CSRF/認証、pytest）を記載。矛盾時は上位 `AGENTS.md` を最優先する旨を明記。
   - `frontend/AGENTS.md` / `frontend/AGENTS.ja.md` — フロントエンド固有規約のみ（`DESIGN.md` トークン、`dark:` 必須、300 行分割、`@/lib/logger`、`withCredentials`+CSRF、`@serwist/next`、`data/lang/*.json` i18n、Vitest/Playwright）を記載。矛盾時は上位 `AGENTS.md` を最優先する旨を明記。
3. **常設ドキュメント (`docs/en/` と `docs/ja/`：17 トピック = 34 ファイル完全対称)**：
   - 既存ファイルと衝突・命名逆転していた旧 `docs/CONFIGURATION.md`、`docs/logging.md`、`docs/commenting.md`/`.en.md`、`docs/licensing.md`/`.en.md`、`docs/releasing.md`/`.en.md` を最新実装に合わせて統合修正し、`docs/{en,ja}/<topic>.md` の一貫した構成へ整理する。
4. **バージョン別リリースエンジニアリング記録 (`docs/release/v0.0.1/`)**：
   - `IMPLEMENTATION_PLAN`, `TEST_PLAN`, `DOCUMENTATION_PLAN`, `README_IMPROVEMENT_PLAN`, `RELEASE_CHECKLIST`, `RISK_REGISTER`, `AUDIT_EVIDENCE` の日英ペアを保管する。

---

## 2. 対象者別ドキュメント網羅と実コード準拠ルール

すべての文書は `HEAD 636241d` の実コードと Phase 1〜6 改修仕様に厳密に基づき、存在しない機能の手順を絶対に書かない。未実装機能（Passkeys/WebAuthn、ユーザー SSO ログイン、UPnP/NAT-PMP/トンネル、Hangar/SpigotMC、Datapacks 管理、コンソール以外の WebSocket）は必ず「既知の制約・ロードマップ」欄に正直に分類する。

### 2.1 利用者向け (`docs/{en,ja}/getting-started.md`, `user-guide.md`, `import-and-backup.md`, `automation-and-monitoring.md`, `troubleshooting-and-faq.md`)
- 概要・全 16 種サーバー対応（6 カテゴリ：`vanilla`, `bedrock`, `forge`, `neoforge`, `fabric`, `paper`, `purpur`, `folia`, `velocity`, `bungeecord`, `waterdogpe`, `viaproxy`, `geyser_standalone`, `bedrock_connect`, `mc_xbox_broadcast`, `youer`）。
- 対応環境・動作要件比較表（Windows 10/11、Ubuntu 22.04/24.04、Docker、Termux Experimental）。
- インストール・初回セットアップ（Docker Compose、OS セットアップ/起動スクリプト、初回ランダム初期パスワード＋`/security` 強制変更手順）。
- 基本操作、コンソール（WS／HTTP ポーリングフォールバック）、`server.properties`、プレイヤー、Mod/Plugin（Modrinth/CurseForge）、World/ディメンションリセット。
- 4 種インポート、10 種保存先バックアップ＆復元（`Local`, `S3`, `Google Drive`, `OneDrive`, `Dropbox`, `FTP`, `FTPS`, `SFTP`, `SMB/CIFS`, `WebDAV`、`BACKUP_ALLOWED_LOCAL_ROOTS`）。
- 更新・ロールバック、トラブルシューティング、FAQ。

### 2.2 開発者向け (`docs/{en,ja}/architecture.md`, `development.md`, `api-and-websocket.md`, `database.md`, `testing-and-licensing.md`, `DESIGN.{md,ja.md}`, `CONTRIBUTING.{md,ja.md}`, `glossary.md`)
- システム構成・ディレクトリ構成（バックエンド 42 ルーター／常駐サービス／起動スーパーバイザ、フロントエンド 35 ルート／45 フック／Serwist PWA）。
- 開発環境構築（統一後 Python 3.11+、Node.js 20.9+、`.venv`、環境変数）、デバッグ方法、フロントエンド・バックエンド開発指針。
- API・WebSocket 仕様（42 ルーター概要、`HttpOnly` Cookie + CSRF / Bearer 認証、`X-Reauth-Token`、レート制限、WS チケットプロトコル、`i18n:` エラー応答）。
- DB・マイグレーション仕様（最終 `v0.0.1` `43` SQLAlchemy モデル／ベースライン `37`、SQLite WAL・`foreign_keys=ON`、起動時冪等マイグレーション手順）。
- i18n 更新規約（`data/lang/{en_US,ja_JP}.json`、カスタム言語保護）、ゆめかわ調 UI デザイン規約（`DESIGN.md`, `dream-neon-*`）、日英コメント・コーディング規約、テスト方針（pytest/Vitest/Playwright/独自リンタ）、依存ライセンス・SPDX 管理。

### 2.3 運用・保守・リリース向け (`docs/{en,ja}/deployment.md`, `operations.md`, `updating-and-rollback.md`, `configuration.md`, `security-model.md`, `CHANGELOG.{md,ja.md}`)
- 本番環境構築（Ubuntu `--install-systemd`・Windows・Docker・Termux Experimental・Nginx/Caddy HTTPS+WSS リバースプロキシ設定例）。
- 日常運用・保守（管理ログ API 8 本・アーカイブ、SFTP 運用 `SFTP_ENABLED`、DB メンテナンス、`SECRET_KEY` ローテーション注意、障害復旧）。
- 更新・ロールバック（`app-info.json` SSOT、`.sha256` ＆ CycloneDX SBOM 配布物、Docker コンテナ更新、手動 ZIP 更新、CLI `rollback.{sh,bat}`）。
- セキュリティ設計（脅威モデル、RBAC/スコープ/委任、MFA/再認証、アーカイブ/SSRF/JVM 防御、本番ハードニングチェックリスト）。

### 2.4 モデル・IDE 非依存の AI 向け入口 (`AGENTS.md` / `AGENTS.ja.md` + サブディレクトリ `AGENTS`)
特定の AI モデル名（Claude, Gemini, GPT, Codex 等）、特定 IDE 名・専用設定ファイル、チャット専用機能を一切前提とせず、標準 Markdown のプロジェクト規範として作成し、以下の **必須 13 項目** へ確実に到達させる：
1. プロジェクトの目的・全体構成（`README.ja.md`, `architecture.md`）
2. 必須ルール・禁止事項（セキュリティ、SSOT、秘密情報排除、開発時表現禁止、汎用手順）
3. アーキテクチャ（`architecture.md`）
4. 機能仕様（`user-guide.md`, `automation-and-monitoring.md`）
5. API・DB（`api-and-websocket.md`, `database.md`）
6. 開発環境（`development.md`）
7. テスト・品質基準（`testing-and-licensing.md`）
8. セキュリティ注意事項（`security-model.md`）
9. i18n 更新ルール（`development.md`）
10. UI・デザイン規約（`DESIGN.ja.md`, `docs/design-tokens.json`）
11. ライセンス・SPDX（`testing-and-licensing.md`, `NOTICE`）
12. 日英ドキュメント同時更新ルール（`docs/ja/index.md`, `scripts/check_docs_sync.py`）
13. リリース・更新ホワイトリスト手順（`updating-and-rollback.md`）

**AI エージェント安全行動プロトコル（`AGENTS.{md,ja.md}` 内に明文化）**：
- **変更前既存機能確認**: 変更前に必ず対象周辺コードと仕様を確認し、既存機能を破壊しない。
- **推測実装禁止**: 不明点は推測で決めず実コードを確認するか、判断が必要な設計点のみ選択肢＋推奨案で質問する。
- **未確認・参照不能時の報告規約**: `[未確認: <対象>, 理由: <ツール/権限/環境制約>, 確認方法: <具体的コマンドや手順>]` を必須とし、未実行テストを合格と記載しない。
- **完了報告フォーマット**: 変更ファイル一覧・変更内容・実行コマンドと結果件数・セキュリティ/i18n/日英同期検証結果・未確認事項を構造化して報告する。

---

## 3. 日英ドキュメント完全対応表（全配置ファイル管理台帳）

*(Phase 0 計画策定時の基準台帳です。監査後の確定台帳（全 `39` ペア）は [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) をご覧ください)*

| 英語版ファイル | 日本語版ファイル | 対象読者 | 目的 | 更新責任・更新条件 | 対応状況 | 最終整合性確認日 |
|---|---|---|---|---|---|---|
| `README.md` | `README.ja.md` | 全訪問者・利用者・開発者 | 人間向け総合入口・6 対象者別導線 | メンテナ／リリース・主要機能変更時 | Phase 7 予定 | 未確認 |
| `AGENTS.md` | `AGENTS.ja.md` | AI エージェント・開発者 | モデル非依存の必須 13 項目・規約入口 | メンテナ／開発規約・技術基盤変更時 | Phase 7 予定 | 未確認 |
| `backend/AGENTS.md` | `backend/AGENTS.ja.md` | バックエンド開発者・AI | FastAPI/async DB/認証/pytest 固有補足 | メンテナ／バックエンド基盤変更時 | Phase 7 予定 | 未確認 |
| `frontend/AGENTS.md` | `frontend/AGENTS.ja.md` | フロント開発者・AI | トークン/300 行分割/CSRF/E2E 固有補足 | メンテナ／フロント基盤変更時 | Phase 7 予定 | 未確認 |
| `DESIGN.md` | `DESIGN.ja.md` | UI 開発者・デザイナー | UI デザインガイドライン正本 (`dream-neon-*`) | UI 変更者／`globals.css` 変更時同時 | Phase 7 予定 | 未確認 |
| `CONTRIBUTING.md` | `CONTRIBUTING.ja.md` | 外部コントリビューター | Issue 方針・著作権方針・規約案内 | メンテナ／運営方針変更時 | Phase 7 予定 | 未確認 |
| `SECURITY.md` | `SECURITY.ja.md` | セキュリティ報告者・利用者 | 脆弱性報告窓口・対象バージョン規定 | メンテナ／窓口・サポート方針変更時 | Phase 7 予定 | 未確認 |
| `CODE_OF_CONDUCT.md` | `CODE_OF_CONDUCT.ja.md` | コミュニティ全般 | 行動規範・連絡窓口 | メンテナ／規範改定時 | Phase 7 予定 | 未確認 |
| `CHANGELOG.md` | `CHANGELOG.ja.md` | 利用者・運用者 | `v0.0.1` からの公式変更履歴 | リリース担当／タグ発行時 | Phase 7 予定 | 未確認 |
| `docs/en/index.md` | `docs/ja/index.md` | 全読者 | 全文書目次および日英同期台帳 | ドキュメント担当／文書追加削除時 | Phase 7 予定 | 未確認 |
| `docs/en/getting-started.md` | `docs/ja/getting-started.md` | 利用者・導入担当者 | OS/Docker 要件・導入・初回 PW 変更 | 導入/UI 担当／インストール仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/user-guide.md` | `docs/ja/user-guide.md` | 利用者 | 16 種サーバー・コンソール・ファイル・Mod・World | 機能担当／操作 UI・サーバー仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/import-and-backup.md` | `docs/ja/import-and-backup.md` | 利用者・運用者 | 4 種インポート・10 種バックアップ・復元 | 保存/インポート担当／保存先仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/automation-and-monitoring.md` | `docs/ja/automation-and-monitoring.md` | 利用者・運用者 | スケジューラ・ドライラン・アラート・分析・通知 | 自動化/分析担当／設定仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/deployment.md` | `docs/ja/deployment.md` | 運用・導入担当者 | Ubuntu systemd/Win/Docker/Termux/HTTPS リバプロ | 運用/インフラ担当／構成変更時 | Phase 7 予定 | 未確認 |
| `docs/en/operations.md` | `docs/ja/operations.md` | 運用・保守担当者 | 日常運用・ログ API 8 本・SFTP・DB 保守・復旧 | 運用担当／ログ・運用 CLI 変更時 | Phase 7 予定 | 未確認 |
| `docs/en/updating-and-rollback.md` | `docs/ja/updating-and-rollback.md` | 運用・リリース担当者 | `.sha256` 更新・Docker/手動 ZIP 更新・CLI ロールバック・SSOT | 更新/リリース担当／配布仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/troubleshooting-and-faq.md` | `docs/ja/troubleshooting-and-faq.md` | 利用者・運用者 | 起動ゲート・ポート・WS 降格・Java・Termux 制約・FAQ | サポート担当／既知事象追加時 | Phase 7 予定 | 未確認 |
| `docs/en/architecture.md` | `docs/ja/architecture.md` | 開発者・AI | 全体構成・常駐タスク・起動スーパーバイザ設計 | アーキテクト／モジュール構造変更時 | Phase 7 予定 | 未確認 |
| `docs/en/development.md` | `docs/ja/development.md` | 開発者・AI | 開発環境・デバッグ・コメント規約・i18n 規約 | 開発担当／環境・開発規約変更時 | Phase 7 予定 | 未確認 |
| `docs/en/api-and-websocket.md` | `docs/ja/api-and-websocket.md` | 開発者 | 42 ルーター・Cookie/CSRF・WS チケット・エラー契約 | API 担当／エンドポイント仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/database.md` | `docs/ja/database.md` | 開発者 | 執筆時点 `38` ORM モデル (基準 37＋1)・SQLite WAL・起動時マイグレーション | DB 担当／モデル・マイグレーション変更時 | Phase 7 予定 | 未確認 |
| `docs/en/configuration.md` | `docs/ja/configuration.md` | 導入/運用/開発者 | `.env` 全変数・`app-info.json` SSOT・優先順位 | 設定担当／`Settings` 変数変更時 | Phase 7 予定 | 未確認 |
| `docs/en/security-model.md` | `docs/ja/security-model.md` | 運用・監査・開発者 | 脅威モデル・RBAC/MFA・SSRF/アーカイブ/JVM 防御 | セキュリティ担当／防御仕様変更時 | Phase 7 予定 | 未確認 |
| `docs/en/testing-and-licensing.md` | `docs/ja/testing-and-licensing.md` | 開発者・QA | pytest/Vitest/Playwright/リンタ・OSS ライセンス手順 | QA/法務担当／検査・依存変更時 | Phase 7 予定 | 未確認 |
| `docs/en/glossary.md` | `docs/ja/glossary.md` | 翻訳者・AI・開発者 | 日英統制用語集・変更禁止技術識別子一覧 | ドキュメント担当／新概念追加時 | Phase 7 予定 | 未確認 |
| [`docs/release/v0.0.1/IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](IMPLEMENTATION_PLAN.ja.md) | リリース担当・AI・開発者 | 段階別リリース実装計画書 | リリース担当／計画変更時 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/TEST_PLAN.md`](TEST_PLAN.md) | [`TEST_PLAN.ja.md`](TEST_PLAN.ja.md) | QA・開発者 | 自動検査・OS 別テスト計画 | QA 担当／テスト追加時 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/DOCUMENTATION_PLAN.md`](DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](DOCUMENTATION_PLAN.ja.md) | ライター・AI | 文書体系・同期台帳計画 | 文書担当／構成変更時 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md`](README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](README_IMPROVEMENT_PLAN.ja.md) | メンテナ | 人間向け入口の設計・アセット仕様 | 文書担当 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](RELEASE_CHECKLIST.ja.md) | リリース担当 | 公開前 Go/No-Go 判定チェックリスト | リリース担当／Phase 8–9 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/RISK_REGISTER.md`](RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスクと軽減策管理台帳 | リスク担当／Phase 1–8 | 完了 (Phase 0) | 2026-11-25 |
| [`docs/release/v0.0.1/AUDIT_EVIDENCE.md`](AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](AUDIT_EVIDENCE.ja.md) | 監査者・メンテナ | 初回監査根拠インデックス (`HEAD 636241d`) | 監査担当／基準スナップショット | 完了 (Phase 0) | 2026-11-25 |

---

## 4. 片側更新検知スクリプト (`scripts/check_docs_sync.py`) と用語集規約

### 4.1 自動検査項目（Phase 6 新設・Phase 7 以降常時有効）
1. **対称ペア実在検証**: 対応表に登録された全英語版・日本語版ファイルの 1:1 存在確認。
2. **双方向リンク・リンク切れ検証**: 各文書の言語切替リンクの存在と、全相対リンク先の実在確認。
3. **構造一致検証 (`--strict`)**: H1 が 1 つであり、H2 セクション数およびコードブロック数が日英間で一致することを確認。
4. **片側コミット検知 (`--check-git-diff`)**: Git 差分でペアの片方だけが更新された場合にエラー終了し、同時更新漏れを機械的に防止。

### 4.2 用語集と不変識別子ルール
`docs/{en,ja}/glossary.md` により日英で訳語が揺れないよう統制すると同時に、CLI ファイル名・`.env` キー名（`APP_PORT`, `SECRET_KEY`, `SFTP_ENABLED`, `BACKUP_ALLOWED_LOCAL_ROOTS`）・API パス・DB モデル名・i18n キー・デザイントークン（`dream-neon-pink`, `.card-puffy`, `.btn-puffy*`）は翻訳改変禁止として明記する。

---

## 5. 既存ドキュメント不備の解消計画（Phase 7 対応表）

| 監査対象ファイル | 確認された不備 (`[確認済み]`) | Phase 7 での解消処置 |
|---|---|---|
| [`README.md`](../../../README.md#L13-L196) | 日本語のみ、存在しない `scripts/reencrypt_oauth_secrets.py` 記載 (L82)、6/16 サーバーのみ (L13)、古い本番起動/design-lint 記述、`HOST` 誤記 (L46)、既存 `docs/` 3 本未リンク | `README.md` (EN) ＋ `README.ja.md` (JA) へ分離し全リンク・変数・16 種・スーパーバイザ仕様・Mojang 免責を反映 |
| [`AGENTS.md`](../../../AGENTS.md#L3-L75) | 日本語のみ、特定製品名・不存在設定ファイル参照、`旧憲法の継承`・チャット貼付前提、誤パス `frontend/src/generated/app-info.json` (L75) | モデル非依存の `AGENTS.{md,ja.md}` ＋ `backend/`・`frontend/` サブガイドへ再構築し `appInfo.generated.json` 等を完全修正 |
| [`DESIGN.md`](../../../DESIGN.md)・[`docs/design-tokens.json`](../../../docs/design-tokens.json) | `neon-*` 表記と実体 `dream-neon-*` の不一致、ステータスドット 7 種 vs 5 種、`.custom-scrollbar` 欠落、`不具合①` / `旧憲法` 表現 | トークン名を `dream-neon-*` へ統一し状態数・クラスを実装一致させ、EN/JA 両版へ整備 |
| 旧 `docs/CONFIGURATION.md` (`#L30-L62`) | 日本語のみ、`APP_DEBUG=false` 時 Swagger 非公開記載の不整合 (Phase 2 で実修正)、`scripts/sync-app-info.js` 誤記 | `docs/{en,ja}/configuration.md` へ移行し Phase 2/3/5 追加変数含めて修正 |
| 旧 `docs/logging.md` (`#L57-L219`) | 日本語のみ、管理ログ API 8 本中 2 本のみ記載、`PATCH /settings` 後挙動との差異、`backend/.venv` 参照 | `docs/{en,ja}/operations.md` へ 8 API・正確挙動・ルート `.venv` 前提で統合 |
| 旧 `docs/commenting.md` / `.en.md` | 日英相互リンク欠落 | `docs/{en,ja}/development.md` へ相互リンク＆最新 `--strict` 仕様で統合 |
| 旧 `docs/licensing.md` / `.en.md` | `(UI 実装は別タスク)` 陳腐化、「直接依存のみ」誤記、`backend/.venv`・`アプローチA` 残存 | `docs/{en,ja}/testing-and-licensing.md` へ最新 `AboutAppModal`・`NOTICE`・SPDX・SBOM 手順で統合 |
| 旧 `docs/releasing.md` / `.en.md` | `frontend/src/generated/app-info.json` 誤パス、狭い `ruff` 範囲、英語版での重要注記欠落 | `docs/{en,ja}/updating-and-rollback.md` へ `.sha256`・SBOM・コンテナ更新仕様含め統合 |
| [`.github/pull_request_template.md`](../../../.github/pull_request_template.md#L5-L7) | `.github/` 相対での `CONTRIBUTING.md` リンク切れ、チェックリスト日本語のみ | `../CONTRIBUTING.{md,ja.md}` 修正＋日英併記チェックリスト化 |
| 旧 `frontend/public/images/README.md` | `/images/README.md` で外部公開中、14/26 SVG のみ記載、内容矛盾 | Phase 1 で削除（正規アセット説明は `DESIGN.{md,ja.md}` へ整理） |
