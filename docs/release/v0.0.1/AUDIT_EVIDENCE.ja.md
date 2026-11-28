# SectorTail v0.0.1 読み取り専用監査ベースライン＆根拠一覧

**Language / 言語**: [English](AUDIT_EVIDENCE.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

> [!NOTE]
> **Phase 0 基準監査スナップショット（`2026-11-25` 作成）**: 本ファイルは Phase 1〜9 実装前の `HEAD 636241d` に対する読み取り専用監査記録です。Phase 1〜7 で削除・リネーム済みの旧ファイルへの参照はリンク切れ防止のためインラインコード表記（`...`）へ変換しています。最終実装後の監査結果および全文書台帳は [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) および [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) をご参照ください。

---

## 1. 監査スナップショット・範囲・安全性保証

- **監査対象リビジョン**: `dev` ブランチ / `HEAD 636241d`（全 `250` コミット / Git 追跡 `819` ファイル / 開始時作業ツリークリーン）
- **監査実施日**: `2026-11-25`
- **監査手法**: ソースコード・設定・スクリプト・CI・依存定義・ドキュメント・Git メタデータの完全読み取り専用調査。**秘密情報の実値は一切記載しない。**
- **確度分類ラベル**:
  - `[確認済み]`: 実際のファイル・Git メタデータ・本監査での読み取り専用実行結果から直接確認。
  - `[要確認]`: ファイル実体は確認済みだが、権利由来や外部規約との適合性にメンテナ／法務判断が必要。
  - `[未確認]`: ローカル環境・ツール・権限・他 OS 制約により未実行（合格と混同しない）。

---

## 2. 読み取り専用自動検査の基準実測値 (`[確認済み]`)

| 検査項目 | 実行コマンド／対象 | 観測結果 (`[確認済み]`) | 補足・発見された課題 |
|---|---|---|---|
| **バックエンド `pytest`** | `.venv/bin/python -m pytest -o cache_dir=/tmp/sectortail_audit_pytest_cache -q backend/tests`（63 ファイル / 26,186 行） | **651 passed, 3 skipped, 32 warnings** (`53.81s`) | `conftest.py` の `engine.dispose()` 欠落警告、テスト実行時の `data/cache/item_assets/` 書込 |
| **バックエンド Ruff Lint** | `ruff check backend scripts --no-cache` | **Exit 0 (`All checks passed!`)** | — |
| **フロント型検査・ESLint** | `cd frontend && npx tsc --noEmit && npm run lint` | **Exit 0** | `eslint.config.mjs` が `react/*` や `no-explicit-any` 等を抑止、`tsc` で `tsconfig.tsbuildinfo` が変化 |
| **フロント依存 `npm audit`** | `cd frontend && npm audit --audit-level=low` | **0 vulnerabilities** | 本番・開発依存ともに脆弱性 0 件 |
| **設定・SSOT 監査** | `python3 scripts/check_config.py`, `python3 scripts/check_app_info_sync.py` | **Exit 0** | `version=0.0.1` 7 対象同期確認（ただし `footer` の `Shimarisu` は未検出） |
| **コメント・デザイン監査** | `python3 scripts/check_comments.py --strict` (717 件), `python3 scripts/check_design.py` | **Exit 0** | `check_comments.py` `--strict` が `missing_bilingual_files` で終了しない不備 |
| **i18n 整合監査** | `data/lang/ja_JP.json` vs `en_US.json` + 静的 `t()` / `i18n:` 走査 | **6,053 / 6,053** リーフキー一致、静的 `t()` 欠損 `0`（3,087 件確認） | `i18nFallbacks.ts` にドリフト（JA 1,089 vs EN 1,134） |
| **TODO / 仮実装走査** | `backend/`・`frontend/src/`・`scripts/` 非テストコード | **0 件** | `TODO` / `FIXME` / `XXX` / `HACK` / stub 残存なし |

---

## 3. リリース阻害要因およびセキュリティ指摘根拠 (`B-01`〜`B-10`, `H-1`〜`H-7`, `M-1`〜`M-8`, `L-1`〜`L-8`) `[確認済み]`

### 3.1 リリース阻害要因 (`P0`)
| ID | 概要 | 確認済み根拠箇所 |
|---|---|---|
| **B-01** | Mojang 公式言語 JSON（`"Copyright Mojang AB. Do not distribute!"` / `"配布禁止！"` 明記）が Git 追跡・配布 ZIP 同梱 | 削除済旧ファイル `backend/services/item_assets/lang/en_us.json` (`#L8477`), `ja_jp.json` (`#L8680`), commit `e2a7ea6b`, [`.github/workflows/release.yml`](../../../.github/workflows/release.yml#L82), [`backend/services/update_archive.py`](../../../backend/services/update_archive.py#L29) |
| **B-02** | Git 過去コミットへの秘密鍵ブロック・`.venv/` 残存 *(稼働中 `data/sftp_host_key` とは別ハッシュであることを確認)* | `6d188ec` (`backend/data/sftp_host_key` `PRIVATE_KEY_BLOCK`、削除 `f5244af`), `cbf55f0` (`data/sftp_host_key` `PRIVATE_KEY_BLOCK`＋`6,842` `.venv/` ファイル、削除 `2752cba`) |
| **B-03** | 一般 `user`（`menu.files.read`）が `server_id="global"` 指定で `SERVERS_DIR` 全体を一括閲覧・ダウンロード可能 | [`backend/routers/files.py`](../../../backend/routers/files.py#L38-L58), [`backend/services/permission_service.py`](../../../backend/services/permission_service.py) |
| **B-04** | バックアップ削除 API の任意ファイル削除（`os.remove`）および `LocalStorageAdapter` 経由のホスト任意読み書き（RCE） | [`backend/routers/backup.py`](../../../backend/routers/backup.py), [`backend/services/backup_service.py`](../../../backend/services/backup_service.py#L71-L72), [`backend/services/storage/local.py`](../../../backend/services/storage/local.py#L28-L85), [`backend/services/backup_restore.py`](../../../backend/services/backup_restore.py), [`backend/services/backup_runtime.py`](../../../backend/services/backup_runtime.py) |
| **B-05** | Modpack 導入 SSRF（`file_url` / `.mrpack` URL 無検証）＋ CurseForge `manifest["overrides"]` による任意ホストファイル奪取 | [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py#L287), [`backend/services/modpack_worker.py`](../../../backend/services/modpack_worker.py) |
| **B-06** | コンソール WebSocket 認証が `authenticate_token()` ではなく `decode_access_token()` 直呼びで MFA (`mfa_pending`) や失効トークンを通過させる | [`backend/routers/console.py`](../../../backend/routers/console.py#L24-L91), [`backend/core/security.py`](../../../backend/core/security.py#L93-L140) |
| **B-07** | 初回 `admin`/`admin` 固定・パスワード変更強制ゲート不在（REST / WS / SFTP すべて初期状態のまま利用可能） | [`backend/database.py`](../../../backend/database.py), [`backend/routers/auth.py`](../../../backend/routers/auth.py), [`backend/main.py`](../../../backend/main.py#L216-L282) |
| **B-08** | JVM 引数フィルタの `@<argfile>` 回避＋ユーザー書込可能な `run.sh`/`run.bat`/`*_args.txt` 経由 RCE | [`backend/services/launch_command.py`](../../../backend/services/launch_command.py), [`backend/services/minecraft.py`](../../../backend/services/minecraft.py), [`backend/routers/servers.py`](../../../backend/routers/servers.py) |
| **B-09** | Termux 確実起動クラッシュ（`ModuleNotFoundError: PIL`）＋ 未ガード `psutil.cpu_percent()` 3 箇所 | [`backend/main.py`](../../../backend/main.py#L50), [`backend/services/item_asset_service.py`](../../../backend/services/item_asset_service.py), [`backend/requirements-termux.txt`](../../../backend/requirements-termux.txt), [`setup-termux.sh`](../../../setup-termux.sh#L12), [`backend/routers/player_item_icons.py`](../../../backend/routers/player_item_icons.py), [`backend/services/item_icon_queue.py`](../../../backend/services/item_icon_queue.py), [`backend/services/metrics_probe.py`](../../../backend/services/metrics_probe.py) |
| **B-10** | 画面フッター著作権者誤記（`© 2026 Shimarisu All Rights Reserved.`）および Mojang 非公式免責文欠落 | [`data/lang/en_US.json`](../../../data/lang/en_US.json#L3825), [`data/lang/ja_JP.json`](../../../data/lang/ja_JP.json#L3825), [`frontend/src/contexts/i18nFallbacks.ts`](../../../frontend/src/contexts/i18nFallbacks.ts#L1201), [`frontend/src/components/layout/AppLayout.tsx`](../../../frontend/src/components/layout/AppLayout.tsx) |

### 3.2 High / Medium / Low セキュリティ指摘根拠
- **High (`H-1`〜`H-7`)**:
  - `H-1`: [`backend/routers/server_mods_updates.py`](../../../backend/routers/server_mods_updates.py)（`update_install_mod` `file_url` SSRF）。
  - `H-2`: [`backend/routers/roles.py`](../../../backend/routers/roles.py)・[`groups.py`](../../../backend/routers/groups.py)・[`delegation.py`](../../../backend/routers/delegation.py)・[`delegation_service.py`](../../../backend/services/delegation_service.py)（権限昇格＆空許可リストのフェイルオープン）。
  - `H-3`: [`backend/services/server_clone_service.py`](../../../backend/services/server_clone_service.py)・[`backend/routers/scheduler.py`](../../../backend/routers/scheduler.py)・[`task_handlers.py`](../../../backend/services/scheduler_engine/task_handlers.py)。
  - `H-4`: [`backend/services/import_engine/safety.py`](../../../backend/services/import_engine/safety.py)・[`archives.py`](../../../backend/services/import_engine/archives.py)（TAR シンボリックリンク連鎖 ZipSlip）。
  - `H-5`: [`backend/main.py`](../../../backend/main.py#L211-L282)・[`backend/services/sftp_service.py`](../../../backend/services/sftp_service.py)・[`security_notification_service.py`](../../../backend/services/security_notification_service.py)（無条件起動・ロックアウト欠如・`required` MFA 迂回・通知 `TypeError`・`0664` 鍵）。
  - `H-6`: [`backend/services/file_service.py`](../../../backend/services/file_service.py)・[`transfer_service.py`](../../../backend/services/transfer_service.py)・[`sevenzip.py`](../../../backend/services/sevenzip.py)・[`server_download.py`](../../../backend/services/server_download.py)（展開ボム＆リンク追従）。
  - `H-7`: [`backend/services/storage/remote.py`](../../../backend/services/storage/remote.py)・[`url_guard.py`](../../../backend/services/storage/url_guard.py)・[`webhook_guard.py`](../../../backend/services/webhook_guard.py)（リモート保存先 SSRF・DNS フェイルオープン／リバインディング）。
- **Medium / Low (`M-1`〜`M-8`, `L-1`〜`L-8`)**:
  - `M-1`: 無認証 [`item_assets.py`](../../../backend/routers/item_assets.py) ＆ [`player_item_icons.py`](../../../backend/routers/player_item_icons.py)。
  - `M-2`: JS 読取可能 JWT Cookie（[`frontend/src/lib/api.ts`](../../../frontend/src/lib/api.ts#L153-L189)）、CSP/HSTS 欠落（[`backend/main.py`](../../../backend/main.py#L384-L395)）。
  - `M-3`: WS `?token=` クエリ渡し＆`Origin` 未検証（[`console.py`](../../../backend/routers/console.py#L84-L109), [`consoleConnectionUtils.ts`](../../../frontend/src/hooks/consoleConnectionUtils.ts)）。
  - `M-4`: パスワード最小 6 文字（[`user_service.py`](../../../backend/services/user_service.py)）、ユーザー列挙・メモリロックアウト・TOTP 90 秒再利用（[`auth.py`](../../../backend/routers/auth.py), [`mfa_service.py`](../../../backend/services/mfa_service.py)）。
  - `M-5`: バックアップ復号パスワード URL クエリ送信・OAuth `state` 紐付け欠落・コマンドフック制限不足（[`backup.py`](../../../backend/routers/backup.py), [`backup_destinations.py`](../../../backend/services/backup_destinations.py)）。
  - `M-6`: `delete_path(".")`（[`file_service.py`](../../../backend/services/file_service.py)）、`delete_java(".")`（[`java_manager.py`](../../../backend/services/java_manager.py)）、`scheduler.py:524-525` 実行時エラー、`metrics_admin.py`・`discord_credentials.py` 認可漏れ。
  - `M-7`: `SECRET_KEY`/`JWT_ALGORITHM` 検証不足（[`config.py`](../../../backend/core/config.py)）、未ソルト Fernet SHA-256（[`crypto.py`](../../../backend/core/crypto.py)）、`APP_DEBUG=false` 時 Swagger 公開（[`main.py`](../../../backend/main.py#L347-L348)）、ローカル秘密ファイル権限過大（`.env` `0744`, `data/sftp_host_key` `0664`, `data/sector_tail.db` `0644`）。
  - `M-8`: メモリ一括アップロード読込（[`servers.py`](../../../backend/routers/servers.py), [`server_download.py`](../../../backend/services/server_download.py)）。
  - `L-1`〜`L-8`: クライアントログノイズ、未認証 `/api/licenses`、[`notifications.py`](../../../backend/routers/notifications.py#L35-L36) スコープ漏れ、JWT `jti` 非必須、Mod 検索パス補間、プロキシ信頼設定注意。

---

## 4. 機能・ドキュメント・QA・ライセンス指摘根拠 (`[確認済み]`)

1. **機能／PWA 不具合**:
   - [`server_upgrade.py`](../../../backend/services/server_upgrade.py): ダウンロード失敗 `False` 無視。
   - [`server_download.py`](../../../backend/services/server_download.py): `forge_version` の `jvm_args` 誤代入。
   - [`java_manager.py`](../../../backend/services/java_manager.py): ~200MB JDK 二重ダウンロード。
   - [`minecraft.py`](../../../backend/services/minecraft.py#L287-L715): `"Failed to open"` 誤殺、キーワード検知クラッシュの自動再起動不能、64KB `stdout.readline()` 停止。
   - [`frontend/src/app/sw.ts`](../../../frontend/src/app/sw.ts#L152): `NetworkOnly({ networkTimeoutSeconds: 10 })` による大容量 GET API 切断。
   - [`world_manager.py`](../../../backend/services/world_manager.py#L26-L80), [`item_icon_queue.py`](../../../backend/services/item_icon_queue.py#L20), [`item_asset_service.py`](../../../backend/services/item_asset_service.py#L30): 相対パスハードコード。
   - [`backend/services/update_service.py`](../../../backend/services/update_service.py): `.zip.sha256` 未検証；[`update_archive.py`](../../../backend/services/update_archive.py#L137) / [`rollback_update.py`](../../../scripts/rollback_update.py): カスタム `data/lang/*.json` 削除。
   - [`.env.example`](../../../.env.example#L27-L28): `/api/api`・`/ws/api` 二重パス例；[`setup-ubuntu.sh`](../../../setup-ubuntu.sh#L32)・[`setup-windows.ps1`](../../../setup-windows.ps1#L21) の Node `18+` 要件と [`pyproject.toml`](../../../pyproject.toml) Python `3.14+` 不整合。
2. **リリース基盤・ライセンス不備**:
   - [`.github/workflows/release.yml`](../../../.github/workflows/release.yml#L54): 誤パス `frontend/src/generated/app-info.json` 検証、`LICENSE`/`data/license/*` 必須チェック欠落、`pytest`/ビルド/SBOM 欠落。
   - `node-licenses.json` (592/664 件) と `python-licenses.json` (91 件：`audioop-lts`・`asyncssh` GPL-2.0 本文欠落)、未使用 `react-icons@5.6.0` (CC-BY-SA-3.0 混在)、全 `734` ソースファイルに SPDX ヘッダーなし、ルート `NOTICE` なし。
3. **ドキュメント・整理課題**:
   - 全件の詳細と是正計画は [DOCUMENTATION_PLAN.ja.md](DOCUMENTATION_PLAN.ja.md) 第 5 章および [README_IMPROVEMENT_PLAN.ja.md](README_IMPROVEMENT_PLAN.ja.md) 第 1 章に記録済み。

---

## 5. 要確認 (`[要確認]`) および 未確認 (`[未確認]`) 台帳

### 5.1 法的・権利由来に関する確認必要事項 (`[要確認]`)
- ユーザー環境での未認証 `client.jar` / `assetIndex` 実行時取得および認証済み管理 UI へのテクスチャ HTTP 配信と Minecraft EULA 適合性（[`vanilla_downloader.py`](../../../backend/services/item_assets/vanilla_downloader.py), [`item_assets.py`](../../../backend/routers/item_assets.py)）。
- [`vanilla_lang.py`](../../../backend/services/item_assets/vanilla_lang.py#L53-L256) 内 `185` 語彙および `data/lang/*.json` 内 `server_properties_fields.*` の執筆由来（CC-BY-SA-3.0 Minecraft Wiki 非転載確認）。
- [`frontend/public/images/`](../../../frontend/public/images) 内 SVG の著作権・製品名商標表記、間接 npm `BlueOak-1.0.0` (13 件) / `caniuse-lite` (`CC-BY-4.0`)、Google Font `Nunito` (`OFL-1.1`) 帰属、および BDS ダウンロード前の EULA 同意フロー順序（[`server_download.py`](../../../backend/services/server_download.py)）。

### 5.2 環境・権限・ツール制約による未確認一覧 (`[未確認]`)
| 未確認項目 | 未確認の理由 | 計画上の確認工程・手順 |
|---|---|---|
| Python 依存ライブラリ CVE (`pip-audit`) | 現仮想環境に未導入 | **Phase 6** および CI で `requirements.txt`・`requirements-termux.txt` を検査 |
| Windows 10/11・Android Termux 実機動作 | 監査環境が Ubuntu Linux 単体 | **Phase 6** (`windows-latest` CI) ＋ **Gate 3** の実機スモーク手順で確認 |
| Docker ビルド＆Compose 疎通 | Docker 定義は Phase 5 新設対象 | **Phase 5**・**Phase 6** CI・**Phase 8** E2E で検証 |
| 実外部クラウド／NAS バックアップ | 外部資格情報・実機 NAS 不在 | 任意サンドボックスまたは **Phase 8** 人間確認で実施（未実施時は未確認明記） |
| GitHub Web 設定・匿名公開表示 | ローカル読み取り専用（リモート/Web 不操作） | **Phase 9** Gate 7–8 チェックリストで人間が直接確認 |
