# SectorTail v0.0.8 リリースリスク管理表

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.8 リリースエンジニアリング文書群**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク管理表](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリクス

| リスク ID | カテゴリ | 重要度 | 発生可能性 | 軽減策・統制手段 | ステータス |
|---|---|---|---|---|---|
| **R-08-01** | アップグレード境界 (`v0.0.1`〜`v0.0.7` → `v0.0.8`) | **High** | High（`v0.0.7` から Web UI 直接更新した場合） | `CHANGELOG.{md,ja.md}`・`docs/{en,ja}/updating-and-rollback.md`・`troubleshooting-and-faq.md`・リリースノートへ初回 CLI／インストーラ／Docker 更新手順を明記 | 文書化・復旧手順整備済み |
| **R-08-02** | アーカイブ／同期でのルート除外再発 | **High** | Low | ルートアンカー `PROTECTED_REL_PREFIXES`・`EXCLUDED_BACKEND_TOP_DIRS`・`REQUIRED_FRONTEND_ROUTE_FILES` / `REQUIRED_BUILT_APP_ROUTES` 検証、`release.yml` の ZIP 展開 `next build`、Playwright 遷移／リロード E2E | 低減済み（`test_system_update.py`, `release.yml`, `smoke.spec.ts`） |
| **R-08-03** | コマンドパレット／ナビのリンク切れ | **Low** | Low | `SERVER_SUBROUTES` を `/backup` および `/analytics?server=<id>`（`menu.metrics.read` 制御）へ修正し、`NAV_ITEMS`・`ADMIN_NAV_GROUPS`・`SERVER_SUBROUTES` の実在 `page.tsx` 照合テストを追加 | 低減済み（`CommandPaletteRoutes.test.tsx`） |
| **R-08-04** | 未検証環境・CI 境界 | **Medium** | Unknown | Windows CI マトリクス、Android Termux 実機、Docker イメージフルビルド（ローカル `DOCKER_DAEMON=DOWN`）、およびタグ `v0.0.8` に対する `release.yml` 実行は CI／実機で検証予定 | 文書化・CI 待ち `[Unverified]` |

---

## 2. 詳細リスク分析とロールバック保護

### R-08-01: `v0.0.1`〜`v0.0.7` からの初回 CLI／インストーラ／Docker 更新要件
- **リスク**: 稼働中の `v0.0.7` 以前のバックエンドは旧 `EXCLUDED_DIR_NAMES` を保持しているため、`SectorTail-v0.0.8.zip` を Web UI `/admin/update` で適用しても旧アップデータが `frontend/src/app/servers/**`・`frontend/src/app/admin/logs/page.tsx`・`frontend/src/components/logs/*.tsx` を再び削除してしまいます。
- **軽減策**: `CHANGELOG`・リリースノート・`updating-and-rollback.md`・`troubleshooting-and-faq.md` にて、初回のみ CLI／インストーラ／Docker（`sudo bash install-ubuntu-service.sh`、`git pull --ff-only && bash setup-ubuntu.sh`、`setup-windows.ps1`、`setup-termux.sh`、または `docker compose up -d --build`）で更新する手順を明記しました。いずれも `servers/`・`backups/`・`data/`・`.env` を破壊しません。

### R-08-02・R-08-03: ルート整合性とロールバック安全性
- **リスク**: 将来の除外リスト・`.dockerignore`・ナビ定義の編集により、ページが静かに除外されたり存在しない URL を参照する恐れがあります。
- **軽減策**: `update_service.py` がビルド前後で必須ルートを検査し欠落時は自動ロールバックを発動、`release.yml` が展開済み配布 ZIP 単体から `next build` を実行し `.next/app-path-routes-manifest.json` を全件照合、`CommandPaletteRoutes.test.tsx` が全ナビ項目の実在 `page.tsx` 一致を自動検証します。

### R-08-04: 未検証実行環境とロールバック手順
- **ロールバック計画**: `.github/workflows/release.yml` は SHA-256 検証済みの `SectorTail-v0.0.8.zip`・`.sha256`・`SHA256SUMS.txt` を公開します。`v0.0.8` 到達後は `/admin/update` スナップショット復元または `bash rollback.sh`（Windows は `rollback.bat`）で安全に切り戻せ、Docker 環境は前タグでの `docker compose up -d --build` により復旧可能です。
