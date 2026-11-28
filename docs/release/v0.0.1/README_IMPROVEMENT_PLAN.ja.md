# SectorTail v0.0.1 README 改善・総合ナビゲーション設計書

**Language / 言語**: [English](README_IMPROVEMENT_PLAN.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **Phase 0 基準計画スナップショット（`2026-11-25` 作成）**: 本ファイルは Phase 7〜8 および最終仕上げ前の初期設計案です。廃止済み旧ファイルへのリンクはリンク切れ防止のためインラインコード表記（`...`）へ変換しています。最終的な `README.{md,ja.md}` 改善内容は [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) をご参照ください。

---

## 1. 現行 `README.md` の監査結果と課題 (`HEAD 636241d`)

現行 [`README.md`](../../../README.md)（207 行）を精査した結果、Phase 7 で解消すべき以下の問題が確認されている：

1. **日本語のみの構成**: 初回訪問の海外ユーザー向け英語版 `README.md` と言語切替（`README.ja.md`）が存在しない。
2. **存在しないスクリプトの案内 (`README.md:82`)**: 実在しない `scripts/reencrypt_oauth_secrets.py` の利用を案内している。
3. **機能一覧の大幅な欠落 (`README.md:13`)**: 全 16 種サーバーのうち 6 種のみ記載（`Purpur`, `Folia`, `Velocity`, `BungeeCord`, `WaterdogPE`, `ViaProxy`, `Geyser Standalone`, `BedrockConnect`, `MCXboxBroadcast`, `Youer` が未記載）、Mod/Plugin カタログ・インポート・システム更新/ロールバック・アラート/インシデント・PDF レポート・3D アイテム描画が欠落。
4. **実装と食い違う運用記述**: `start-ubuntu-prod.sh` / `start-termux-prod.sh` の挙動説明が古い（`README.md:56` vs [`scripts/startup_supervisor.py`](../../../scripts/startup_supervisor.py)）、[`design-lint.yml`](../../../.github/workflows/design-lint.yml) を警告扱いと誤記（`README.md:196`）、`.env` 変数名 `HOST` 誤記（正 `APP_HOST`、`README.md:46`）、Node 要件と `setup-*` の不整合。
5. **ドキュメント導線不足 (`README.md:111-115`)**: 当時の `docs/CONFIGURATION.md`・`docs/releasing.md`・`docs/commenting.md` すら未リンクであり、読者別の案内表がない。
6. **視覚表現・免責表記の不足**: ロゴバナー・システム構成図・実アプリ画面スクリーンショット・Mojang 非公式免責・第三者商標表記がない。

---

## 2. 新 `README.md` (EN) / `README.ja.md` (JA) 構成設計

両ファイルは同一の章構成・確認済み事実のみを使用し、GitHub 上で安全に表示可能な GFM・Mermaid・標準 HTML（`<p align="center">`, `<img>` 等）のみで記述する（JavaScript や独自 CSS は使用禁止）。

### セクション別設計

1. **ヒーローヘッダー**:
   - 中央配置の公式ロゴ [`frontend/public/images/logo.svg`](../../../frontend/public/images/logo.svg)（正規自社アセット；削除予定の `/images/README.md` にはリンクしない）。
   - Minecraft Java / Bedrock 対応セルフホスト型 Web 管理パネルの概要キャッチコピー。
   - 言語切替リンク：`English | 日本語`（`README.md` ↔ `README.ja.md`）。
   - 事実確認済みバッジのみ掲載（License `GPL-3.0-or-later`, Version `v0.0.1`, Python `3.11+`, Node.js `20.9+`, Next.js `16`, FastAPI, Docker Ready。架空の数値や未整備 CI バッジは貼らない）。
2. **実画面スクリーンショット**:
   - Phase 8 にて隔離されたクリーン環境の本番ビルドから実際に撮影した画像（`docs/assets/screenshots/*.png`）を掲載：ダッシュボード（ライト/ダーク）、コンソール、スケジューラ／バックアップ、アナリティクス／アラート。
   - モックアップや架空画面は一切使用しない（Phase 8 完了までリンク未作成とする）。
3. **システム構成図・データフロー（GitHub 標準 Mermaid）**:
   - 括弧を含むラベルは二重引用符で囲み、HTML タグを使用しない：

```mermaid
flowchart LR
    User["Browser / PWA"] -->|"HTTP & Same-Origin /api Proxy (HttpOnly Cookie + CSRF)"| Next["Next.js Frontend (Port 3000)"]
    User -->|"WS Single-Use Ticket (via Proxy or Port 11443)"| API["FastAPI Backend (Port 11443)"]
    Next -->|"Proxy /api/*"| API
    API --> DB["SQLite WAL (37 Models)"]
    API --> MC["Minecraft Java & Bedrock Processes (16 Types)"]
    API --> SFTP["Embedded SFTP (Optional / Default OFF)"]
    API --> Backup["10 Storage Targets (Local, S3, GDrive, OneDrive, Dropbox, FTP/FTPS, SFTP, SMB, WebDAV)"]
```

4. **主な実装機能一覧と既知の制約**:
   - 6 カテゴリ全 **16 種サーバー**、コンソール（WS＋HTTP ポーリング降格）、ファイル管理＆サーバー間転送、プレイヤー＆インベントリ、**10 種バックアップ保存先**＆AEAD 暗号化・プレビュー復元、**4 種インポート**、スケジューラ＆ドライラン、メトリクス・異常検知・PDF レポート・Discord/SMTP/Webhook、RBAC・MFA・再認証・監査ログ、Java 管理、`.sha256` 検証更新・ロールバック、Docker 対応を網羅。
   - 未実装機能（`Passkeys/WebAuthn`、`ユーザー OAuth SSO ログイン`、`UPnP/トンネル`、`Hangar/SpigotMC`、`Datapacks`、コンソール以外の WebSocket）は「Known Limitations / 既知の制約」に正直に明記。
5. **対応環境比較表**:

| 環境 | サポート区分 | セットアップ手段 | 本番起動方法 | 主な制約・補足 |
|---|---|---|---|---|
| **Ubuntu 22.04 / 24.04** | **公式対応** | `setup-ubuntu.sh` | `start-ubuntu-prod.sh` (`--install-systemd`) | systemd ユニット同梱、`p7zip-full`・CPU/RAM 監視対応 |
| **Windows 10 / 11** | **公式対応** | `setup-windows.ps1` | `start-windows-prod.bat` | PowerShell / Batch 対応、Win32 Job CPU 制限対応 |
| **Docker / Compose** | **公式対応 (v0.0.1 新設)** | `docker compose up -d` | 非 root コンテナ＋`tini` スーパーバイザ | 永続ボリュームマウント；更新はコンテナイメージ再取得（画面内 ZIP 更新停止） |
| **Android Termux** | **Experimental（実験的）** | `setup-termux.sh` | `start-termux-prod.sh` | Bedrock・Adoptium 自動取得非対応、`openjdk`/`7z` 利用、Android SELinux によりプロセス別 CPU 計測に制限 |

6. **クイックスタート**:
   - Docker Compose 最短導入（`cp .env.example .env` → `SECRET_KEY` 設定 → `docker compose up -d`）と OS 別 `setup-*` → `start-*-prod` 手順。
   - ポート要件（`3000` Web+API プロキシ、任意 `11443` WS 直結、任意 `2222` 内蔵 SFTP 既定 OFF）。
   - Phase 2 のランダム初期パスワード生成（`data/initial_admin_password.txt` `0600`＋起動ログ）と初回ログイン時のパスワード変更必須仕様を明記。
7. **対象者別ドキュメント案内表（6 対象者すべてを網羅）**:

| 対象者 | 推奨閲覧ルート (`docs/en/...` / `docs/ja/...`) |
|---|---|
| **利用者** | `getting-started.md` → `user-guide.md` → `import-and-backup.md` → `automation-and-monitoring.md` → `troubleshooting-and-faq.md` |
| **インストール・セットアップ担当者** | `getting-started.md` → `configuration.md` → `deployment.md` |
| **運用・保守担当者** | `deployment.md` → `operations.md` → `updating-and-rollback.md` → `security-model.md` → `troubleshooting-and-faq.md` |
| **開発者** | `architecture.md` → `development.md` → `api-and-websocket.md` → `database.md` → `DESIGN.ja.md` → `testing-and-licensing.md` |
| **AI エージェント** | `AGENTS.md` / `AGENTS.ja.md` → `backend/AGENTS.ja.md` / `frontend/AGENTS.ja.md` → `docs/ja/index.md` |
| **コントリビューター・リリース担当者** | `CONTRIBUTING.ja.md` → `CODE_OF_CONDUCT.ja.md` → `updating-and-rollback.md` → `docs/release/v0.0.1/RELEASE_CHECKLIST.ja.md` → `CHANGELOG.ja.md` |

8. **FAQ・トラブルシューティング抜粋**:
   - ポート `3000` アクセス時にコンソールがポーリング動作になる原因（リバースプロキシの WS Upgrade 設定案内）。
   - 初期パスワードの確認先（`data/initial_admin_password.txt`／起動ログ）。
   - `BACKUP_DIR` 外へのローカル保存先追加方法（`.env` の `BACKUP_ALLOWED_LOCAL_ROOTS`）。
9. **ライセンス・貢献方法・セキュリティ報告先・法務免責**:
   - **GPL-3.0-or-later**（[`LICENSE`](../../../LICENSE)）、OSS 帰属表記（`NOTICE`、[`data/license/`](../../../data/license)）、貢献規約（`CONTRIBUTING.{md,ja.md}`）、脆弱性報告（`SECURITY.{md,ja.md}`）。
   - **必須 Mojang 非公式免責表記**:
     `NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.`
   - 第三者商標の帰属表示（Paper, Purpur, Folia, Fabric, Forge, NeoForge, Velocity, BungeeCord, WaterdogPE, ViaProxy, Geyser, Discord 等）。

---

## 3. スクリーンショットおよび匿名公開確認ルール

1. **実在アセット原則**: Phase 8 で本番ビルドから実画面を撮影するまでは、存在しないスクリーンショットパスや画像を一切埋め込まない。
2. **配布 ZIP の肥大化防止**: `docs/assets/screenshots/` は Git リポジトリ上で `README` 用に管理しつつ、自己更新用 `update_archive.py` / `release.yml` ホワイトリストでは除外してランタイム配布 ZIP を軽量に保つ。
3. **匿名閲覧テスト**: `main` 公開後、未ログイン・シークレットウィンドウから GitHub リポジトリ上の `README.md` / `README.ja.md` を開き、ロゴ・スクリーンショット・Mermaid 図・全リンクが正しく描画されることを確認する。
