# SectorTail v0.0.1 リリースリスク登録簿

**Language / 言語**: [English](RISK_REGISTER.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. リスクサマリーマトリクス

| リスク ID | カテゴリ | 深刻度 | 発生可能性 | 対処フェーズ | 現在状態 |
|---|---|---|---|---|---|
| **R-SEC-01** | セキュリティ | **Critical** | High | Phase 2–3 | 軽減済み（Phase 2〜3・8 QA 検証済） |
| **R-SEC-02** | セキュリティ | **High** | Medium | Phase 2 | 軽減済み（Phase 2・8 QA 検証済） |
| **R-SEC-03** | セキュリティ | **Medium** | Medium | Phase 2 | 軽減済み（Phase 6・8 Next.js 本番検証済） |
| **R-SEC-04** | セキュリティ | **High** | Medium | Phase 3 | 軽減済み（単体検証済／外部接続 `[未確認]`） |
| **R-SEC-05** | セキュリティ | **Critical** | High | Phase 9 | 未対処（Phase 9 で Orphan 履歴化予定） |
| **R-LEG-01** | 法務 | **Critical** | Certain | Phase 1 | 解消済み（削除・除外／Phase 1・8 検証済） |
| **R-LEG-02** | 法務 (`[要確認]`) | **High** | Medium | Phase 1 / Phase 8 | 法務最終確認待ち（Gate 1 人間確認要） |
| **R-LEG-03** | 法務 (`[要確認]`) | **Medium** | Low–Med | Phase 1 / Phase 8 | 法務最終確認待ち（Gate 1 人間確認要） |
| **R-LEG-04** | 法務 | **Medium** | Medium | Phase 1 | 解消済み（`© 2026 SectorSky`・`NOTICE` 検証済） |
| **R-TEC-01** | 技術 | **Medium** | High | Phase 1 | 解消済み（`check_spdx.py` / `check_comments.py` 合格） |
| **R-TEC-02** | 技術 | **High** | Medium | Phase 4 | 解消済み（クリーン ZIP E2E・ロールバック検証済） |
| **R-TEC-03** | 技術 | **High** | Medium | Phase 5 | 一部検証済（Compose 構文・409 済／実行 `[未確認]`） |
| **R-TEC-04** | 技術 | **Medium** | Low | Phase 4 | 解消済み（`ruff check` `py311` 合格） |
| **R-TEC-05** | 技術 | **High** | Medium | Phase 8 | 解消済み（Phase 8 で `AsyncSession` 競合修正・検証済） |
| **R-QA-01** | QA / OS | **High** | High | Phase 4 / Phase 8 | 継続監視（Ubuntu 済／Windows・Termux 実機 `[未確認]`） |
| **R-QA-02** | QA / CVE | **Medium** | Unknown | Phase 6 | 解消済み（`pip-audit` / `npm audit` 0 件） |
| **R-QA-03** | QA / 法務 | **Low** | Medium | Phase 6 | 解消済み（`validate-licenses.js` 合格） |
| **R-OPS-01** | 運用 / 公開 | **High** | Low–Med | Phase 9 | 解消済み（Phase 9 ホワイトリスト削除検証済 `2026-11-28`） |
| **R-OPS-02** | 運用 / 公開 | **Medium** | Medium | Phase 9 | 未確認（Orphan 履歴作成・GitHub 設定・公開は人間実施待ち） |

---

## 2. セキュリティリスクと軽減策

### R-SEC-01: Critical / High 脆弱性群による権限昇格・RCE・SSRF・境界突破 (`B-03`〜`B-08`, `H-1`〜`H-7`, `M-1`〜`M-8`)
- **内容**: 監査時点コードに `"global"` 全サーバー閲覧、バックアップ API 経由任意ファイル削除・RCE、Modpack SSRF＋`overrides` 窃取、WebSocket MFA/失効バイパス、固定 `admin`/`admin`、JVM `@argfile` 回避、TAR シンボリックリンク連鎖 ZipSlip、展開ボム、RBAC 自己昇格などが残存していた。
- **軽減策・状態 (`2026-11-28`)**: **Phase 2〜3** にてすべて修正済みであり、`test_console_websocket.py`・`test_auth_httponly_csrf.py`・`test_security_defects_regression.py` で攻撃拒否を継続検証している（**軽減済み**）。
- **検証方法**: Gate 2 自動セキュリティテストスイート。

### R-SEC-02: HKDF 鍵分離による既存データベース内暗号化データ復号不能リスク
- **内容**: DB 用 Fernet 鍵導出を未ソルト `SHA256(SECRET_KEY)` から HKDF（`M-7`）へ切り替えると、既存 `data/sector_tail.db` に保存された Discord・OAuth・RCON・SMTP シークレットが復号できなくなる恐れがあった。
- **軽減策・状態 (`2026-11-28`)**: [`backend/core/crypto.py`](../../../backend/core/crypto.py) に二段階復号（HKDF 鍵を優先試行し `InvalidToken` 時のみ旧 SHA-256 鍵でフォールバック復号・再保存時移行）を実装し、回帰テストで検証済み（**軽減済み**）。

### R-SEC-03: 厳格な CSP による Next.js 初期化スクリプト・Monaco Editor・Serwist 阻害リスク
- **内容**: `Content-Security-Policy`（`M-2`）導入により [`frontend/src/app/layout.tsx`](../../../frontend/src/app/layout.tsx#L139-L165) のインライン初期化スクリプト、Monaco CDN（`cdn.jsdelivr.net`）、Service Worker がブロックされる恐れがあった。
- **軽減策・状態 (`2026-11-28`)**: Next.js・Monaco CDN・WebSocket・ハッシュ許可スクリプトを正確に定義した CSP を導入し、**Phase 6**（Playwright）と **Phase 8** の本番ビルド (`next start`) で検証済み（**軽減済み**）。

### R-SEC-04: リモートバックアップ SSRF 防御が正規の家庭内／社内 LAN NAS を遮断するリスク
- **内容**: FTP/FTPS/SFTP/SMB のプライベート IP を全面禁止すると、セルフホスト環境の LAN 内 NAS（`192.168.x.x`）へのバックアップが失敗する恐れがあった。
- **軽減策・状態 (`2026-11-28`)**: ループバック（`127.0.0.0/8`, `::1`）・CGNAT（`100.64.0.0/10`）・メタデータ（`169.254.0.0/16`, `fe80::/10`）は常時遮断しつつ、RFC1918 LAN IP は `.env` の `BACKUP_ALLOW_PRIVATE_NETWORK`（既定 `false`）で明示有効化可能（**軽減済み・外部 NAS 実機 `[未確認]`**）。

### R-SEC-05: 既存 Git 履歴内の SFTP 秘密鍵・`.venv`・Mojang ファイル公開リスク (`B-02`)
- **内容**: 過去コミット（`6d188ec`, `cbf55f0`, `e2a7ea6b`）に秘密鍵ブロック 2 点・`.venv` 6,842 ファイル・Mojang JSON が含まれる。
- **軽減策**: **Phase 9** で承認後にクリーンな orphan `main` 初回コミットを作成し、履歴全体を 100% 再スキャンして秘密情報・`.venv`・Mojang ファイル `0` 件を確認したうえで公開する（ローカルバックアップ参照は事前保全）。

---

## 3. 法務・著作権・第三者アセットリスク

### R-LEG-01: Mojang 公式言語 JSON のリポジトリ同梱・配布 (`B-01`)
- **内容**: 削除済みの旧ファイル `backend/services/item_assets/lang/en_us.json` (`#L8477`) および `ja_jp.json` に `"Copyright Mojang AB. 配布禁止！"` と明記されており、公開時の権利侵害リスクがあった。
- **軽減策・状態 (`2026-11-28`)**: **Phase 1** で両ファイルをリポジトリから完全削除し、実行時キャッシュ `data/cache/vanilla_assets/` への Mojang `assetIndex` 自動取得へ移行済み（SectorTail 本体の [`data/lang/{en_US,ja_JP}.json`](../../../data/lang/en_US.json) は厳格保護・**解消済み**）。

### R-LEG-02: `[要確認]` 実行時 `client.jar` / `assetIndex` 未認証取得およびテクスチャ HTTP 配信の適法性
- **内容**: [`backend/services/item_assets/vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py#L176-L232) がユーザー自身の環境で自動取得を行い、[`backend/routers/item_assets.py`](../../../backend/routers/item_assets.py#L89-L100) が認証済み管理画面ブラウザへ PNG テクスチャを配信する設計に関する Minecraft EULA / Usage Guidelines 上の最終評価。
- **状態・軽減策**: 配布物からは完全排除しつつ、**Phase 3** で API 認証を必須化し、**Phase 1/7** で Mojang 非公式免責表記を明記したうえで公開前にメンテナが最終法務判断を確認する（Gate 1）。

### R-LEG-03: `[要確認]` 小規模組み込み語彙・設定説明・SVG 商標・間接 OSS ライセンスの帰属確認
- **要確認項目**:
  1. [`backend/services/item_assets/vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py#L53-L256) 内 185 語彙の由来確認。
  2. `data/lang/*.json` 内 `server_properties_fields.*` の執筆由来確認（CC-BY-SA-3.0 の Minecraft Wiki 非転載確認）。
  3. `logo.svg` および第三者製品名タグ（`XBOX`, `NEO`, `PURPUR` 等）を含む SVG 群の帰属・商標免責表記。
  4. 間接 npm パッケージ `BlueOak-1.0.0` (13 件) と `caniuse-lite` (`CC-BY-4.0`)、および Google Font `Nunito` (`OFL-1.1`) の帰属表示。
- **軽減策**: **Phase 1** で `NOTICE`・Mojang/商標免責・`asyncssh` GPL-2.0 本文・`audioop-lts`・Python `renderBundled()` を補完し、CC-BY-SA-3.0 を内包する未使用 `react-icons` を削除する。

### R-LEG-04: 画面フッター著作権者 `"Shimarisu"` 誤表記 (`B-10`)
- **内容**: [`data/lang/en_US.json`](../../../data/lang/en_US.json#L3825)・`ja_JP.json`・[`i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts#L1201) が従来誤って `© 2026 Shimarisu All Rights Reserved.` を出力していた。
- **軽減策・状態 (`2026-11-28`)**: **Phase 1** で `© 2026 SectorSky` へ統一し、[`scripts/check_app_info_sync.py`](../../../scripts/check_app_info_sync.py) で自動検証済み（**解消済み**）。

---

## 4. 技術・移行リスク

### R-TEC-01: 全ソース SPDX ヘッダー一括付与とシバン／`'use client'`／`check_comments.py` 干渉
- **軽減策・状態 (`2026-11-28`)**: `#!` シバン直下の 2 行目配置および言語別フォーマットで全ファイルへ適用し、[`scripts/check_comments.py`](../../../scripts/check_comments.py) `--strict` と `check_spdx.py` を全件パス済み（**解消済み**）。

### R-TEC-02: アップデータによるユーザー追加言語ファイル削除・改ざん ZIP 適用リスク
- **軽減策・状態 (`2026-11-28`)**: **Phase 4** で `update_service.py` に `.zip.sha256` 必須検証を追加し、`update_archive.py` / `rollback_update.py` の同期削除から組み込み 2 言語以外の `data/lang/*.json` を保護済み（Clean-ZIP E2E で検証・**解消済み**）。

### R-TEC-03: Docker コンテナ停止時のワールド破損リスク
- **軽減策・状態 (`2026-11-28`)**: **Phase 5** で `tini` → `startup_supervisor.py` の `SIGTERM` 転送と `docker-compose.yml` の `stop_grace_period: 90s` を設定し、コンテナ内での ZIP 上書き適用は `409` で遮断済み（Compose 検証・`409` 検証済、実行は `[未確認]`）。

### R-TEC-04: Ruff `target-version = "py311"` 化に伴う Python 3.12+ 構文指摘
- **軽減策・状態 (`2026-11-28`)**: [`pyproject.toml`](../../../pyproject.toml) 調整および `ruff check` 修正を **Phase 4** で実施し CI 合格済み（**解消済み**）。

### R-TEC-05: バックアップ並列進捗通知による `AsyncSession` 破損不整合（Phase 8 発見事項）
- **内容**: **Phase 8** のクリーン ZIP 環境バックアップ復元 E2E において、ワーカースレッドからの `_SubReporter` / ティッカー進捗更新が呼び出し元の `AsyncSession` を共有し、`IllegalStateChangeError` および `'prepared'` セッション破損を引き起こす不具合が判明した。
- **軽減策**: [`backend/services/notification_service.py`](../../../backend/services/notification_service.py) と [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py) に `_update_notification_isolated()`・`asyncio.Lock`・`finish()` ドレインを実装して分離し、回帰テスト `test_sub_reporter_isolates_async_session_during_concurrent_updates` と実バックアップ/復元 E2E で再検証・解消済み（`2026-11-27`）。

---

## 5. QA・プラットフォーム・公開運用リスク

### R-QA-01: Windows 実機・Android Termux 実機での未検証状態 (`[未確認]`)
- **内容**: 現在の監査ホストは Linux 単体のため、Windows と Termux 実機での起動・プロセス動作は静的検査のみ（Termux 起動クラッシュ `B-09` はコード上で確定）。
- **軽減策**: **Phase 6** で CI に `windows-latest` マトリクスを追加し、Termux はモックテスト拡充＋実機確認項目（Gate 3）を未確認事項として明示管理する。

### R-QA-02: Python 依存 CVE (`pip-audit`) 検査 — 解消済み
- **状態**: Phase 8 にて `backend/requirements.txt`・`backend/requirements-termux.txt` 両系の `pip-audit` および `npm audit --audit-level=high` を実行し脆弱性 0 件を確認済み。`ci.yml` でも継続検査を設定済み。

### R-QA-03: Vitest / Playwright 導入による `node-licenses.json` 差分 — 解消済み
- **状態**: MIT / Apache-2.0 の開発依存のみを導入後、`data/license/node-licenses.json` を再生成し `validate-licenses.js` で `0 error(s) / 0 warning(s)` を確認済み。

### R-OPS-01: Phase 9 クリーンアップでの稼働ユーザーデータ誤削除リスク — 解消済み
- **状態**: 事前の実測マニフェスト承認のもと、`2026-11-28` に明示 9 項目のみをホワイトリスト削除し、稼働中の `.env`, `data/sftp_host_key`, `data/sector_tail.db*`（`0600` 適正化）および `servers/`, `backups/`, `java_runtimes/`, `logs/` の無傷保持を検証済み。

### R-OPS-02: GitHub 公開設定・匿名表示の確認漏れ
- **軽減策**: **Phase 9** のチェックリスト（Gate 7–8）で Secret scanning / Push protection / Private vulnerability reporting / `main` 保護 / 不要ブランチ整理 / シークレットブラウザ匿名閲覧を完了条件に組み込む。
