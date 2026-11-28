# SectorTail v0.0.1 リリース Go / No-Go チェックリスト

**Language / 言語**: [English](RELEASE_CHECKLIST.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. ゲート概要と判定ルール

- **対象バージョン**: `0.0.1`（[`data/app-info.json`](../../../data/app-info.json) 正本） / **リリースタグ**: `v0.0.1`（通常 Latest リリース）
- **厳守原則**: すべての `[自動]` 項目は最終編集後に `Exit 0` で合格しなければならない。実機環境や GitHub Web 設定など未実行項目を完了扱いにしてはならず、`[人間]` 確認後にのみチェックを入れる。

---

## 2. Gate 1 — 法務・著作権・第三者アセット（Phase 1）

- [x] `[自動]` Mojang 権利ファイル `backend/services/item_assets/lang/en_us.json` および `ja_jp.json` を Git・アーカイブから完全削除済み（SectorTail 本体の [`data/lang/en_US.json`](../../../data/lang/en_US.json)・[`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json) は無傷で保持）。
- [x] `[自動]` `ensure_vanilla_lang_json()` が実行時に `data/cache/vanilla_assets/` へ公式言語 JSON をキャッシュ取得し、オフライン時は安全にフォールバック動作すること。
- [x] `[自動]` `data/lang/*.json`・`i18nFallbacks.ts`・`AboutAppModal.tsx` の著作権表記が `© 2026 SectorSky` に統一済み（`Shimarisu` 0 件、`check_app_info_sync.py` 合格）。
- [x] `[自動]` 未使用の `react-icons`（CC-BY-SA-3.0 混在）・`@xterm/*`・`alembic`・空 `uv.lock`・追跡中 `tsconfig.tsbuildinfo`・公開中 `frontend/public/images/README.md` を削除／追跡解除済み。
- [x] `[自動]` ルート `NOTICE`（Apache-2.0 NOTICE・Nunito OFL 1.1・Mojang 非公式免責・商標帰属）を新設し、`AboutAppModal.tsx` に Mojang 免責と Python 用 `renderBundled()` を追加済み。
- [x] `[自動]` Vitest/Playwright 追加後の `data/license/node-licenses.json` および `audioop-lts`・`asyncssh` GPL-2.0 本文を含む `python-licenses.json` を再生成し、`validate-licenses.js` が Exit 0 で通過すること。
- [x] `[自動]` `python3 scripts/check_spdx.py` により全ソース／スクリプトに `SPDX-License-Identifier: GPL-3.0-or-later` と著作権行が付与されていること。
- [ ] `[人間]` `vanilla_downloader.py` の実行時取得、`vanilla_lang.py` の最小語彙、`BlueOak-1.0.0`、`caniuse-lite` (CC-BY-4.0)、および `server_properties_fields` 由来の法務確認を承認済み（[RISK_REGISTER.ja.md](RISK_REGISTER.ja.md)）。

---

## 3. Gate 2 — セキュリティ・認証・秘密情報保護（Phase 2〜3）

- [x] `[自動]` 初回起動時にランダム初期 `admin` パスワードを生成（コンソール＋`0600` `data/initial_admin_password.txt`）し、`must_change_password` により変更完了まで REST・WS・SFTP を完全ブロックすること。
- [x] `[自動]` ブラウザ認証を `st_access_token`（`HttpOnly; SameSite=Lax`, HTTPS 時 `Secure`）＋ Double-Submit CSRF（`X-CSRF-Token` ＋ `Origin`）へ移行し、`document.cookie` に JWT が露出しないこと。
- [x] `[自動]` コンソール WebSocket が単回使用 `POST /api/console/{server_id}/ws-ticket`・`Origin` 検証・`mfa_pending`/失効 JWT 拒否・権限制御を行うこと。
- [x] `[自動]` パスワード最小長 12 文字、未知/無効ユーザー均一 `401`、`(username, ip)` ロックアウト、MFA/再認証レート制限、TOTP リプレイ防止、`mfa_pending` 単回消費が機能すること。
- [x] `[自動]` CSP＋条件付き HSTS 付与、`APP_DEBUG=false` 時 `/api/docs`・`/api/redoc`・`/openapi.json` 無効化、本番 `len(SECRET_KEY) >= 32`＆許可 `JWT_ALGORITHM` 強制、HKDF 鍵分離（旧 SHA-256 復号互換付き）が機能すること。
- [x] `[自動]` `files.py` `"global"` の `admin` 限定化、`delete_path(".")`/`delete_java(".")` 拒否、`chmod` `0o777` マスクが機能すること。
- [x] `[自動]` `LocalStorageAdapter`・`delete_backup`・`preview_backup`・`restore_backup` が `BACKUP_DIR`＋`BACKUP_ALLOWED_LOCAL_ROOTS`＋所有 `BackupRecord` に厳格制限され、復号パスワード POST 化および OAuth `state` ユーザー紐付け・Vault 直保存が完了していること。
- [x] `[自動]` Modpack / Mod 更新に SSRF 検証＋`overrides` 境界検証、`url_guard.py` の DNS フェイルクローズ化、リモート保存先の内部 IP 遮断（`BACKUP_ALLOW_PRIVATE_NETWORK=false` 既定）が完了していること。（※実クラウド／実 NAS 先への実接続は認証情報不在のため `[未確認]`）
- [x] `[自動]` 全展開処理（ZIP/TAR/7z/RAR/Bedrock/Import）でシンボリックリンク全面拒否＋展開サイズ/件数上限を実施し、コピー/圧縮時のリンク非追従および大容量アップロードのストリーミング化が完了していること。
- [x] `[自動]` `jvm_args` / `user_jvm_args.txt` の `@<argfile>` 禁止および非管理者による `run.sh`/`run.bat`/`*_args.txt` 書換禁止が機能すること。
- [x] `[自動]` RBAC/Group/Delegation 自己昇格禁止、`clone_server` 上書権限チェック、スケジューラ内タスク個別権限検証、`item_assets`/`player_item_icons` 認証必須化、`notifications.py` スコープ修正が完了していること。
- [x] `[自動]` 内蔵 SFTP が既定 `SFTP_ENABLED=false` / `SFTP_HOST=127.0.0.1` であり、ロックアウト・`mfa_policy=="required"` 強制・`0600` Ed25519 鍵・操作毎有効性確認・通知引数修正が完了していること。
- [x] `[自動]` `pip-audit`（`requirements.txt`・`requirements-termux.txt` 両系）および `npm audit --audit-level=high` で未対応 High/Critical CVE が 0 件であること（`2026-11-27` 検証済）。

---

## 4. Gate 3 — コア不具合・OS 互換性・Docker（Phase 4〜5）

- [x] `[自動]` `server_upgrade.py` の失敗時ロールバック、Forge `jvm_args` 誤読解消、JDK 単一ストリーム取得、`minecraft.py` のキーワードクラッシュ自動再起動・`"Failed to open"` 誤殺除去・64KB 超ログ行生存が検証済みであること。
- [x] `[自動]` `sw.ts` が 10 秒超 API ダウンロード/エクスポートを中断せず（`12s` `/api/qa-slow-export` 完走＆オフライン `/~offline` 表示を `2026-11-27` 検証）、`world_manager`/`item_asset_service`/`item_icon_queue` が `BACKUP_DIR`/`DATA_DIR` を尊重し、`.env.example` URL および `i18nFallbacks.ts` 対称性が修正済みであること。
- [x] `[自動]` 全スクリプト・`pyproject.toml`・CI のランタイム下限が **Python 3.11+** と **Node.js 20.9+** に統一されていること。
- [x] `[自動]` Termux `requirements-termux.txt` と `setup-termux.sh` に Pillow が含まれ、3 箇所の生 `psutil` 呼び出しが `platform_utils` 経由へ修正済みであること。
- [x] `[自動]` オンライン更新の `.zip.sha256` 検証、カスタム `data/lang/*.json` 保護、アーカイブ必須検査（`update_archive.py` の `REQUIRED_ARCHIVE_FILES`: `backend/main.py`, `frontend/package.json`, `data/app-info.json`, `LICENSE`, `NOTICE`, `README.md`, `data/license/*`、および `APP_CODE_FILES`・`release.yml` での `README.ja.md` 同梱・検証）が完了していること。
- [ ] `[自動]` `Dockerfile`・`docker-compose.yml`・`.dockerignore`・`.gitattributes`・`deploy/docker-entrypoint.sh` でビルド・非 root 稼働・`/api/health`・コンテナ内更新 `409` 保護が検証済みであること。（※`docker compose config --quiet` と `409` 単体試験は合格、`[未確認: Docker イメージビルドおよびコンテナ実行時疎通, 理由: 本環境の /var/run/docker.sock が permission denied, 検証方法: docker compose build && docker compose up -d && docker compose ps]`。）
- [ ] `[人間]` **Windows 10/11 実機**でのスモーク検証（`setup-windows.ps1` → `start-windows-prod.bat` → MC 起動停止 → `rollback.bat`）。（※`[未確認: Windows 10/11 実機実行, 理由: 検証環境が Linux ホストのみ（CI windows-latest は ruff/単体試験のみ実行）, 検証方法: Windows 10/11 実機で setup-windows.ps1 → start-windows-prod.bat → MC 起動停止 → rollback.bat を確認]`。）
- [ ] `[人間]` **Android Termux 実機**での Experimental スモーク検証（`setup-termux.sh` → `Pillow` → `start-termux-prod.sh`）。（※`[未確認: Android Termux 実機実行, 理由: Android 端末未接続, 検証方法: Android Termux 上で setup-termux.sh → Pillow import → start-termux-prod.sh を確認]`。）

---

## 5. Gate 4 — 自動 QA・CI/CD・配布パッケージ（Phase 6・8）

- [x] `[自動]` `backend/tests/` から `phase`/`wave`/`v001` ファイル名が消滅し、`import_phase4_worker.py` がリネーム済みであること。
- [x] `[自動]` `.venv/bin/python -m pytest -W default backend/tests` が 100% パスし、実 `data/cache/item_assets/` 汚染が 0 件であること。（※Phase 8 で `_SubReporter` / `NotificationService.update` の `AsyncSession` 並列破損バグを発見・修正し回帰テストを追加済。）
- [x] `[自動]` `ruff check backend scripts`, `npx tsc --noEmit`, `npm run lint`, `npm run test:unit` (Vitest), `npm run test:e2e` (Playwright), `npm run build` がすべて Exit 0。
- [x] `[自動]` `check_app_info_sync.py`, `check_config.py`, `check_comments.py --strict`, `check_design.py`, `check_spdx.py`, `check_i18n.py`, `check_docs_sync.py --strict --require-full-tree` がすべて Exit 0。
- [x] `[自動]` `.github/workflows/ci.yml`（Ubuntu + Windows）、`.github/workflows/release.yml`（`appInfo.generated.json` 検証＋CycloneDX SBOM＋`SHA256SUMS.txt`）、`.github/dependabot.yml` が整備済みであり、SBOM 2 点と SHA-256 検証も Exit 0（`2026-11-27`）。
- [x] `[自動]` Ubuntu 上のクリーン ZIP 展開 E2E（`CLEAN_ZIP_E2E=PASS`: ランダム初期 PW → 強制変更 → Vanilla `1.21.4`＋Adoptium JDK 21 起動・WS `list`・停止 → バックアップ・プレビュー・復元 → `inspect-zip` → CLI ロールバック＋カスタム `fr_FR.json` 保持）が合格すること。

---

## 6. Gate 5 — 日英ドキュメント・実画面・コミュニティ体制（Phase 7〜8）

- [x] `[自動]` ルート `README.md` (EN) / `README.ja.md` (JA) にロゴ、事実バッジ、Mermaid 構成図、16 種サーバー、OS 比較表、6 対象者別導線、FAQ、Mojang/商標免責が揃っていること。
- [x] `[自動]` 分離デモデータ環境の本番ビルドから撮影した実画面 5 枚（`docs/assets/screenshots/*.png`: ライト／ダークダッシュボード、WS コンソール、全体スケジューラ、24 時間分析）が `README.{md,ja.md}` に組み込まれ、更新 ZIP からは自動除外されること。
- [x] `[自動]` `AGENTS.md` / `AGENTS.ja.md` ＋ `backend/`・`frontend/` サブ `AGENTS` が必須 13 項目・推測禁止・未確認報告ルールを満たし、特定 AI/IDE 依存表現が 0 件であること。
- [x] `[自動]` `docs/en/` と `docs/ja/` の全対訳文書（`check_docs_sync.py --strict --require-full-tree` で 38 ペア 0 件エラー）、`DESIGN.{md,ja.md}`、`CONTRIBUTING.{md,ja.md}`、`SECURITY.{md,ja.md}`、`CODE_OF_CONDUCT.{md,ja.md}`、`CHANGELOG.{md,ja.md}`、Issue/PR テンプレートが整合していること。
- [ ] `[人間]` `README.{md,ja.md}`・実画面スクリーンショット・`AGENTS.{md,ja.md}`・`SECURITY.{md,ja.md}` 連絡窓口を最終目視確認済みであること。

---

## 7. Gate 6 — 作業ファイル最終クリーンアップ（Phase 9）

- [x] `[人間]` 削除対象マニフェスト（パス・サイズ・用途）を事前確認し、`.tmp-release-qa/`・0 バイト `sector_tail.db`・`backend/data/`・`backend/backups/`・空 `.import-staging/`・重複 `backend/.venv/`・`frontend/test-results/`・古い `.pid` ファイルの削除を承認・実施済み（`test-*` キャッシュ 0 件確認、`2026-11-28`）。
- [x] `[自動]` 稼働データ（`.env`, `data/sector_tail.db*`, `data/sftp_host_key`, `servers/`, `backups/`, `java_runtimes/`, `logs/`）および全正式ドキュメント・計画書・スクリーンショットが 100% 保持されていること。
- [x] `[自動]` ローカル機密ファイル権限（`chmod 600 .env data/sftp_host_key data/sector_tail.db*`）が適正化されていること。
- [x] `[自動]` クリーンアップ後に `pytest`・`check_app_info_sync.py`・`check_i18n.py`・`check_docs_sync.py --strict --require-full-tree`・アーカイブ除外ドライラン・`next build` を再確認し Exit 0。

---

## 8. Gate 7 & 8 — クリーン公開履歴・GitHub 設定・公開後確認（人間実行）

> [!CAUTION]
> 以下はリモート Git 履歴および GitHub 公開状態を変更する不可逆手順を含むため、Gate 1〜6 全合格後にメンテナの明示承認を得てから実施する。

- [ ] `[人間]` 既存の完全な `dev` 履歴のローカルバックアップブランチ／タグを保持済み。
- [ ] `[人間]` 公開用クリーン `main`（`git checkout --orphan release-main && git commit -m "chore: initial public release v0.0.1"`）を作成済み。
- [ ] `[自動]` 公開用 `main` 全コミットツリーに対する再スキャンで秘密鍵 **0 件**・トークン **0 件**・`.venv` **0 件**・Mojang 言語 JSON **0 件**を確認。
- [ ] `[人間]` GitHub リポジトリ Settings を設定・確認済み：
  - Description / Topics / Social Preview 設定。
  - **Secret scanning**・**Push protection**・**Dependabot**・**Private vulnerability reporting** 有効化。
  - `main` ブランチ保護設定（PR 必須・`ci.yml` / `design-lint.yml` 必須・force-push 禁止）。
  - 不要リモート開発ブランチ（`Develop`, `Pre-Release`, `feature/*`）の整理（`main`＋`dev` のみに整理）。
- [ ] `[人間]` `main` とタグ `v0.0.1` を push し、`.github/workflows/release.yml` により通常 Release（Latest）と `.zip` / `.zip.sha256` / `SHA256SUMS.txt` / CycloneDX SBOM 2 点が正常公開されることを確認。
- [ ] `[人間]` 未ログイン状態（シークレットブラウザ）で公開 GitHub ページを開き、`README.md`・`README.ja.md`・ロゴ・スクリーンショット・Mermaid 図・全リンク・Release ダウンロードリンクを最終目視確認。
- [ ] `[人間]` テスト用 SectorTail インスタンスからのオンライン更新チェック（`/releases/latest` 照会）が正常動作することを確認。
