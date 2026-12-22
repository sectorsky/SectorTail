# SectorTail v0.0.9 リリースリスク登録簿

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.9 リリース文書スイート**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡](AUDIT_EVIDENCE.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md)

---

## 1. リスクサマリーマトリックス

| リスク ID | カテゴリ | 重要度 | 発生可能性 | 緩和策 / 統制 | ステータス |
|---|---|---|---|---|---|
| **R-09-01** | 上流未修正 `Pillow 13.0.0` `CVE-2026-137940` | **低**（本製品内） | 低 | 上流修正版未公開（`fix_versions: []`）。`PIL.ImageMath` mode-`I` TIFF 除算/剰余不具合であり SectorTail では未使用。修正版公開後に削除する注記付きで `ci.yml` に暫定除外設定済み | 緩和済み・追跡中 |
| **R-09-02** | `devDependencies` 変更（`jsdom` → `happy-dom`）に伴うオフライン更新 | **中** | 中（閉域網） | オンライン `/admin/update` は自動で `npm ci --include=dev` を実行。閉域網向けには事前 npm キャッシュ準備を案内し、失敗時は自動スナップショット復元 | 案内・自動復元により緩和 |
| **R-09-03** | 旧版 `v0.0.1`〜`v0.0.7` からの Web UI 直接更新 | **高** | 高（`<=v0.0.7` 直接実行時） | `CHANGELOG.{md,ja.md}`・`docs/{en,ja}/updating-and-rollback.md`・Release Notes で `v0.0.1`〜`v0.0.7` 環境の初回 CLI／インストーラ／Docker 更新を明記（`v0.0.8` からは Web UI 直接更新対応） | 文書案内により緩和 |
| **R-09-04** | 外部アバター／Discord API 障害 | **低** | 中 | 純粋 BDS 多段アバター解決に許可ホスト HTTPS 制限・短時間タイムアウト・上限付き TTL キャッシュ・`MHF_Steve` 安全フォールバックを実装 | 緩和済み（`test_v009_*`） |
| **R-09-05** | 未検証環境・CI 境界 | **中** | 不明 | Windows CI 実機、Android Termux 実機、Docker デーモンフルビルド（ローカル `DOCKER_DAEMON=DOWN`）、実サーバー/Discord 疎通、タグ `v0.0.9` `release.yml` は CI/ステージング完了まで `[Unverified]` | 記録済み・`[Unverified]` |

---

## 2. リスク詳細分析とロールバック保護策

### R-09-01: `pip-audit` 暫定除外（`CVE-2026-137940`）
- **リスク**: `Pillow 13.0.0` は PyPI 最新版であり修正版が未公開（`fix_versions: []`）のため、除外なしでは影響ゼロ（`backend/`・`scripts/` 全体で `ImageMath` 参照 0 件）のまま CI `security-and-container` が必ず失敗します。
- **緩和策**: `.github/workflows/ci.yml` で `CVE-2026-137940` のみに限定して暫定除外し、次期 Pillow 修正版公開時の削除手順を日英コメントで明記しています。

### R-09-02・R-09-03: アップグレード安全性（`v0.0.8` → `v0.0.9` および `<=v0.0.7`）
- **リスク**: `devDependencies`（`happy-dom` / `minimatch`）変更により Node マニフェストハッシュが変わり、`/admin/update` 実行時に `npm ci --include=dev` が起動します。`v0.0.7` 以前は旧 `apply_clean_sync()` 除外不具合も抱えています。
- **緩和策**: オンライン `v0.0.8` → `v0.0.9` 更新は既存の `discord_bot_token` を `direct` モードで保持し、冪等な `discord_bot_credential_id` マイグレーションとともに自動完了します（`test_v008_to_v009_upgrade_migration_legacy_token_and_rollback` で検証済み）。閉域網には npm キャッシュ事前準備、`<=v0.0.7` には初回 CLI／インストーラ／Docker 更新を案内します。

### R-09-04・R-09-05: ロールバック手順
- **復元計画**: ネイティブ環境の `v0.0.8` ↔ `v0.0.9` 切り戻しは `/admin/update` スナップショット復元または `bash rollback.sh`（Windows は `rollback.bat`）、Docker 環境は旧タグ＋`docker compose up -d --build` で安全に復帰できます。NULL 許可カラム `discord_bot_credential_id` 追加は `v0.0.8` の SQLite 読取とも後方互換です。
