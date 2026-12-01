# SectorTail v0.0.1 リリース実装・検証・ドキュメント整備マスター計画書

**Language / 言語**: [English](IMPLEMENTATION_PLAN.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **Phase 0 基準計画スナップショット（`2026-11-25` 作成）**: 本計画書は Phase 1〜9 実施前のマスター計画記録です。その後削除・改名された旧ファイルへのリンクはリンク切れ防止のためインラインコード表記（`...`）へ変換しています。最終実装・監査結果および正式文書台帳は [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) および [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) をご参照ください。

---

## 1. 目的とベースライン現状

本実装計画書は、Minecraft サーバー統合管理ツール **SectorTail `v0.0.1`** を現在のローカル開発状態（`dev` ブランチ / `HEAD 636241d` / 2026-11-25 監査時点）から、安全性・法令遵守・品質・日英ドキュメント基盤を備えた初回公開リリースへ導くための実行可能な全体計画を定義する。

- **ベースライン現状 (`[確認済み]`)**:
  - Single Source of Truth ([`data/app-info.json`](../../../data/app-info.json)): `name="SectorTail"`, `version="0.0.1"`, `license.spdx="GPL-3.0-or-later"`, `copyright.holder="SectorSky"`, `copyright.year=2026`。
  - Git 追跡ファイル数: `819` 件 / コミット総数 `250`（過去の `.venv` と鍵混入により `.git` 容量約 99.25 MiB）。
  - バックエンド: FastAPI + SQLAlchemy 2.x async + SQLite (`aiosqlite`)、42 ルーターモジュール、37 ORM モデル、63 テストファイル（読み取り専用 `pytest` 実測: `651 passed, 3 skipped, 32 warnings`）。
  - フロントエンド: Next.js `16.4.6` + React `19.2.4` + TypeScript `6.0.2` + Tailwind CSS v4 + `@serwist/next`、35 ページルート、45 カスタムフック、自動テスト `0` 件。
  - [AUDIT_EVIDENCE.ja.md](AUDIT_EVIDENCE.ja.md) で特定されたリリース阻害要因・脆弱性: `B-01`〜`B-10`、`H-1`〜`H-7`、`M-1`〜`M-8`。
- **実行原則**:
  - 実ソース・実設定に基づく事実と、`[要確認]`・`[未確認]` を厳格に区別する。
  - Windows・Ubuntu・Docker・Termux (`Experimental`) の互換性を維持し、既存の Minecraft サーバー構築・管理機能を破壊しない。
  - 特定の AI モデル・ベンダー・IDE に一切依存しない標準規約として運用する。
  - 履歴改変・GitHub 公開・一時ファイル削除の前に必ず人間確認ゲートを置く。

---

## 2. 確定済み基本方針（ユーザー合意 10 項目）

1. **Git 公開履歴**: 公開用 `main` は秘密鍵（`6d188ec`, `cbf55f0`）・`.venv`（`6,842` ファイル）・Mojang 言語 JSON（`e2a7ea6b`）を含まないクリーンな新規履歴（`orphan` 初回コミット）で作成する（※履歴操作・push・公開は最終承認後のみ実施）。
2. **Minecraft クライアントアセット**: Git 追跡中の `backend/services/item_assets/lang/en_us.json`・`ja_jp.json` のみ削除（SectorTail 本体の [`data/lang/en_US.json`](../../../data/lang/en_US.json) と [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json) は厳格保持）。`client.jar` と同じく実行時に Mojang `assetIndex` から `data/cache/vanilla_assets/` へ取得・キャッシュし、アセット API の認証必須化と非公式免責表記を追加する。
3. **初期管理者認証**: 初回 DB 構築時に暗号学的ランダム初期パスワードを生成（コンソール出力＋`0600` ファイル `data/initial_admin_password.txt` 出力・変更時自動削除）し、`must_change_password` ゲートで変更完了まで全 REST API / WebSocket / SFTP をブロックする。
4. **ランタイム要件と OS 区分**: 全スクリプト・`pyproject.toml`・CI を **Python 3.11+** と **Node.js 20.9+** に統一し、CI は Ubuntu + Windows マトリクス構成とする。Termux は `Pillow` 起動クラッシュ＆`psutil` を修正のうえ **Experimental（実験的対応・既知制約明記）** とする。
5. **内蔵 SFTP・ローカルバックアップ既定値**: `.env` 既定値を `SFTP_ENABLED=false`・`SFTP_HOST=127.0.0.1` に変更（ブルートフォース制限・MFA `required` 強制・`0600` Ed25519 鍵含む）。ローカルバックアップは `BACKUP_DIR` 配下に封じ込め、外部パスは `.env` の `BACKUP_ALLOWED_LOCAL_ROOTS` 明示許可ルートのみ許容する（リモート NAS 用に `BACKUP_ALLOW_PRIVATE_NETWORK=false` 既定設定も導入）。
6. **v0.0.1 スコープ**: P0/P1＋M-1〜M-8 セキュリティ対策（**JWT `HttpOnly` Cookie + CSRF + CSP/HSTS** 含む）＋機能バグ修正＋**Docker 完全対応**＋**フロントエンド自動テスト（Vitest / Playwright スモーク）**＋日英ドキュメント整備をすべて含める。Passkeys・ユーザー SSO・UPnP・Hangar/SpigotMC・Datapacks 等は既知制約／ロードマップへ明記する。
7. **日英ドキュメント体系**: ルートは `README.md`/`README.ja.md`、`AGENTS.md`/`AGENTS.ja.md`（モデル/IDE 非依存）、`DESIGN.md`/`DESIGN.ja.md` とし、最小限のサブディレクトリ `backend/AGENTS.{md,ja.md}`・`frontend/AGENTS.{md,ja.md}` を配置。常設ドキュメントは `docs/en/` と `docs/ja/` の対称ディレクトリ、リリース計画記録は `docs/release/v0.0.1/` に配置する。
8. **ライセンス・`NOTICE`・SPDX・SBOM・配布 ZIP**: ルート `NOTICE` 新設、`release.yml` での CycloneDX SBOM 添付、`LICENSE`/`NOTICE`/`data/license/*` の必須検証、配布 ZIP からの開発専用ファイル除外に加え、**全ソースファイルへ `SPDX-License-Identifier: GPL-3.0-or-later`＋著作権行を一括付与** する。
9. **作業ファイル・命名整理**: 追跡中の `frontend/tsconfig.tsbuildinfo`・`frontend/public/images/README.md`・`uv.lock`、未使用依存（`react-icons`, `@xterm/*`, `alembic`）、`[F-161]` タグ、デッドコードを整理し、`import_phase4_worker.py` と 12 本の `phase`/`wave`/`v001` テストファイルを機能名へ一括リネームする。
10. **リリース区分・公開ブランチ**: `v0.0.1` は内蔵アップデータ（`/releases/latest`）と整合する通常の GitHub Release（Latest）として公開（初期公開注意をリリースノート・README に明記）し、公開ブランチを `main`（＋`dev`）へ整理する手順を準備する。

---

## 3. フェーズ間依存関係と 14 必須作業領域マトリクス

```mermaid
flowchart TD
    P0["Phase 0: Release Plan Bundle (docs/release/v0.0.1 EN/JA)"]
    P1["Phase 1: Legal, Mojang Runtime Assets, SPDX & Repo Hygiene"]
    P2["Phase 2: Auth Overhaul (HttpOnly Cookie/CSRF, Bootstrap Admin, WS Ticket)"]
    P3["Phase 3: Filesystem, Backup, Archive, SSRF, RBAC & SFTP Hardening"]
    P4["Phase 4: Core Bug Fixes, Win/Ubuntu/Termux Unification & Updater SHA-256"]
    P5["Phase 5: Full Docker Support (Dockerfile, Compose, Container Mode)"]
    P6["Phase 6: Backend/Frontend Tests (Vitest/Playwright), CI/CD & SBOM"]
    P7["Phase 7: Bilingual Docs (docs/en & docs/ja), README, AGENTS & GitHub Gov"]
    P8["Phase 8: Final Cross-Platform QA, Real Screenshots & Go/No-Go Gate"]
    P9["Phase 9: Temp File Cleanup & Clean Public Release Prep"]

    P0 --> P1
    P1 --> P2
    P1 --> P4
    P2 --> P3
    P3 --> P5
    P4 --> P5
    P3 --> P6
    P5 --> P6
    P5 --> P7
    P6 --> P7
    P7 --> P8
    P8 --> P9
```

| # | 必須作業領域 | 主担当フェーズ | 関連成果物 |
|---|---|---|---|
| 1 | リリース阻害要因・重大不具合の解消 | Phase 1, Phase 2, Phase 3, Phase 4 | [IMPLEMENTATION_PLAN.ja.md](IMPLEMENTATION_PLAN.ja.md), [RISK_REGISTER.ja.md](RISK_REGISTER.ja.md) |
| 2 | セキュリティ・認証・ファイル操作・秘密情報の対策 | Phase 2, Phase 3 | [IMPLEMENTATION_PLAN.ja.md](IMPLEMENTATION_PLAN.ja.md), [AUDIT_EVIDENCE.ja.md](AUDIT_EVIDENCE.ja.md) |
| 3 | ライセンス・著作権・第三者アセットの整理 | Phase 1 | [IMPLEMENTATION_PLAN.ja.md](IMPLEMENTATION_PLAN.ja.md), [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) |
| 4 | Windows・Ubuntu・Termux（＋Docker）の互換性検証 | Phase 4, Phase 5, Phase 6, Phase 8 | [TEST_PLAN.ja.md](TEST_PLAN.ja.md) |
| 5 | テスト・CI/CD・自動検査の整備 | Phase 6 | [TEST_PLAN.ja.md](TEST_PLAN.ja.md) |
| 6 | バージョン・アプリ情報・配布物の整合性 | Phase 1, Phase 4, Phase 6 | [IMPLEMENTATION_PLAN.ja.md](IMPLEMENTATION_PLAN.ja.md), [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) |
| 7 | 利用者向けドキュメントの整備 | Phase 7 | [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) |
| 8 | 開発者向けドキュメントの整備 | Phase 7 | [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) |
| 9 | AI エージェント向けドキュメント整備（モデル非依存） | Phase 7 | [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) |
| 10 | 運用・保守・リリースドキュメントの整備 | Phase 7 | [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) |
| 11 | `README`・`AGENTS` を起点とする導線整備 | Phase 7 | [README_IMPROVEMENT_PLAN.ja.md](README_IMPROVEMENT_PLAN.ja.md), [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) |
| 12 | GitHub 公開準備 | Phase 6, Phase 7, Phase 9 | [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) |
| 13 | 最終 QA・リリース判定 | Phase 8 | [TEST_PLAN.ja.md](TEST_PLAN.ja.md), [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) |
| 14 | 作業ファイルのクリーンアップ | Phase 9 | [IMPLEMENTATION_PLAN.ja.md](IMPLEMENTATION_PLAN.ja.md), [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) |

---

## 4. フェーズ別詳細計画（Phase 0〜Phase 9：必須 20 項目網羅）

---

### Phase 0: 正式リリース計画書バンドルの出力 (`docs/release/v0.0.1/`)

1. **フェーズ名・目的**: `docs/release/v0.0.1/` 配下に日英完全対称のリリース計画書群（7 主題 × 2 言語 = 計 `14` ファイル）を生成し、変更前の正規設計基準を固定する。
2. **解決する問題**: 監査結果・合意方針・検証手順・リスク対策がリポジトリ内の永続ドキュメントとして整理されていない問題の解消。
3. **対象ファイル・対象機能**:
   - `[NEW]` `docs/release/v0.0.1/IMPLEMENTATION_PLAN.md` / `IMPLEMENTATION_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/TEST_PLAN.md` / `TEST_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/DOCUMENTATION_PLAN.md` / `DOCUMENTATION_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/README_IMPROVEMENT_PLAN.md` / `README_IMPROVEMENT_PLAN.ja.md`
   - `[NEW]` `docs/release/v0.0.1/RELEASE_CHECKLIST.md` / `RELEASE_CHECKLIST.ja.md`
   - `[NEW]` `docs/release/v0.0.1/RISK_REGISTER.md` / `RISK_REGISTER.ja.md`
   - `[NEW]` `docs/release/v0.0.1/AUDIT_EVIDENCE.md` / `AUDIT_EVIDENCE.ja.md`
4. **変更内容**: UTF-8（LF）の Markdown 文書 `14` 本を作成し、日英相互リンクおよび実在リポジトリファイルへの相対リンク検証を通す（未作成予定ファイルはリンク切れ防止のためバッククォート表記とする）。
5. **変更しない範囲**: すべてのソースコード（`backend/`, `frontend/`, `scripts/`）、設定ファイル、`data/`、`.github/`、既存の `README.md`/`AGENTS.md`/`docs/*.md`、Git 状態。
6. **前提条件**: マスター計画へのユーザー承認。
7. **依存フェーズ**: なし（起点フェーズ）。
8. **リスク**: 日英間の章立て漏れ・相対リンク切れ・秘密文字列混入 → 生成直後に自動検査スクリプトで全件検証する。
9. **Windowsでの検証**: UTF-8 LF および Windows 予約名非該当の確認。
10. **Ubuntuでの検証**: 全相対リンク実在確認・文字コード確認。
11. **Termuxでの検証**: N/A（テキスト文書のみ）。
12. **Pythonテスト**: 変更なし（実行不要）。
13. **フロントエンドlint・型チェック・ビルド**: 変更なし（実行不要）。
14. **i18n検証**: `data/lang/*.json` 未変更確認。
15. **セキュリティ検証**: 14 ファイルに秘密鍵・トークン・JWT 実値が `0` 件であることを確認。
16. **ドキュメント更新対象**: 上記 `docs/release/v0.0.1/` 内 `14` ファイル。
17. **日英の同期確認**: 全 `7` ペアの H1/H2 見出し数・順序・相互リンクの一致を自動検証。
18. **完了条件**: 14 ファイルがすべて揃い、検査スクリプトがパスし、`git status -s` に `docs/release/v0.0.1/` のみが未追跡で現れること。
19. **ロールバック方法**: `rm -rf docs/release/v0.0.1`。
20. **人間による確認が必要な事項**: Phase 1 以降のコード実装フェーズへ進むかの最終指示。

---

### Phase 1: 法務・権利解消・Mojang 実行時アセット取得・SPDX・作業ファイル整理

1. **フェーズ名・目的**: 法務ブロッカー（`B-01`, `B-10`）を解消し、Mojang 言語取得を実行時キャッシュへ移行、`NOTICE` 新設・全ソース SPDX 付与・未使用依存整理・開発フェーズ名ファイル改名を完了する。
2. **解決する問題**: Mojang `"配布禁止！"` JSON の Git 追跡・同梱、画面フッター `"Shimarisu"` 誤表記、Mojang 非公式免責欠落、CC-BY-SA-3.0 を含む未使用 `react-icons`、`python-licenses.json` の GPL-2.0 本文/`audioop-lts` 欠落、追跡中の `tsconfig.tsbuildinfo`、外部公開中の `frontend/public/images/README.md`、空 `uv.lock`、デッドコード、開発フェーズ名ファイル残存。
3. **対象ファイル・対象機能**:
   - `[DELETE]` `backend/services/item_assets/lang/en_us.json`, `backend/services/item_assets/lang/ja_jp.json`（※`data/lang/en_US.json` と `data/lang/ja_JP.json` は厳格保持）
   - `[DELETE]` `frontend/public/images/README.md`, `uv.lock`（＋ `frontend/tsconfig.tsbuildinfo` を追跡解除）
   - `[MODIFY]` [`backend/services/item_assets/vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py), [`backend/services/item_assets/vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py)
   - `[MODIFY]` [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json), [`data/lang/en_US.json`](../../../data/lang/en_US.json), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), [`frontend/src/components/about/AboutAppModal.tsx`](../../../frontend/src/components/about/AboutAppModal.tsx), [`scripts/check_app_info_sync.py`](../../../scripts/check_app_info_sync.py)
   - `[MODIFY]` [`frontend/package.json`](../../../frontend/package.json), [`frontend/next.config.js`](../../../frontend/next.config.js), [`backend/requirements.txt`](../../../backend/requirements.txt), [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`frontend/scripts/generate-licenses.js`](../../../frontend/scripts/generate-licenses.js), [`data/license/node-licenses.json`](../../../data/license/node-licenses.json), [`data/license/python-licenses.json`](../../../data/license/python-licenses.json), [`data/license/validation-report.json`](../../../data/license/validation-report.json), [`.gitignore`](../../../.gitignore)
   - `[MODIFY]` [`backend/routers/users_me.py`](../../../backend/routers/users_me.py#L20-L47), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py#L1240-L1358)（デッドコード削除）
   - `[RENAME]` `backend/services/import_phase4_worker.py` → [`backend/services/import_execution_worker.py`](../../../backend/services/import_execution_worker.py)（参照元・`i18n` キー同期）および `12` 本の `test_*_phase*`/`test_wave*`/`test_v001_*` ファイルを機能別名称へ改名（詳細は [TEST_PLAN.ja.md](TEST_PLAN.ja.md)）
   - `[NEW]` `NOTICE`（Apache-2.0 NOTICE・Nunito OFL 1.1・Mojang 非公式免責）および `scripts/check_spdx.py`（全ソースファイル先頭への `SPDX-License-Identifier: GPL-3.0-or-later` + `Copyright (C) 2026 SectorSky` 付与・検査）
4. **変更内容**:
   - `vanilla_downloader.py` に `ensure_vanilla_lang_json(mc_version, locale)` を実装し、Mojang `assetIndex.url` から `minecraft/lang/<locale>.json` を解決して `https://resources.download.minecraft.net/<hash[:2]>/<hash>` より `settings.DATA_DIR / "cache/vanilla_assets" / mc_version / "lang" / f"{locale}.json"` へ実行時保存する（オフライン時は `client.jar` 内 `en_us.json` またはアイテム ID へ安全降格）。
   - `footer` を `"© 2026 SectorSky"` へ修正し、`check_app_info_sync.py` で自動検査。`AboutAppModal.tsx` に Mojang 非公式免責表記と Python 用 `renderBundled()` を追加。
   - `react-icons` / `@xterm/xterm` / `@xterm/addon-fit` / `alembic` を削除し、`generate-licenses.js` に不足ライセンステンプレートを追加して `npm run licenses` で JSON を再生成。
   - `.gitignore` から `[F-161]` タグや `.env` 重複を除き、`.ruff_cache/`・`.mypy_cache/`・`data/java/`・`*.sha256`・`.tmp-release-qa/` 等を整備。
5. **変更しない範囲**: 認証・RBAC ロジック、Minecraft サーバー起動制御、`data/lang/{ja_JP,en_US}.json` の既存翻訳体系（footer・免責・改名連動キー除く）。
6. **前提条件**: Phase 0 完了。
7. **依存フェーズ**: Phase 0。
8. **リスク**: 全ソース SPDX 一括挿入によるシェルスクリプトの 1 行目シバン崩れ、`'use client'` 順序違反、[`scripts/check_comments.py`](../../../scripts/check_comments.py) 違反 → 言語別の厳密位置ルールで挿入し `check_comments.py --strict` + `check_spdx.py` で全件検査する。
9. **Windowsでの検証**: `.bat` (`REM`)・`.ps1` (`#`) 構文確認。
10. **Ubuntuでの検証**: 各 `.sh` 先頭行シバン維持確認および `npm ci && npm run licenses` 成功確認。
11. **Termuxでの検証**: [`setup-termux.sh`](../../../setup-termux.sh) 先頭 `#!/data/data/com.termux/files/usr/bin/bash` 維持確認。
12. **Pythonテスト**: 改名後 62 テストファイルすべてが収集・パスすることを確認。
13. **フロントエンドlint・型チェック・ビルド**: `tsc --noEmit`・`npm run lint`・`npm run build` パス後に `tsconfig.tsbuildinfo` が未追跡であることを確認。
14. **i18n検証**: `data/lang/{ja_JP,en_US}.json` 保持・キー一致確認。
15. **セキュリティ検証**: Git インデックスと `package-lock.json` から `item_assets/lang/*.json` と `react-icons` が完全消滅していること。
16. **ドキュメント更新対象**: `NOTICE` 新設（本体ドキュメントは Phase 7 で統合更新）。
17. **日英の同期確認**: 新規免責キーと `NOTICE` 内容の日英整合確認。
18. **完了条件**: `check_spdx.py`・`check_comments.py --strict`・`check_app_info_sync.py`・`validate-licenses.js`・`pytest`・`next build` 全パス。
19. **ロールバック方法**: Phase 1 コミットの `git revert`。
20. **人間による確認が必要な事項**: `NOTICE`・`AboutAppModal` 免責表記および `vanilla_lang.py` 最小フォールバック語彙の目視確認。

---

### Phase 2: 認証基盤刷新（`HttpOnly` Cookie + CSRF + CSP/HSTS）・初期パスワード強制・WS チケット化

1. **フェーズ名・目的**: 認証・セッション・コンソール WS の重大脆弱性（`B-06`, `B-07`, `M-2`, `M-3`, `M-4`, `M-7`）を一掃し、`HttpOnly` Cookie + CSRF + CSP/HSTS による防御基盤を確立する。
2. **解決する問題**: 固定 `admin`/`admin`、WS での `mfa_pending` / 失効済み JWT バイパスと `?token=` 露出、JS 読取可能 Cookie、CSP/HSTS 不在、6 文字最小パスワード・ユーザー名単一ロックアウト DoS・MFA レート制限欠落・TOTP 90 秒リプレイ、`APP_DEBUG=false` 時 Swagger 公開、脆弱 `SECRET_KEY` 許容、JWT/Fernet 鍵共用。
3. **対象ファイル・対象機能**:
   - `[MODIFY]` [`backend/models.py`](../../../backend/models.py), [`backend/database.py`](../../../backend/database.py)（`User.must_change_password`, `User.mfa_last_used_step`, ランダム初期パスワード生成＋`0600` ファイル `data/initial_admin_password.txt` 出力・変更後削除）
   - `[NEW]` `backend/core/csrf.py`（Double-Submit `st_csrf_token` Cookie＋`X-CSRF-Token` 定数時間比較＋`Origin`/`Referer` 検証）
   - `[MODIFY]` [`backend/core/security.py`](../../../backend/core/security.py), [`backend/core/crypto.py`](../../../backend/core/crypto.py), [`backend/core/config.py`](../../../backend/core/config.py), [`backend/main.py`](../../../backend/main.py)
   - `[MODIFY]` [`backend/routers/auth.py`](../../../backend/routers/auth.py), [`backend/routers/security.py`](../../../backend/routers/security.py), [`backend/routers/users.py`](../../../backend/routers/users.py), [`backend/routers/users_me.py`](../../../backend/routers/users_me.py), [`backend/routers/console.py`](../../../backend/routers/console.py), [`backend/services/mfa_service.py`](../../../backend/services/mfa_service.py), [`backend/services/user_service.py`](../../../backend/services/user_service.py)
   - `[MODIFY]` [`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts), [`frontend/src/contexts/AuthContext.tsx`](../../../frontend/src/contexts/AuthContext.tsx), [`frontend/src/hooks/useConsoleConnection.ts`](../../../frontend/src/hooks/useConsoleConnection.ts), [`frontend/src/hooks/consoleConnectionUtils.ts`](../../../frontend/src/hooks/consoleConnectionUtils.ts), [`frontend/src/app/security/page.tsx`](../../../frontend/src/app/security/page.tsx)
4. **変更内容**:
   - **ハイブリッド認証（ブラウザ `HttpOnly` Cookie ＋ API `Bearer` 互換）**: ログイン/MFA 完了時に `st_access_token`（`HttpOnly; SameSite=Lax; Path=/`, HTTPS 時 `Secure`）と `st_csrf_token` を発行しログアウト時破棄。`get_current_user` は `Authorization: Bearer` 優先、無ければ Cookie を検証し、Cookie 認証の更新系リクエストでは `X-CSRF-Token` と `Origin` を検証。フロント `api.ts` は `withCredentials: true` を有効化し `Cookies.get('token')` を撤廃。
   - **`must_change_password` 強制ゲート**: REST `authenticate_token()`・WS・SFTP で `must_change_password=True` 時は `/api/auth/me`・`/api/auth/logout`・`/api/users/me/password`・`/api/i18n/*` 以外を `403` 遮断し、UI を `/security` 変更画面へ強制誘導。
   - **WS チケット化**: `POST /api/console/{server_id}/ws-ticket`（30 秒・単回使用）を導入し、`console_ws` で `Origin`＋チケット消費＋`authenticate_token` 相当の失効/MFA/権限/強制変更チェックを実施。
   - **認証・設定・暗号ハードニング**: パスワード最小長 12 文字化、未知/無効ユーザーへのダミー Argon2 検証＆均一 `401`、`(username, ip)` 単位永続ロックアウト、全 MFA/reauth へ `@limiter.limit` 追加、TOTP 使用ステップ記録、CSP + 条件付き HSTS ヘッダー付与、`APP_DEBUG=false` 時 Swagger/OpenAPI 無効化、本番 `len(SECRET_KEY) >= 32`＆`JWT_ALGORITHM` 制限、HKDF 暗号鍵分離（旧 SHA-256 復号フォールバック付き）。
5. **変更しない範囲**: ファイル管理・バックアップ保存先・SFTP 隔離（Phase 3 で実施）。
6. **前提条件**: Phase 1 完了。
7. **依存フェーズ**: Phase 1。
8. **リスク**: CSP による Next.js インライン初期化や Monaco Editor・Serwist 阻害 → 本番ビルド上で全ルート検証。HKDF 変更による既存暗号化データ読込失敗 → 旧鍵フォールバック復号＋上書再暗号化で 100% 互換維持。
9. **Windowsでの検証**: `initial_admin_password.txt` 作成・削除が NTFS 上で権限エラーなく完了すること。
10. **Ubuntuでの検証**: `0600` パーミッション確認および HTTP / リバースプロキシ HTTPS 双方での Cookie・CSRF 動作確認。
11. **Termuxでの検証**: 同一 LAN ブラウザからの HTTP Cookie / CSRF 動作確認。
12. **Pythonテスト**: `test_auth_httponly_csrf.py`・`test_console_websocket.py` を新規追加し全 `pytest` パス。
13. **フロントエンドlint・型チェック・ビルド**: `tsc`・`eslint`・`next build` パス。
14. **i18n検証**: `auth.password_change_required`, `auth.csrf_invalid`, 12 文字ポリシー等の日英キー一致確認。
15. **セキュリティ検証**: (1) `mfa_pending` WS 拒否、(2) CSRF ヘッダー欠落 Cookie POST `403` 拒否、(3) `must_change_password=True` での操作 API `403` 拒否、(4) `document.cookie` に JWT 非露出を確認。
16. **ドキュメント更新対象**: Phase 7 の `security-model.md`・`api-and-websocket.md`・`configuration.md`。
17. **日英の同期確認**: 新規認証系エラーメッセージの日英一致確認。
18. **完了条件**: 上記セキュリティ検証項目および全テスト・ビルドが Exit 0。
19. **ロールバック方法**: Phase 2 コミットの `git revert`。
20. **人間による確認が必要な事項**: 初回ランダムパスワード確認手順と `/security` 強制変更画面の UI 確認。

---

### Phase 3: ファイル操作・アーカイブ・バックアップ・SSRF・RBAC・SFTP 全面防御

1. **フェーズ名・目的**: 残余 Critical（`B-03`, `B-04`, `B-05`, `B-08`）・High（`H-1`〜`H-7`）・Medium（`M-1`, `M-5`, `M-6`, `M-8`）の脆弱性を一括解消する。
2. **解決する問題**: `"global"` 横断ファイル閲覧、バックアップ API 任意削除・RCE、Modpack/Mod 更新 SSRF と `overrides` 窃取、`@argfile` JVM 迂回・編集可能 `run.sh`、RBAC/Group/Delegation/Clone/Scheduler 権限昇格、TAR シンボリックリンク連鎖 ZipSlip、展開ボム、SFTP 無条件開放・MFA バイパス・`TypeError`・`0664` 鍵、リモート保存先 SSRF/DNS リバインディング、未認証 `item-icon` DoS、大容量アップロード RAM バッファリング。
3. **対象ファイル・対象機能**:
   - `[MODIFY]` [`backend/routers/files.py`](../../../backend/routers/files.py), [`backend/services/file_service.py`](../../../backend/services/file_service.py), [`backend/services/transfer_service.py`](../../../backend/services/transfer_service.py)
   - `[MODIFY]` [`backend/routers/backup.py`](../../../backend/routers/backup.py), [`backend/services/backup_service.py`](../../../backend/services/backup_service.py), [`backend/services/backup_restore.py`](../../../backend/services/backup_restore.py), [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py), [`backend/services/backup_destinations.py`](../../../backend/services/backup_destinations.py), [`backend/services/storage/local.py`](../../../backend/services/storage/local.py), [`backend/services/storage/remote.py`](../../../backend/services/storage/remote.py), [`backend/services/storage/url_guard.py`](../../../backend/services/storage/url_guard.py), [`backend/services/webhook_guard.py`](../../../backend/services/webhook_guard.py)
   - `[MODIFY]` [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py), [`backend/routers/server_mods_search.py`](../../../backend/routers/server_mods_search.py), [`backend/services/modpack_worker.py`](../../../backend/services/modpack_worker.py)
   - `[MODIFY]` [`backend/services/launch_command.py`](../../../backend/services/launch_command.py), [`backend/routers/servers.py`](../../../backend/routers/servers.py), [`backend/services/server_clone_service.py`](../../../backend/services/server_clone_service.py), [`backend/services/java_manager.py`](../../../backend/services/java_manager.py)
   - `[MODIFY]` [`backend/routers/roles.py`](../../../backend/routers/roles.py), [`backend/routers/groups.py`](../../../backend/routers/groups.py), [`backend/routers/delegation.py`](../../../backend/routers/delegation.py), [`backend/services/delegation_service.py`](../../../backend/services/delegation_service.py), [`backend/routers/scheduler.py`](../../../backend/routers/scheduler.py), [`backend/routers/discord_credentials.py`](../../../backend/routers/discord_credentials.py), [`backend/routers/metrics_admin.py`](../../../backend/routers/metrics_admin.py), [`backend/routers/notifications.py`](../../../backend/routers/notifications.py)
   - `[MODIFY]` [`backend/services/import_engine/safety.py`](../../../backend/services/import_engine/safety.py), [`backend/services/import_engine/archives.py`](../../../backend/services/import_engine/archives.py), [`backend/services/sevenzip.py`](../../../backend/services/sevenzip.py), [`backend/services/server_download.py`](../../../backend/services/server_download.py)
   - `[MODIFY]` [`backend/services/sftp_service.py`](../../../backend/services/sftp_service.py), [`backend/main.py`](../../../backend/main.py), [`backend/core/config.py`](../../../backend/core/config.py), [`.env.example`](../../../.env.example), [`backend/routers/item_assets.py`](../../../backend/routers/item_assets.py), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py)（＋対応フロント呼出箇所）
4. **変更内容**:
   - **境界隔離**: `files.py` `"global"` を `admin` 専用化、`delete_path`・`delete_java` のルート自己削除禁止、`chmod` `0o777` 制限。`LocalStorageAdapter`・`delete_backup`・`preview_backup`・`restore_backup` を `BACKUP_DIR`（＋`.env` `BACKUP_ALLOWED_LOCAL_ROOTS`）配下＋サーバー所有 `BackupRecord` 一致へ限定。バックアップ復号 PW の POST チケット化、キャンセル時 `server_id` 検証、OAuth `state` への `user_id` HMAC バインド・サーバー側 Vault 直保存、フックの `ReauthDep`＆タイムアウト強制。
   - **SSRF・展開ボム・リンク対策**: `install_modpack`/`modpack_worker`/`update_install_mod` に信頼ドメイン許可リスト＋リダイレクト再検証＋DNS ピン留め SSRF 防御＋`overrides` 境界検証を実装。`url_guard.py` の DNS エラー時フェイルクローズ化、FTP/FTPS/SFTP/SMB でのループバック・メタデータ IP 遮断（RFC1918 LAN は `.env` `BACKUP_ALLOW_PRIVATE_NETWORK=false` 既定で制御）。全展開器（ZIP/TAR/7z/RAR/Bedrock/Import）でのシンボリックリンク全面拒否＆実展開バイト数/エントリ上限導入、コピー/圧縮のシンボリックリンク非追従化、ワールド ZIP/Bedrock DL の一時ファイルストリーミング化。
   - **JVM・RBAC**: `jvm_args`・`user_jvm_args.txt` の `@<argfile>` 禁止、非管理者による `run.sh`/`run.bat`/`*_args.txt` 変更拒否。RBAC・グループ・委任の自己昇格＆上限超過付与の全面禁止（空許可リスト時はフェイルクローズ）。`clone_server` 上書き先権限チェック、スケジューラ内タスク別権限検証、`/api/scheduler/events` 書込権限化、`scheduler.py:524-525` バグ修正、`metrics_admin` サーバー絞込、`discord_credentials` 継承元検証。
   - **SFTP & アセット認証**: `SFTP_ENABLED=false`・`SFTP_HOST=127.0.0.1` 既定化、ロックアウト・`mfa_policy=="required"` 未登録拒否・`notify_mfa_recovery_used` 引数修正・Ed25519 鍵 `0600` 生成・操作毎 `is_active` 再検証。`item_assets` / `player_item_icons` へ認証とサーバー側ハッシュ算出を実装、`notifications.py:35-36` のスコープ漏洩修正。
5. **変更しない範囲**: UI デザイン・レイアウト構造、Docker 構成（Phase 5）。
6. **前提条件**: Phase 2 完了（Cookie 認証によりブラウザ画像取得も自動認証）。
7. **依存フェーズ**: Phase 2。
8. **リスク**: LAN 内 NAS への SMB/SFTP バックアップ利用者が既定のプライベート IP 制限で停止する懸念 → `.env.example` とドキュメントに `BACKUP_ALLOW_PRIVATE_NETWORK=true` 明記で明快に解決。
9. **Windowsでの検証**: Windows ドライブパス（`D:\Backups` 等）の `BACKUP_ALLOWED_LOCAL_ROOTS` 判定テスト。
10. **Ubuntuでの検証**: シンボリックリンク脱出拒否・`0600` SFTP 鍵・各攻撃テスト検証。
11. **Termuxでの検証**: Termux パス配下での `BACKUP_DIR` 境界判定確認。
12. **Pythonテスト**: Critical/High 攻撃再現回帰テストを追加し全件パス。
13. **フロントエンドlint・型チェック・ビルド**: 更新クライアント箇所含め `tsc`・`eslint`・`next build` パス。
14. **i18n検証**: 新規拒否エラーキー（ローカルルート・`@argfile`・SFTP 無効・LAN 制限等）の日英追加。
15. **セキュリティ検証**: B-03..B-08 / H-1..H-7 / M-1..M-8 の各攻撃経路が `400`/`403` で拒否されること。
16. **ドキュメント更新対象**: `.env.example` 即時更新（本体ドキュメントは Phase 7）。
17. **日英の同期確認**: `.env.example` 日英コメントと `data/lang/*.json` 一致確認。
18. **完了条件**: `check_config.py`・`check_comments.py --strict`・全 `pytest`・`next build` Exit 0。
19. **ロールバック方法**: Phase 3 コミットの `git revert`。
20. **人間による確認が必要な事項**: `BACKUP_ALLOW_PRIVATE_NETWORK=false` と `SFTP_ENABLED=false` 既定値の最終承認。

---

### Phase 4: コア機能バグ修正・Windows/Ubuntu/Termux 統一・更新チェックサム対応

1. **フェーズ名・目的**: 機能不具合、PWA 10 秒切断、Termux 起動クラッシュ（`B-09`）、ランタイム要件不一致、およびオンライン更新 `.sha256` 未検証・カスタム言語削除問題をすべて解決する。
2. **解決する問題**: `server_upgrade.py` の失敗無視 DB 上書、`forge_version = jvm_args` 誤代入、JDK 200MB 二重 DL、`minecraft.py` クラッシュ自動再起動不全＆`"Failed to open"` 誤殺＆64KB 行制限停止、`sw.ts` 10 秒タイムアウト、`world_manager`/`item_icon_queue` 相対パス直書き、`.env.example` 二重 `/api/api`、Termux `Pillow` 欠落＆`psutil` 未ガード 3 箇所、Node `18+` vs `20.9+`・Python `3.14+` vs `3.11+` 不一致、`.sha256` 未検証、カスタム言語削除。
3. **対象ファイル・対象機能**:
   - `[MODIFY]` [`backend/services/server_upgrade.py`](../../../backend/services/server_upgrade.py), [`backend/services/server_download.py`](../../../backend/services/server_download.py), [`backend/services/java_manager.py`](../../../backend/services/java_manager.py), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py)
   - `[MODIFY]` [`backend/services/world_manager.py`](../../../backend/services/world_manager.py), [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py), [`backend/services/metrics_probe.py`](../../../backend/services/metrics_probe.py)
   - `[MODIFY]` [`frontend/src/app/sw.ts`](../../../frontend/src/app/sw.ts), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts), [`.env.example`](../../../.env.example)
   - `[MODIFY]` [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`setup-termux.sh`](../../../setup-termux.sh), [`setup-ubuntu.sh`](../../../setup-ubuntu.sh), [`setup-windows.ps1`](../../../setup-windows.ps1), [`pyproject.toml`](../../../pyproject.toml)
   - `[MODIFY]` [`backend/services/update_service.py`](../../../backend/services/update_service.py), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`scripts/rollback_update.py`](../../../scripts/rollback_update.py)
4. **変更内容**:
   - `server_upgrade.py` の失敗時自動ロールバック＆エラー返却、Forge 引数誤代入除去、JDK 単一ストリーム DL 化、`minecraft.py` のクラッシュ状態分離＋キーワード精緻化＋1MB ストリーム読取上限＆超過回復実装。
   - `sw.ts` で大容量 GET API（ダウンロード/エクスポート/レポート等）を 10 秒切断から除外、`settings.BACKUP_DIR`/`DATA_DIR` 基準パス統一、`.env.example:27-28` 修正、`i18nFallbacks.ts` 対称化。
   - `setup-termux.sh` / `requirements-termux.txt` に Pillow と依存ライブラリを追加し `psutil` 3 箇所を `platform_utils` 経由へ置換。`setup-ubuntu.sh`・`setup-windows.ps1` を Node `20.9.0+` 検証＆不足 `chmod +x` 追加へ更新、`pyproject.toml` を Python `>=3.11` へ統一。
   - `update_service.py` で `.zip.sha256` 取得＆SHA-256 検証を必須化。`update_archive.py` / `rollback_update.py` で組み込み 2 言語以外のカスタム `data/lang/*.json` を保護し、配布 ZIP から `backend/tests`・AI/設計文書・スクリーンショット・`sw.js` を除外する共通マニフェスト関数を導入（`LICENSE`/`NOTICE`/`data/license/*`/`README*.md` は必須検証）。
5. **変更しない範囲**: 認証・セキュリティ境界（Phase 2/3）、Docker（Phase 5）、本体ドキュメント群（Phase 7）。
6. **前提条件**: Phase 1 完了。
7. **依存フェーズ**: Phase 1。
8. **リスク**: `target-version = "py311"` 化による 3.12+ 構文指摘 → `ruff` 即時検証と修正で 3.11 互換を保証。
9. **Windowsでの検証**: `setup-windows.ps1` バージョン比較テスト・パス解決テスト。
10. **Ubuntuでの検証**: `bash -n setup-ubuntu.sh`、`.sha256` 改ざん検知テスト、カスタム言語ファイル保護テスト。
11. **Termuxでの検証**: `bash -n setup-termux.sh`、モック Termux `PermissionError` 耐性テスト。
12. **Pythonテスト**: 追加 5 テスト＋全 `pytest` パス＆`data/cache/item_assets/` 非汚染確認。
13. **フロントエンドlint・型チェック・ビルド**: `sw.ts` 変更後の Serwist 本番ビルド成功確認。
14. **i18n検証**: `i18nFallbacks.ts` と `data/lang/*.json` 整合。
15. **セキュリティ検証**: `.sha256` 改ざん・欠落時に更新展開が必ず中止されること。
16. **ドキュメント更新対象**: Phase 7 の導入・更新・トラブルシュートへ反映。
17. **日英の同期確認**: 新規メッセージの日英キー一致。
18. **完了条件**: 全単体/統合テストと `next build` Exit 0。
19. **ロールバック方法**: Phase 4 コミットの `git revert`。
20. **人間による確認が必要な事項**: Termux 最新リポジトリでの `python-pillow` / OpenJDK パッケージ名確認。

---

### Phase 5: Docker 完全対応 (`Dockerfile` / `docker-compose.yml` / コンテナ更新制御)

1. **フェーズ名・目的**: 本番用マルチステージ `Dockerfile`・`docker-compose.yml`・非 root エントリポイント・コンテナ安全更新モードを実装する。
2. **解決する問題**: Docker 定義不在と、コンテナ内で自己書換え ZIP 更新を誤実行する危険性。
3. **対象ファイル・対象機能**:
   - `[NEW]` `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.gitattributes`, `deploy/docker-entrypoint.sh`
   - `[MODIFY]` [`backend/core/config.py`](../../../backend/core/config.py), [`backend/services/update_service.py`](../../../backend/services/update_service.py), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py), [`frontend/src/components/admin/update/OnlineUpdateCard.tsx`](../../../frontend/src/components/admin/update/OnlineUpdateCard.tsx), [`frontend/src/components/admin/update/ManualZipUpdateCard.tsx`](../../../frontend/src/components/admin/update/ManualZipUpdateCard.tsx)
4. **変更内容**:
   - **マルチステージ `Dockerfile` + `docker-compose.yml`**: Node 20 で `.next` ビルド、Python 3.12 で `.venv` 構築、Debian slim ランタイム（OpenJDK 21 + `p7zip-full` + `tini` + 非 root `sectortail` ユーザー + `HEALTHCHECK /api/health`）、`./data`, `./servers`, `./backups`, `./logs`, `./java_runtimes` の永続マウント、`stop_grace_period: 90s`、`3000/11443/25565-25575/19132`（任意 `2222`）を設定。
   - **コンテナモード制御**: `SECTOR_TAIL_CONTAINER=1` / `/.dockerenv` 検知時は新バージョン通知チェックのみ維持し、ZIP 適用・ロールバック API を `409` で保護して UI に `docker compose pull && docker compose up -d` 案内を表示。
5. **変更しない範囲**: ベアメタル OS 上での通常自己更新動作。
6. **前提条件**: Phase 3・Phase 4 完了。
7. **依存フェーズ**: Phase 3, Phase 4。
8. **リスク**: `SIGTERM` 時の MC サーバー強制切断 → `tini`＋`startup_supervisor.py`＋`stop_grace_period: 90s` でグレースフル停止を確保。
9. **Windowsでの検証**: `.gitattributes` により `.sh` 改行が LF 固定され Docker Desktop で正常ビルド可能な状態にする。
10. **Ubuntuでの検証**: `docker compose config`・`docker build`・コンテナ起動＆`/api/health` 検証（ローカル未導入時は CI で検証）。
11. **Termuxでの検証**: 非コンテナ判定（`false`）の維持確認。
12. **Pythonテスト**: コンテナモード時ガードの単体テスト追加・パス。
13. **フロントエンドlint・型チェック・ビルド**: コンテナ更新案内 UI を含む `tsc`・`eslint`・`next build`・`check_design.py` パス（UI デザイントークン・`dark:` 維持）。
14. **i18n検証**: コンテナ更新案内キーの日英同期。
15. **セキュリティ検証**: 非 root 実行および `.dockerignore` の秘密・データ除外確認。
16. **ドキュメント更新対象**: Phase 7 の `getting-started.md`・`deployment.md`・`README.{md,ja.md}`。
17. **日英の同期確認**: Compose コメントおよび i18n キーの日英整合。
18. **完了条件**: コンテナ単体テスト・フロントビルド・Docker 設定検証すべてパス。
19. **ロールバック方法**: Phase 5 コミットの `git revert`。
20. **人間による確認が必要な事項**: `docker-compose.yml` 既定公開ポート範囲の妥当性確認。

---

### Phase 6: テスト基盤拡充（Vitest / Playwright）・CI/CD・SBOM 自動化

1. **フェーズ名・目的**: フロントエンド自動テスト導入・バックエンド欠落テスト追加・全自動化監査スクリプト整備（`check_i18n.py`, `check_docs_sync.py`）・Ubuntu + Windows CI・CycloneDX SBOM 付きリリースワークフローを完成させる。
2. **解決する問題**: フロントエンドテスト 0、WS テスト 0、`conftest.py` 警告、CI でのテスト/ビルド/ライセンス検査欠落、`release.yml:54` 誤パス、SBOM・Dependabot 不在。
3. **対象ファイル・対象機能**:
   - `[MODIFY]` [`backend/tests/conftest.py`](../../../backend/tests/conftest.py), [`pyproject.toml`](../../../pyproject.toml), [`backend/requirements-dev.txt`](../../../backend/requirements-dev.txt)
   - `[NEW]` `backend/tests/test_console_websocket.py`, `backend/tests/test_auth_httponly_csrf.py`
   - `[MODIFY]` [`frontend/package.json`](../../../frontend/package.json), [`frontend/scripts/validate-licenses.js`](../../../frontend/scripts/validate-licenses.js), [`scripts/check_comments.py`](../../../scripts/check_comments.py)
   - `[NEW]` `frontend/vitest.config.ts`, `frontend/playwright.config.ts`, `frontend/src/__tests__/*`, `frontend/e2e/smoke.spec.ts`
   - `[NEW]` `scripts/check_i18n.py`, `scripts/check_docs_sync.py`
   - `[NEW]` `.github/workflows/ci.yml`, `.github/dependabot.yml`
   - `[MODIFY]` [`.github/workflows/lint.yml`](../../../.github/workflows/lint.yml), [`.github/workflows/release.yml`](../../../.github/workflows/release.yml), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py)
4. **変更内容**: `conftest.py` の `engine.dispose()` 修正、`pyproject.toml` pytest 設定、Vitest（API CSRF・i18n・パーサー等）＋ Playwright スモークテスト導入＆`node-licenses.json` 再生成、`check_comments.py:376` 修正、`ci.yml`（Ubuntu + Windows × Python 3.11/3.13 × Node 20.18/22 ＋ Docker ビルド ＋ `pip-audit`/`npm audit`）追加、`release.yml:54` の `frontend/src/lib/appInfo.generated.json` 修正・全検査ゲート必須化・CycloneDX SBOM（Python + Node）＋ `SHA256SUMS.txt` 添付実装。
5. **変更しない範囲**: 本番アプリケーション仕様。
6. **前提条件**: Phase 3・4・5 完了。
7. **依存フェーズ**: Phase 3, Phase 4, Phase 5。
8. **リスク**: Vitest/Playwright 追加によるライセンス JSON 差分 → `npm run licenses` + `validate-licenses.js` で即同期。
9. **Windowsでの検証**: `ci.yml` `windows-latest` ステップおよび全 Python スクリプトの POSIX パス正規化確認。
10. **Ubuntuでの検証**: 全 CI コマンドのローカル一括実行・Exit 0 確認。
11. **Termuxでの検証**: `requirements-termux.txt` の `pip-audit` スキャン実行。
12. **Pythonテスト**: `Event loop is closed` 警告 `0` 件かつ全テストパス。
13. **フロントエンドlint・型チェック・ビルド**: `tsc`・`eslint`・`vitest run`・Playwright スモーク・`next build` 全パス。
14. **i18n検証**: `python3 scripts/check_i18n.py` Exit 0。
15. **セキュリティ検証**: `pip-audit`・`npm audit --audit-level=high` 問題なし。
16. **ドキュメント更新対象**: Phase 7 のテスト/ライセンス/リリース文書へ手順統合。
17. **日英の同期確認**: `scripts/check_docs_sync.py` の動作検証。
18. **完了条件**: 全 CI ジョブ相当コマンドおよび SBOM 生成ドライラン Exit 0。
19. **ロールバック方法**: Phase 6 コミットの `git revert`。
20. **人間による確認が必要な事項**: `dependabot.yml` の更新スケジュール確認。

---

### Phase 7: 日英ドキュメント体系 (`docs/en`・`docs/ja`)・`README`・`AGENTS`・GitHub 公開ガバナンス整備

1. **フェーズ名・目的**: モデル・IDE 非依存の日英完全対称ドキュメント体系、対象者別 `README.{md,ja.md}`、AI 入口 `AGENTS.{md,ja.md}`＋サブディレクトリ `AGENTS`、`SECURITY`・`CODE_OF_CONDUCT`・`CHANGELOG`・Issue/PR テンプレートを一式整備する。
2. **解決する問題**: 日英非対称、モデル/IDE 固有名詞依存、壊れたリンク・実装乖離、運用/開発/AI/用語集ドキュメントの広範な欠落、コミュニティガバナンス文書不在。
3. **対象ファイル・対象機能**:
   - `[MODIFY / NEW]` ルートペア: `README.{md,ja.md}`, `AGENTS.{md,ja.md}`, `DESIGN.{md,ja.md}` (+ [`docs/design-tokens.json`](../../../docs/design-tokens.json) 修正), `CONTRIBUTING.{md,ja.md}`, `SECURITY.{md,ja.md}`, `CODE_OF_CONDUCT.{md,ja.md}`, `CHANGELOG.{md,ja.md}`
   - `[NEW]` サブディレクトリ AI ガイド: `backend/AGENTS.{md,ja.md}`, `frontend/AGENTS.{md,ja.md}`
   - `[DELETE / MIGRATE]` 旧 `docs/CONFIGURATION.md`, `docs/logging.md`, `docs/commenting.{md,en.md}`, `docs/licensing.{md,en.md}`, `docs/releasing.{md,en.md}` → 内容を最新修正して下記へ統合移設（コード内の旧パス参照も同期更新）
   - `[NEW]` `docs/en/*.md` および `docs/ja/*.md` 対称 17 トピック（計 `34` ファイル：`index`, `getting-started`, `user-guide`, `import-and-backup`, `automation-and-monitoring`, `deployment`, `operations`, `updating-and-rollback`, `troubleshooting-and-faq`, `architecture`, `development`, `api-and-websocket`, `database`, `configuration`, `security-model`, `testing-and-licensing`, `glossary`）
   - `[NEW / MODIFY]` `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}`・[`.github/pull_request_template.md`](../../../.github/pull_request_template.md)
4. **変更内容**: [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) および [README_IMPROVEMENT_PLAN.ja.md](README_IMPROVEMENT_PLAN.ja.md) の設計仕様に基づき執筆・旧参照修正・相互リンク網羅・用語集統一・免責明記を行う。
5. **変更しない範囲**: アプリケーションの実行時動作ロジック。
6. **前提条件**: Phase 5・Phase 6 完了。
7. **依存フェーズ**: Phase 5, Phase 6。
8. **リスク**: スクリプト内旧 `docs/*.md` パス参照切れ → `git grep "docs/"` で全参照箇所を一括検出・更新。
9. **Windowsでの検証**: Windows コマンド記載と実スクリプト引数の一致確認。
10. **Ubuntuでの検証**: `python3 scripts/check_docs_sync.py --strict` Exit 0。
11. **Termuxでの検証**: Experimental 注意・制約記載と実実装の一致確認。
12. **Pythonテスト**: `pytest` 全件パス（パス変更影響なし確認）。
13. **フロントエンドlint・型チェック・ビルド**: `check_design.py` Exit 0。
14. **i18n検証**: `check_i18n.py` Exit 0。
15. **セキュリティ検証**: 公開文書内に開発端末ホスト名・ローカルパス・秘密情報例がないこと。
16. **ドキュメント更新対象**: 上記すべての公式ドキュメントおよびテンプレート。
17. **日英の同期確認**: `python3 scripts/check_docs_sync.py --strict`（対称集合・相互リンク・H1/H2/コードブロック・対応表更新）Exit 0。
18. **完了条件**: 6 対象者別・13 AI 項目すべての導線がリンク切れ 0 件で到達可能、AI モデル・IDE 依存表現 `0` 件。
19. **ロールバック方法**: Phase 7 コミットの `git revert`。
20. **人間による確認が必要な事項**: `README.{md,ja.md}`・`AGENTS.{md,ja.md}`・`SECURITY.{md,ja.md}` 窓口・`CHANGELOG.{md,ja.md}` 内容の最終確認。

---

### Phase 8: 最終クロスプラットフォーム QA・実画面取得・リリース判定ゲート

1. **フェーズ名・目的**: 最終統合コードに対する全自動ゲート検証・配布 ZIP 単体展開 E2E・Docker E2E・本番 UI 実画面撮影を行い、`v0.0.1` Go / No-Go を確定させる。
2. **解決する問題**: フェーズ間の結合抜け、配布 ZIP 単体からの初回セットアップ疎通不足、README 用実画面スクリーンショットの不足。
3. **対象ファイル・対象機能**:
   - `[NEW (承認時のみ)]` `docs/assets/screenshots/*.png`（クリーンデモ DB 上の本番ビルドから撮影したライト/ダーク実画面）
   - `[MODIFY]` `docs/release/v0.0.1/RELEASE_CHECKLIST.{md,ja.md}`, `docs/release/v0.0.1/RISK_REGISTER.{md,ja.md}`, `README.{md,ja.md}`
4. **変更内容**: `.tmp-release-qa/` へ `SectorTail-v0.0.1.zip`・`.sha256`・SBOM を生成し、独立展開してランダム初期パスワード導入→強制パスワード変更→サーバー稼働→バックアップ/復元→ZIP 更新チェック/CLI ロールバックを通しで検証。合わせてクリーンデモ画面を撮影し `README` へ組み込む（配布更新 ZIP からはスクリーンショットを除外）。
5. **変更しない範囲**: 新規機能追加。
6. **前提条件**: Phase 1〜Phase 7 完了。
7. **依存フェーズ**: Phase 7。
8. **リスク**: 開発用ローカル DB のサーバー名がスクリーンショットに映り込むリスク → 完全に隔離された `.tmp-release-qa/` デモ DB のみで撮影。
9. **Windowsでの検証**: CI `windows-latest` 結果確認＋Windows 実機確認手順チェック。
10. **Ubuntuでの検証**: クリーン ZIP 展開 E2E＋Docker Compose E2E＋全自動ゲート確認。
11. **Termuxでの検証**: Termux モック試験確認＋実機 Experimental 手順記録（実機未実行分は明確に `[未確認]` 記録）。
12. **Pythonテスト**: `.venv/bin/python -m pytest -W default backend/tests` Exit 0。
13. **フロントエンドlint・型チェック・ビルド**: `tsc`・`eslint`・Vitest・Playwright E2E・`npm run build` Exit 0。
14. **i18n検証**: `check_i18n.py` Exit 0。
15. **セキュリティ検証**: `pip-audit`・`npm audit`・秘密スキャン・脆弱性回帰テスト Exit 0。
16. **ドキュメント更新対象**: チェックリスト・リスク登録簿・README スクリーンショット。
17. **日英の同期確認**: `check_docs_sync.py --strict` Exit 0。
18. **完了条件**: [RELEASE_CHECKLIST.ja.md](RELEASE_CHECKLIST.ja.md) の全自動項目が Pass し、人間最終操作のみが明示されていること。
19. **ロールバック方法**: 不合格箇所を該当フェーズへ差し戻して修正・再テスト。
20. **人間による確認が必要な事項**: 撮影スクリーンショット・Windows/Termux 実機確認・Go/No-Go 最終承認。

---

### Phase 9: 作業ファイル最終クリーンアップ・クリーン公開履歴＆GitHub 公開準備

1. **フェーズ名・目的**: QA 一時ファイル・ワークスペース残骸を承認のもと安全に掃除し、クリーンな公開履歴（orphan `main`）と GitHub 公開設定を完了させる。
2. **解決する問題**: QA 中の一時アーカイブやテスト生成キャッシュの残存、および過去履歴の秘密鍵・`.venv`・Mojang JSON を誤って公開してしまうリスクの完全遮断。
3. **対象ファイル・対象機能**:
   - **削除候補（必ず事前一覧を提示し確認後に削除）**: `.tmp-release-qa/`、0 バイト `./sector_tail.db`、`./backend/data/`、`./backend/backups/`、空 `./.import-staging/`、重複 `./backend/.venv/`、`data/cache/item_assets/test-*` / `mock-*`
   - **絶対保護対象（削除厳禁）**: `./data/sector_tail.db*`, `./data/sftp_host_key`, `./.env`, `./servers/`, `./backups/`, `./java_runtimes/`, `./logs/`、全ソースコード・`LICENSE`・`NOTICE`・`README*`・`AGENTS*`・`DESIGN*`・`docs/en/`・`docs/ja/`・`docs/assets/screenshots/`・`docs/release/v0.0.1/`
4. **変更内容**: 削除候補リスト提示→承認後削除、`.env`・`data/sftp_host_key`・`data/sector_tail.db` の `0600` 権限化、最終状態確認、そして **人間承認後の公開手順**（バックアップ参照保持 → orphan `main` 作成＆全件秘密/Mojang 再スキャン `0` 件確認 → GitHub 設定・Secret scanning・ブランチ保護・不要リモートブランチ整理 → `main`＆`v0.0.1` タグ push → Release 自動生成確認 → シークレットウィンドウ匿名確認）を実施。
5. **変更しない範囲**: 全ソースコード・正式ドキュメント・実稼働ユーザーデータ。
6. **前提条件**: Phase 8 Go 承認完了。
7. **依存フェーズ**: Phase 8。
8. **リスク**: 稼働ユーザーデータ誤削除 → 明示リスト以外の削除禁止＋事前確認ゲートで防止。
9. **Windowsでの検証**: N/A。
10. **Ubuntuでの検証**: `stat -c "%a %n" .env data/sftp_host_key data/sector_tail.db` (`600`) および `git status --ignored` クリーン確認。
11. **Termuxでの検証**: N/A。
12. **Pythonテスト**: クリーンアップ後スモーク `pytest` パス。
13. **フロントエンドlint・型チェック・ビルド**: クリーンアップ後 `check_app_info_sync.py`・`check_docs_sync.py --strict`・`next build` パス。
14. **i18n検証**: `check_i18n.py` パス。
15. **セキュリティ検証**: orphan コミット全体のスキャンで秘密鍵・トークン・`.venv`・Mojang JSON が `0` 件であること。
16. **ドキュメント更新対象**: `RELEASE_CHECKLIST.{md,ja.md}` 完了記録。
17. **日英の同期確認**: `check_docs_sync.py --strict` 最終パス。
18. **完了条件**: ワークスペースがクリーンであり、公開リポジトリ＆Release が未ログイン環境から正常閲覧可能であること。
19. **ロールバック方法**: orphan 切替前の元履歴バックアップブランチ／reflog から即時復元可能。
20. **人間による確認が必要な事項**: 削除候補承認、GitHub Web 設定、orphan 履歴の `push`・ブランチ整理・`v0.0.1` タグ公開実行、シークレットウィンドウ最終目視確認。

---

## 5. 作業ファイル管理・最終クリーンアップ規約

1. **一時ファイルの隔離**: リリース作業中に生成する一時ログ・ZIP 展開確認・スキャン結果・一時撮影データ等は、すべて `.gitignore` 対象の **`.tmp-release-qa/`** 配下へのみ出力する。
2. **保護ルールの厳守**: 正式な開発ドキュメント（`README*`, `AGENTS*`, `DESIGN*`, `docs/en/`, `docs/ja/`）、正式計画・監査記録（`docs/release/v0.0.1/`）、法的成果物（`LICENSE`, `NOTICE`, `data/license/*`）、承認済み実画面スクリーンショット（`docs/assets/screenshots/`）、およびローカル稼働データは絶対に削除対象にしない。
3. **削除前確認手順**: Phase 9 では必ず「ファイルパス・サイズ・作成理由・削除影響」の表を作成して確認を取った後にのみクリーンアップを実行する。
