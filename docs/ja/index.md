# SectorTail ドキュメント総合案内 (`docs/ja/index.md`)

> **Language / 言語**: [English](../en/index.md) | **日本語**

**SectorTail v0.0.16** 公式ドキュメントライブラリへようこそ。すべての正式ガイドは英語版（[`docs/en/`](../en/index.md)）と日本語版（[`docs/ja/`](../ja/index.md)）の 1:1 構造対称性を維持しています。

---

## 1. 役割別クイックナビゲーション

| 対象読者 | 推奨ガイド一覧 |
|---|---|
| **利用者 (End Users)** | [導入・初回セットアップ](getting-started.md) · [ユーザーガイド](user-guide.md) · [インポートとバックアップ](import-and-backup.md) · [自動化と監視](automation-and-monitoring.md) · [更新とロールバック](updating-and-rollback.md) · [アンインストール手順](uninstalling.md) · [トラブルシューティング・FAQ](troubleshooting-and-faq.md) |
| **構築・初期設定担当者** | [導入・初回セットアップ](getting-started.md) · [環境変数と設定リファレンス](configuration.md) · [デプロイガイド](deployment.md) · [更新とロールバック](updating-and-rollback.md) · [アンインストール手順](uninstalling.md) |
| **運用・保守担当者** | [デプロイガイド](deployment.md) · [運用・ログ・SFTP・DB保守](operations.md) · [更新とロールバック](updating-and-rollback.md) · [アンインストール手順](uninstalling.md) · [管理者緊急回復](admin-recovery.md) · [セキュリティ設計モデル](security-model.md) · [トラブルシューティング・FAQ](troubleshooting-and-faq.md) |
| **開発者 (Developers)** | [システムアーキテクチャ](architecture.md) · [開発ガイド](development.md) · [API・WebSocket 仕様](api-and-websocket.md) · [データベース設計](database.md) · [環境変数と設定リファレンス](configuration.md) · [テストとライセンス](testing-and-licensing.md) |
| **貢献者・AI エージェント** | [AGENTS.ja.md](../../AGENTS.ja.md) · [backend/AGENTS.ja.md](../../backend/AGENTS.ja.md) · [frontend/AGENTS.ja.md](../../frontend/AGENTS.ja.md) · [DESIGN.ja.md](../../DESIGN.ja.md) · [CONTRIBUTING.ja.md](../../CONTRIBUTING.ja.md) · [用語集](glossary.md) |
| **リリース・監査担当者** | [リリース作業ガイド](release-guide.md) · [更新とロールバック](updating-and-rollback.md) · [テストとライセンス](testing-and-licensing.md) · [CHANGELOG.ja.md](../../CHANGELOG.ja.md) · [リリースチェックリスト (v0.0.16)](../release/v0.0.16/RELEASE_CHECKLIST.ja.md) · [最終リリース監査 (v0.0.16)](../release/v0.0.16/FINAL_RELEASE_AUDIT.ja.md) |

---

## 2. 常設ガイド全 20 トピック (`docs/en/` & `docs/ja/`)

| # | ファイル名 | 概要 | 主な読者 |
|---|---|---|---|
| 1 | [index.md](index.md) | ドキュメント総合案内および日英対訳マトリクス | 全読者 |
| 2 | [getting-started.md](getting-started.md) | システム要件、OS/Docker 導入・起動・停止早見、初回管理者設定 | 利用者・構築担当者 |
| 3 | [user-guide.md](user-guide.md) | 16 サーバー種別、コンソール・イベント WS、ファイル、Mod/データパック、UPnP/トンネル、Passkeys/SSO | 一般利用者 |
| 4 | [import-and-backup.md](import-and-backup.md) | 4 種のサーバーインポート、バックアッププロファイル、10 保存先、復元 | 利用者・運用担当者 |
| 5 | [automation-and-monitoring.md](automation-and-monitoring.md) | オートメーション、Dry-run 予測、メトリクス、アラート、Discord/SMTP | 利用者・運用担当者 |
| 6 | [deployment.md](deployment.md) | Ubuntu systemd・Windows・Docker・Termux の展開/停止/解除、Nginx/Caddy | 運用・構築担当者 |
| 7 | [operations.md](operations.md) | 起動・停止制御、ログ API 8 種、7 ディレクトリ、SFTP、DB保守、鍵更新 | 運用担当者 |
| 8 | [updating-and-rollback.md](updating-and-rollback.md) | 環境別アップデート手順、UI/CLI ロールバック、SSOT、`.sha256`/SBOM | 運用・リリース担当者 |
| 9 | [troubleshooting-and-faq.md](troubleshooting-and-faq.md) | ヘルスゲート、ポート競合、WS ポーリング、Java、Windows/Termux FAQ | 利用者・運用担当者 |
| 10 | [architecture.md](architecture.md) | 全体構成、バックグラウンドタスク、スーパーバイザー、52 ルーター / 43 画面 | 開発者・AI エージェント |
| 11 | [development.md](development.md) | 開発環境、デバッグ、EN/JA コメント規約、i18n ルール、デザイン連携、`.env` の設定の追加手順 | 開発者・貢献者 |
| 12 | [api-and-websocket.md](api-and-websocket.md) | 52 ルーター（60 マウント）、Cookie/CSRF/再認証/SSO/Passkeys、WS 仕様 | 開発者 |
| 13 | [database.md](database.md) | SQLite WAL/`foreign_keys=ON`、全 48 ORM モデル一覧、起動時マイグレーション | 開発者 |
| 14 | [configuration.md](configuration.md) | `.env` / `Settings` 全項目、評価優先順位、`check_config.py` | 構築・運用・開発者 |
| 15 | [security-model.md](security-model.md) | 脅威モデル、RBAC/スコープ/委任、MFA、SSRF/ZipSlip/JVM/SFTP 防御 | 運用・監査・開発者 |
| 16 | [testing-and-licensing.md](testing-and-licensing.md) | pytest、Vitest、Playwright、静的監査 7 種、SPDX、`NOTICE`、SBOM | 開発者・QA 担当者 |
| 17 | [glossary.md](glossary.md) | 日英統制用語集および非翻訳技術識別子一覧 | 翻訳・AI・開発者 |
| 18 | [release-guide.md](release-guide.md) | バージョン確定から GitHub Releases 公開・アセット・リリースノート作成までの統合手順書 | リリース担当者・メンテナ |
| 19 | [admin-recovery.md](admin-recovery.md) | ホスト認証型・管理者緊急回復 CLI、複数インスタンス誤操作防止および起動時トリガー手順 | 運用・保守担当者 |
| 20 | [uninstalling.md](uninstalling.md) | OS・導入媒体別のサービス解除、データ退避、および完全削除手順 | 利用者・運用担当者 |

---

## 3. 日英バイリンガル文書対応表

| 英語版ファイル | 日本語版ファイル | 対象読者 | 更新責任・更新契機 | 同期状態 | 最終確認日 |
|---|---|---|---|---|---|
| [`README.md`](../../README.md) | [`README.ja.md`](../../README.ja.md) | 全訪問者 | メンテナ / リリース・機能更新時 | 同期済み | 2026-12-29 |
| [`AGENTS.md`](../../AGENTS.md) | [`AGENTS.ja.md`](../../AGENTS.ja.md) | AI エージェント・開発者 | メンテナ / ルール・構成変更時 | 同期済み | 2026-12-29 |
| [`backend/AGENTS.md`](../../backend/AGENTS.md) | [`backend/AGENTS.ja.md`](../../backend/AGENTS.ja.md) | バックエンド担当者 | メンテナ / BE 規約変更時 | 同期済み | 2026-12-29 |
| [`frontend/AGENTS.md`](../../frontend/AGENTS.md) | [`frontend/AGENTS.ja.md`](../../frontend/AGENTS.ja.md) | フロントエンド担当者 | メンテナ / FE 規約変更時 | 同期済み | 2026-12-24 |
| [`DESIGN.md`](../../DESIGN.md) | [`DESIGN.ja.md`](../../DESIGN.ja.md) | UI 担当者・開発者 | UI 担当者 / `globals.css` 変更時 | 同期済み | 2026-12-28 |
| [`frontend/public/images/cast/LICENSE.md`](../../frontend/public/images/cast/LICENSE.md) | [`frontend/public/images/cast/LICENSE.ja.md`](../../frontend/public/images/cast/LICENSE.ja.md) | SectorTail を再配布する人 | メンテナ / 画像・利用条件の変更時 | 同期済み | 2026-12-25 |
| [`CONTRIBUTING.md`](../../CONTRIBUTING.md) | [`CONTRIBUTING.ja.md`](../../CONTRIBUTING.ja.md) | 外部貢献者 | メンテナ / 貢献ポリシー変更時 | 同期済み | 2026-12-28 |
| [`SECURITY.md`](../../SECURITY.md) | [`SECURITY.ja.md`](../../SECURITY.ja.md) | セキュリティ報告者 | メンテナ / 開示方針変更時 | 同期済み | 2026-11-28 |
| [`CODE_OF_CONDUCT.md`](../../CODE_OF_CONDUCT.md) | [`CODE_OF_CONDUCT.ja.md`](../../CODE_OF_CONDUCT.ja.md) | コミュニティ全般 | メンテナ / 行動規範改訂時 | 同期済み | 2026-11-28 |
| [`CHANGELOG.md`](../../CHANGELOG.md) | [`CHANGELOG.ja.md`](../../CHANGELOG.ja.md) | 利用者・運用者 | リリース担当者 / 各リリース時 | 同期済み | 2026-12-29 |
| [`docs/en/index.md`](../en/index.md) | [`docs/ja/index.md`](index.md) | 全読者 | 文書管理者 / 構成追加・変更時 | 同期済み | 2026-12-29 |
| [`docs/en/getting-started.md`](../en/getting-started.md) | [`docs/ja/getting-started.md`](getting-started.md) | 利用者・構築担当者 | 構築担当者 / 導入手順変更時 | 同期済み | 2026-12-23 |
| [`docs/en/user-guide.md`](../en/user-guide.md) | [`docs/ja/user-guide.md`](user-guide.md) | 一般利用者 | 機能担当者 / 機能・UI 変更時 | 同期済み | 2026-12-29 |
| [`docs/en/import-and-backup.md`](../en/import-and-backup.md) | [`docs/ja/import-and-backup.md`](import-and-backup.md) | 利用者・運用担当者 | 保存先担当者 / バックアップ変更時 | 同期済み | 2026-12-29 |
| [`docs/en/automation-and-monitoring.md`](../en/automation-and-monitoring.md) | [`docs/ja/automation-and-monitoring.md`](automation-and-monitoring.md) | 利用者・運用担当者 | 自動化担当者 / 監視機能変更時 | 同期済み | 2026-12-29 |
| [`docs/en/deployment.md`](../en/deployment.md) | [`docs/ja/deployment.md`](deployment.md) | 運用・構築担当者 | インフラ担当者 / 構成変更時 | 同期済み | 2026-12-15 |
| [`docs/en/operations.md`](../en/operations.md) | [`docs/ja/operations.md`](operations.md) | 運用担当者 | 運用担当者 / ログ・SFTP 変更時 | 同期済み | 2026-12-28 |
| [`docs/en/updating-and-rollback.md`](../en/updating-and-rollback.md) | [`docs/ja/updating-and-rollback.md`](updating-and-rollback.md) | 運用・リリース担当者 | 更新担当者 / SSOT・ZIP 変更時 | 同期済み | 2026-12-29 |
| [`docs/en/uninstalling.md`](../en/uninstalling.md) | [`docs/ja/uninstalling.md`](uninstalling.md) | 利用者・運用担当者 | 運用担当者 / アンインストール・撤去手順 | 同期済み | 2026-12-23 |
| [`docs/en/release-guide.md`](../en/release-guide.md) | [`docs/ja/release-guide.md`](release-guide.md) | リリース担当者・メンテナ | リリース担当者 / GitHub Releases 手順書 | 同期済み | 2026-12-29 |
| [`docs/en/troubleshooting-and-faq.md`](../en/troubleshooting-and-faq.md) | [`docs/ja/troubleshooting-and-faq.md`](troubleshooting-and-faq.md) | 利用者・運用担当者 | サポート担当者 / FAQ 追加時 | 同期済み | 2026-12-29 |
| [`docs/en/architecture.md`](../en/architecture.md) | [`docs/ja/architecture.md`](architecture.md) | 開発者・AI | アーキテクト / 構造変更時 | 同期済み | 2026-12-29 |
| [`docs/en/development.md`](../en/development.md) | [`docs/ja/development.md`](development.md) | 開発者・AI | 開発担当者 / ツール・i18n 変更時 | 同期済み | 2026-12-28 |
| [`docs/en/api-and-websocket.md`](../en/api-and-websocket.md) | [`docs/ja/api-and-websocket.md`](api-and-websocket.md) | 開発者 | API 担当者 / ルーター変更時 | 同期済み | 2026-12-29 |
| [`docs/en/database.md`](../en/database.md) | [`docs/ja/database.md`](database.md) | 開発者 | DB 担当者 / モデル追加・移行時 | 同期済み | 2026-12-29 |
| [`docs/en/configuration.md`](../en/configuration.md) | [`docs/ja/configuration.md`](configuration.md) | 構築・運用・開発者 | 設定担当者 / `.env` 項目追加時 | 同期済み | 2026-12-29 |
| [`docs/en/security-model.md`](../en/security-model.md) | [`docs/ja/security-model.md`](security-model.md) | 運用・監査担当者 | セキュリティ担当者 / 防御変更時 | 同期済み | 2026-12-29 |
| [`docs/en/admin-recovery.md`](../en/admin-recovery.md) | [`docs/ja/admin-recovery.md`](admin-recovery.md) | 運用・保守担当者 | 認証メンテナ / CLI・トリガー変更時 | 同期済み | 2026-12-25 |
| [`docs/en/testing-and-licensing.md`](../en/testing-and-licensing.md) | [`docs/ja/testing-and-licensing.md`](testing-and-licensing.md) | 開発者・QA | QA・法務担当者 / テスト・ライセンス時 | 同期済み | 2026-12-28 |
| [`docs/en/glossary.md`](../en/glossary.md) | [`docs/ja/glossary.md`](glossary.md) | 翻訳・AI・開発者 | 文書管理者 / 用語追加時 | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.1/IMPLEMENTATION_PLAN.md`](../release/v0.0.1/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.1/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.1`) | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/TEST_PLAN.md`](../release/v0.0.1/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.1/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.1`) | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/DOCUMENTATION_PLAN.md`](../release/v0.0.1/DOCUMENTATION_PLAN.md) | [`DOCUMENTATION_PLAN.ja.md`](../release/v0.0.1/DOCUMENTATION_PLAN.ja.md) | テクニカルライター | リリース記録 (`v0.0.1`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md`](../release/v0.0.1/README_IMPROVEMENT_PLAN.md) | [`README_IMPROVEMENT_PLAN.ja.md`](../release/v0.0.1/README_IMPROVEMENT_PLAN.ja.md) | メンテナ | リリース記録 (`v0.0.1`) | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/RELEASE_CHECKLIST.md`](../release/v0.0.1/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.1/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/RISK_REGISTER.md`](../release/v0.0.1/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.1/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/AUDIT_EVIDENCE.md`](../release/v0.0.1/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.1/AUDIT_EVIDENCE.ja.md) | 監査担当者 | ベースライン監査記録 | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.md`](../release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.md) | [`DOCUMENTATION_FINAL_AUDIT.ja.md`](../release/v0.0.1/DOCUMENTATION_FINAL_AUDIT.ja.md) | メンテナ・監査担当 | 最終コード照合監査報告 | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/README_IMPROVEMENT_REPORT.md`](../release/v0.0.1/README_IMPROVEMENT_REPORT.md) | [`README_IMPROVEMENT_REPORT.ja.md`](../release/v0.0.1/README_IMPROVEMENT_REPORT.ja.md) | メンテナ | README 改善完了報告 | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.1/FINAL_DOCUMENTATION_INDEX.md`](../release/v0.0.1/FINAL_DOCUMENTATION_INDEX.md) | [`FINAL_DOCUMENTATION_INDEX.ja.md`](../release/v0.0.1/FINAL_DOCUMENTATION_INDEX.ja.md) | 全読者・AI | 文書索引の記録 (`v0.0.1`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.1/FINAL_RELEASE_AUDIT.md`](../release/v0.0.1/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.1/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.1`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.1/FINAL_CLEANUP_REPORT.md`](../release/v0.0.1/FINAL_CLEANUP_REPORT.md) | [`FINAL_CLEANUP_REPORT.ja.md`](../release/v0.0.1/FINAL_CLEANUP_REPORT.ja.md) | メンテナ・監査担当 | 最終作業ファイル整理報告 (`v0.0.1`) | 同期済み | 2026-11-28 |
| [`docs/release/v0.0.2/IMPLEMENTATION_PLAN.md`](../release/v0.0.2/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.2/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.2`) | 同期済み | 2026-12-10 |
| [`docs/release/v0.0.2/TEST_PLAN.md`](../release/v0.0.2/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.2/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.2`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.2/RELEASE_CHECKLIST.md`](../release/v0.0.2/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.2/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.2`) | 同期済み | 2026-12-10 |
| [`docs/release/v0.0.2/RISK_REGISTER.md`](../release/v0.0.2/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.2/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.2`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.2/AUDIT_EVIDENCE.md`](../release/v0.0.2/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.2/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.2`) | 同期済み | 2026-12-10 |
| [`docs/release/v0.0.2/FINAL_RELEASE_AUDIT.md`](../release/v0.0.2/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.2/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.2`) | 同期済み | 2026-12-10 |
| [`docs/release/v0.0.3/IMPLEMENTATION_PLAN.md`](../release/v0.0.3/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.3/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.3/TEST_PLAN.md`](../release/v0.0.3/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.3/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.3/RELEASE_CHECKLIST.md`](../release/v0.0.3/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.3/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.3/RISK_REGISTER.md`](../release/v0.0.3/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.3/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.3/AUDIT_EVIDENCE.md`](../release/v0.0.3/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.3/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.3/FINAL_RELEASE_AUDIT.md`](../release/v0.0.3/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.3/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.3`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.4/IMPLEMENTATION_PLAN.md`](../release/v0.0.4/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.4/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.4`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.4/TEST_PLAN.md`](../release/v0.0.4/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.4/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.4`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.4/RELEASE_CHECKLIST.md`](../release/v0.0.4/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.4/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.4`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.4/RISK_REGISTER.md`](../release/v0.0.4/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.4/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.4`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.4/AUDIT_EVIDENCE.md`](../release/v0.0.4/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.4/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.4`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.4/FINAL_RELEASE_AUDIT.md`](../release/v0.0.4/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.4/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.4`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.5/IMPLEMENTATION_PLAN.md`](../release/v0.0.5/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.5/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.5`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.5/TEST_PLAN.md`](../release/v0.0.5/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.5/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.5`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.5/RELEASE_CHECKLIST.md`](../release/v0.0.5/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.5/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.5`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.5/RISK_REGISTER.md`](../release/v0.0.5/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.5/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.5`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.5/AUDIT_EVIDENCE.md`](../release/v0.0.5/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.5/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.5`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.5/FINAL_RELEASE_AUDIT.md`](../release/v0.0.5/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.5/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.5`) | 同期済み | 2026-12-15 |
| [`docs/release/v0.0.6/IMPLEMENTATION_PLAN.md`](../release/v0.0.6/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.6/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.6/TEST_PLAN.md`](../release/v0.0.6/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.6/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.6/RELEASE_CHECKLIST.md`](../release/v0.0.6/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.6/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.6/RISK_REGISTER.md`](../release/v0.0.6/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.6/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.6/AUDIT_EVIDENCE.md`](../release/v0.0.6/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.6/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.6/FINAL_RELEASE_AUDIT.md`](../release/v0.0.6/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.6/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.6`) | 同期済み | 2026-12-16 |
| [`docs/release/v0.0.7/IMPLEMENTATION_PLAN.md`](../release/v0.0.7/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.7/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.7/TEST_PLAN.md`](../release/v0.0.7/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.7/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.7/RELEASE_CHECKLIST.md`](../release/v0.0.7/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.7/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.7/RISK_REGISTER.md`](../release/v0.0.7/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.7/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.7/AUDIT_EVIDENCE.md`](../release/v0.0.7/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.7/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.7/FINAL_RELEASE_AUDIT.md`](../release/v0.0.7/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.7/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.7`) | 同期済み | 2026-12-21 |
| [`docs/release/v0.0.8/IMPLEMENTATION_PLAN.md`](../release/v0.0.8/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.8/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.8`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.8/TEST_PLAN.md`](../release/v0.0.8/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.8/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.8`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.8/RELEASE_CHECKLIST.md`](../release/v0.0.8/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.8/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.8`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.8/RISK_REGISTER.md`](../release/v0.0.8/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.8/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.8`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.8/AUDIT_EVIDENCE.md`](../release/v0.0.8/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.8/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.8`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.8/FINAL_RELEASE_AUDIT.md`](../release/v0.0.8/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.8/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.8`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/IMPLEMENTATION_PLAN.md`](../release/v0.0.9/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.9/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/TEST_PLAN.md`](../release/v0.0.9/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.9/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/RELEASE_CHECKLIST.md`](../release/v0.0.9/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.9/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/RISK_REGISTER.md`](../release/v0.0.9/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.9/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/AUDIT_EVIDENCE.md`](../release/v0.0.9/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.9/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.9/FINAL_RELEASE_AUDIT.md`](../release/v0.0.9/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.9/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.9`) | 同期済み | 2026-12-22 |
| [`docs/release/v0.0.10/IMPLEMENTATION_PLAN.md`](../release/v0.0.10/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.10/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.10/TEST_PLAN.md`](../release/v0.0.10/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.10/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.10/RELEASE_CHECKLIST.md`](../release/v0.0.10/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.10/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.10/RISK_REGISTER.md`](../release/v0.0.10/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.10/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.10/AUDIT_EVIDENCE.md`](../release/v0.0.10/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.10/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.10/FINAL_RELEASE_AUDIT.md`](../release/v0.0.10/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.10/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.10`) | 同期済み | 2026-12-23 |
| [`docs/release/v0.0.11/IMPLEMENTATION_PLAN.md`](../release/v0.0.11/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.11/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.11/TEST_PLAN.md`](../release/v0.0.11/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.11/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.11/RELEASE_CHECKLIST.md`](../release/v0.0.11/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.11/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.11/RISK_REGISTER.md`](../release/v0.0.11/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.11/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.11/AUDIT_EVIDENCE.md`](../release/v0.0.11/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.11/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.11/FINAL_RELEASE_AUDIT.md`](../release/v0.0.11/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.11/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.11`) | 同期済み | 2026-12-24 |
| [`docs/release/v0.0.12/IMPLEMENTATION_PLAN.md`](../release/v0.0.12/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.12/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.12/TEST_PLAN.md`](../release/v0.0.12/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.12/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.12/RELEASE_CHECKLIST.md`](../release/v0.0.12/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.12/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.12/RISK_REGISTER.md`](../release/v0.0.12/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.12/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.12/AUDIT_EVIDENCE.md`](../release/v0.0.12/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.12/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.12/FINAL_RELEASE_AUDIT.md`](../release/v0.0.12/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.12/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.12`) | 同期済み | 2026-12-25 |
| [`docs/release/v0.0.13/IMPLEMENTATION_PLAN.md`](../release/v0.0.13/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.13/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.13/TEST_PLAN.md`](../release/v0.0.13/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.13/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.13/RELEASE_CHECKLIST.md`](../release/v0.0.13/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.13/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.13/RISK_REGISTER.md`](../release/v0.0.13/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.13/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.13/AUDIT_EVIDENCE.md`](../release/v0.0.13/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.13/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.13/FINAL_RELEASE_AUDIT.md`](../release/v0.0.13/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.13/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.13`) | 同期済み | 2026-12-26 |
| [`docs/release/v0.0.14/IMPLEMENTATION_PLAN.md`](../release/v0.0.14/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.14/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.14/TEST_PLAN.md`](../release/v0.0.14/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.14/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.14/RELEASE_CHECKLIST.md`](../release/v0.0.14/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.14/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.14/RISK_REGISTER.md`](../release/v0.0.14/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.14/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.14/AUDIT_EVIDENCE.md`](../release/v0.0.14/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.14/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.14/FINAL_RELEASE_AUDIT.md`](../release/v0.0.14/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.14/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.14`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/IMPLEMENTATION_PLAN.md`](../release/v0.0.15/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.15/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/TEST_PLAN.md`](../release/v0.0.15/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.15/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/RELEASE_CHECKLIST.md`](../release/v0.0.15/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.15/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/RISK_REGISTER.md`](../release/v0.0.15/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.15/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/AUDIT_EVIDENCE.md`](../release/v0.0.15/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.15/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.15/FINAL_RELEASE_AUDIT.md`](../release/v0.0.15/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.15/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.15`) | 同期済み | 2026-12-28 |
| [`docs/release/v0.0.16/IMPLEMENTATION_PLAN.md`](../release/v0.0.16/IMPLEMENTATION_PLAN.md) | [`IMPLEMENTATION_PLAN.ja.md`](../release/v0.0.16/IMPLEMENTATION_PLAN.ja.md) | リリース担当者 | リリース記録 (`v0.0.16`) | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.16/TEST_PLAN.md`](../release/v0.0.16/TEST_PLAN.md) | [`TEST_PLAN.ja.md`](../release/v0.0.16/TEST_PLAN.ja.md) | QA 担当者 | リリース記録 (`v0.0.16`) | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.16/RELEASE_CHECKLIST.md`](../release/v0.0.16/RELEASE_CHECKLIST.md) | [`RELEASE_CHECKLIST.ja.md`](../release/v0.0.16/RELEASE_CHECKLIST.ja.md) | リリース担当者 | リリース最終判定 (`v0.0.16`) | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.16/RISK_REGISTER.md`](../release/v0.0.16/RISK_REGISTER.md) | [`RISK_REGISTER.ja.md`](../release/v0.0.16/RISK_REGISTER.ja.md) | メンテナ・セキュリティ | リスク管理記録 (`v0.0.16`) | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.16/AUDIT_EVIDENCE.md`](../release/v0.0.16/AUDIT_EVIDENCE.md) | [`AUDIT_EVIDENCE.ja.md`](../release/v0.0.16/AUDIT_EVIDENCE.ja.md) | 監査担当者 | 監査証跡記録 (`v0.0.16`) | 同期済み | 2026-12-29 |
| [`docs/release/v0.0.16/FINAL_RELEASE_AUDIT.md`](../release/v0.0.16/FINAL_RELEASE_AUDIT.md) | [`FINAL_RELEASE_AUDIT.ja.md`](../release/v0.0.16/FINAL_RELEASE_AUDIT.ja.md) | メンテナ・監査担当 | 最終リリース可否監査報告 (`v0.0.16`) | 同期済み | 2026-12-29 |

---

## 4. バイリンガル同期ルールと自動検査

対訳管理下の文書を編集する場合は、日英双方の構造と内容を同一変更内で一致させる必要があります（`scripts/check_docs_sync.py`）:
- 本文先頭 25 行以内に対訳側ファイルへの直接リンクを備えること。
- 1 ファイルあたりの `H1`（`# `）数を 1 つとし、`H2`（`## `）見出し数とコードブロック数（```` ``` ````）を日英で一致させること。
- すべての正式ドキュメントで、インラインコードやコードブロック外に存在しない相対リンクを含めないこと。
- PR CI では `--check-git-diff` により片側言語のみの更新を自動検出してブロックします。

```bash
python3 scripts/check_docs_sync.py --strict --require-full-tree
```
