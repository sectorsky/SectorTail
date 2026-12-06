# SectorTail v0.0.1 最終リリース監査報告書

**Language / 言語**: [English](FINAL_RELEASE_AUDIT.md) | **日本語**

**v0.0.1 リリース計画・監査文書一覧**:
[実装計画書](IMPLEMENTATION_PLAN.ja.md) | [テスト計画書](TEST_PLAN.ja.md) | [ドキュメント計画書](DOCUMENTATION_PLAN.ja.md) | [README 改善計画書](README_IMPROVEMENT_PLAN.ja.md) | [リリースチェックリスト](RELEASE_CHECKLIST.ja.md) | [リスク登録簿](RISK_REGISTER.ja.md) | [監査証跡一覧](AUDIT_EVIDENCE.ja.md) | [文書最終監査](DOCUMENTATION_FINAL_AUDIT.ja.md) | [README 改善報告](README_IMPROVEMENT_REPORT.ja.md) | [最終文書索引](FINAL_DOCUMENTATION_INDEX.ja.md) | [最終リリース監査](FINAL_RELEASE_AUDIT.ja.md) | [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md)

---

## 1. 全体リリース判定および監査概要

- **全体のリリース判定**: **`NOT READY`**（公開作業前ゲート待ち）
  - **作業ツリー上のソースコード・品質状態**: 実行可能な自動検査はすべて合格しています（`pytest 717 passed, 3 skipped` [検証ホストに `_lzma` 不在], `ruff`, `tsc`, `eslint`, `Vitest 10/26`, `next build`, Playwright E2E `4/4`, `pip-audit 脆弱性 0`, `npm audit --audit-level=high High/Critical 脆弱性 0`, OSS ライセンス検査 `713 件 エラー 0 / 警告 0`, 全 7 種静的監査スクリプト・39 ペア文書同期、配布 ZIP ドライラン `820 件` ＋ CycloneDX 1.6 SBOM 生成）。
  - **`NOT READY` と判定した根拠（未完了の公開前必須条件）**:
    1. **`[FAIL]` 既存 `dev` `.git` 履歴（`250` コミット / `110 MiB`）**: 公開リポジトリ化時に除却予定の過去コミットに SFTP 秘密鍵ブロック（`6d188ecb`, `cbf55f01`）、`.venv/` `6,842` ファイル（`cbf55f01`）、および Mojang 言語 JSON（`e2a7ea6b`）が残存しています。公開前に承認済み手順による **クリーンな orphan `main` 初回コミット生成と 100% オブジェクト再スキャン** が必須です。
    2. **`[NOT VERIFIED]` 法務・権利の人間確認 (`R-LEG-02`, `R-LEG-03`)**: `vanilla_downloader.py` の実行時 Mojang 資産取得／配信、`vanilla_lang.py` の最小語彙、`server_properties_fields` 由来、SVG 内商標表記、および `BlueOak-1.0.0` / `caniuse-lite` (`CC-BY-4.0`) の最終法務確認（Gate 1）が未完了です。
    3. **`[NOT VERIFIED]` ホスト環境制約・GitHub 公開設定**: Docker デーモン（ソケット未起動）・Windows 10/11 実機・Android Termux 実機・外部 NAS/クラウド実接続・GitHub リポジトリ設定（Secret scanning / Push protection / ブランチ保護 / 匿名閲覧）は人間または対応環境での実行・確認待ちです。
- **監査対象と原則**: `dev` ブランチ現作業ツリー（`HEAD 636241d`, `2026-11-28`）を最新ソース基準として読み取り専用で再検証し、Git/GitHub の未承認操作や秘密情報の実値出力を一切行わず作成しています。

---

## 2. 領域別詳細監査判定（セクション 3.1〜3.7）

### 3.1 機能・互換性

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| 必須機能の実装 | **PASS** | `47` ルーター（`54` マウント / `456` デコレート済エンドポイント＋`/api/health`）、`43` ORM モデル（`backend/models.py`）、`16` 種サーバー、Passkeys/WebAuthn＋OIDC/OAuth2 SSO ログイン、Hangar/SpigotMC カタログ＋専用データパック UI、UPnP/NAT-PMP/PCP＋`playit.gg`/`cloudflared`/`frpc` トンネル、共有イベントバス `/api/events/ws`、`10` 種保存先バックアップ、`4` 種インポート、Cron スケジューラ v2、アラート・インシデント、PDF レポート、Discord/SMTP、RBAC、内蔵 SFTP、更新・ロールバックを実コード確認。 |
| 一部実装・未実装の明確化 | **PASS** | 従来検討対象だった 6 機能（Passkeys/WebAuthn、ユーザー OIDC/OAuth2 SSO、UPnP/NAT-PMP・トンネル連携、Hangar/SpigotMC、データパック UI、コンソール外共有 WebSocket）をすべて実装・文書化し、環境前提（WebAuthn の HTTPS/`localhost` 要件、UPnP の非 CGNAT 要件）および未強制の `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` や `AppSetting` 保持期間仕様を明記済み。 |
| 既存機能の回帰なし | **PASS** | `pytest` (`717 passed, 3 skipped`)、Vitest (`10 ファイル / 26 テスト passed`)、Playwright (`4 passed`)、Next.js 本番ビルドがすべて Exit `0`。 |
| Windows・Ubuntu・Termux 互換性 | **WARN / NOT VERIFIED** | Ubuntu は `PASS`（`py311`・`setup-ubuntu.sh`・`platform_utils` 試験合格）。Docker `config --quiet` は `PASS`（デーモン実稼働 `NOT VERIFIED`）。Windows 10/11 と Android Termux の実機稼働は `NOT VERIFIED`。ローカル Anaconda Python 3.15 環境の `_lzma` 欠如により `3` 件の `py7zr` 試験がスキップ（`WARN`）。 |
| Minecraft サーバー構築・管理・プロセス制御 | **PASS** | 構築・起動・停止・アップグレード・コンソール・`server.properties`・JVM/stdio 分離（`logs/instances/`）をソースと `pytest` で検証済。（※Windows/Termux 実プロセス稼働は `[未確認]`） |
| API・DB・WebSocket 整合性 | **PASS** | `test_console_websocket.py`、`test_events_websocket.py`、非同期 SQLite WAL `_run_migrations`（`43` モデル）、単回利用 30 秒コンソール／イベント WS チケット、HTTP ポーリングフォールバック、および同一オリジン `/api/*` プロキシ整合を確認。 |
| バックアップ・リストア・インポート・更新・ロールバック | **PASS** | `LocalStorageAdapter`・`STENC1` AES-256-GCM+Argon2id・`BackupProfile`・`4` 種インポート・`.sha256` 必須検証 (`400`)・`PROTECTED_REL_*`（`data/tunnels/` 含む）・CLI ロールバックを実装と `pytest` で検証済。（※外部クラウド/NAS 実接続は `NOT VERIFIED`） |
| PWA・UI・i18n 動作 | **PASS** | `next build` で `@serwist/next` `sw.js` および `27` 静的＋`10` 動的ルート構築完了。Playwright E2E で認証遷移・Passkey ボタン・`/api/events/ws`・`/admin/network`・Hangar/SpigotMC＋Datapacks タブ・`AboutAppModal`・初期 PW 変更ゲート・モバイル/PC 溢れ 0 を確認。`check_i18n.py`（`6367` キー、`1165` フォールバック、欠損 `0`）＆ `check_design.py` Exit `0`。 |

### 3.2 セキュリティ

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| 認証・認可・権限管理 | **PASS** | Argon2id (`argon2-cffi`)、`joserfc` JWT、Role/Group/Delegation 権限昇格防止、`RoleServerScope` をソースと `pytest` で検証。 |
| 初期管理者アカウント | **PASS** | 高エントロピー乱数パスワードを `0600` で `data/initial_admin_password.txt` へ生成（固定 `admin/admin` 廃止）。 |
| 初期パスワード変更・初期設定 | **PASS** | `/security` で変更完了まで REST・WS・SFTP を遮断し完了時に初期ファイルを自動削除（`pytest`＋Playwright で確認）。 |
| セッション・トークン | **PASS** | `HttpOnly; SameSite=Lax` `st_access_token`、CSRF Double-Submit `X-CSRF-Token`、単回消費 `mfa_pending`、`X-Reauth-Token`、`UserSession` 失効を確認。 |
| パストラバーサル | **PASS** | `resolve_within` 境界検証、`files.py` `"global"` の管理者限定化、`BACKUP_DIR` ＋ `BACKUP_ALLOWED_LOCAL_ROOTS` 制限を確認。 |
| アーカイブ展開 | **PASS** | 事前エントリ走査、`..`/ドライブ検査、`200000` 件／圧縮率 `100倍`／展開サイズ上限（更新時 `2 GiB`、`IMPORT_MAX_EXTRACT_BYTES`）を確認。 |
| シンボリックリンク | **PASS** | `ensure_no_symlink_ancestors` および全展開系が ZipSlip・Symlink・ハードリンクを拒否（`test_security_containment_and_ssrf.py`, `test_security_defects_regression.py`）。 |
| SSRF | **PASS** | 外部バックアップ先のループバック・メタデータ・CGNAT 常時遮断＋`BACKUP_ALLOW_PRIVATE_NETWORK=false` 既定、および `mod_download_guard.py` の HTTPS・CDN 許可リスト・DNS フェイルクローズを確認。（※実外部 NAS/クラウドは `NOT VERIFIED`） |
| コマンド実行 | **PASS** | `FORBIDDEN_JVM_ARG_PREFIXES`、`@argfile` 禁止、管理者限定起動ファイル、`executable_allowlist.default.json`、非シェル実行を確認。 |
| WebSocket 認証 | **PASS** | 単回 `30s` チケット、`Origin` 検証、生/失効/`mfa_pending` JWT 拒否、`must_change_password` 遮断、`server.console.read`/`write` 確認（`test_console_websocket.py`）。 |
| SFTP・ファイル操作 | **PASS** | 既定 `SFTP_ENABLED=false`、`127.0.0.1` バインド、`0600` Ed25519 鍵、`LoginLockout`、`mfa_policy` 強制、`build_sftp_server_scopes` を確認。 |
| CORS・HTTPS | **PASS** | 本番 (`APP_DEBUG=false`) ワイルドカード `CORS_ORIGINS=*` 起動拒否、Next.js CSP/`no-store`/nosniff/`DENY`＋FastAPI 条件付き HSTS を確認。 |
| 秘密情報・個人情報のログ出力 | **PASS** | 正規表現マスク（`***MASKED***`）、URL 認証情報マスク、生 `print()` 禁止、Minecraft ログの `logs/instances/` 分離を確認。 |
| 環境変数・設定ファイル | **WARN** | `check_config.py` Exit `0`、`.env` `0600` 確認。一方で `docker-compose.yml` の `.env` 仮 `SECRET_KEY` 優先挙動および `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES` 未強制がコード側仕様として残存（`WARN`・文書明記済）。 |
| 一時ファイル・アップロード | **PASS** | 分割アップロード時の境界管理と清掃設計を確認し、本作業の一時キャッシュも Step 2 で完全清掃済み（`FINAL_CLEANUP_REPORT.ja.md`）。 |
| Python・Node.js 依存ライブラリの脆弱性 | **PASS** | `pip-audit`（`requirements.txt`・`requirements-termux.txt` 両系: **脆弱性 0 件**）および `npm audit --audit-level=high`（**High/Critical 脆弱性 0 件**、開発依存 `minimatch` の Low 1 件のみ）。 |
| Git 履歴に含まれる秘密情報 | **FAIL** | `dev` の全 `250` コミット走査にて、過去コミット上の OpenSSH 秘密鍵ブロック（`6d188ecb` `backend/data/sftp_host_key`、`cbf55f01` `data/sftp_host_key` ※稼働中 `data/sftp_host_key` とは SHA-256 不一致で別鍵）＋ `.venv/` `6,842` 件＋ Mojang JSON (`e2a7ea6b`) を再確認。**作業ツリーはクリーンだが、orphan `main` 再構築前につき公開不可 (`FAIL`)。** |

### 3.3 ライセンス・著作権

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| `GPL-3.0-or-later` 表記 | **PASS** | `LICENSE`、`NOTICE`、`data/app-info.json`、`frontend/package.json`、`pyproject.toml`、`README*`、および `check_spdx.py` (`814` ファイル) で確認。 |
| Python・Node.js 依存ライブラリ | **PASS** | `frontend/scripts/validate-licenses.js` が全 `713` 件を検査し `errors=0, warnings=0`。 |
| LGPL・Apache・MPL・BSD 等条件 | **PASS / WARN** | Apache-2.0 NOTICE 群をルート `NOTICE` に同梱し全文を `data/license/*.json` に格納。`BlueOak-1.0.0` (13 件) と `caniuse-lite` (`CC-BY-4.0`) は `R-LEG-03` として法務要確認（`WARN`）。 |
| `NOTICE`・著作権表示 | **PASS** | ルート `NOTICE` の GPL ヘッダー・Mojang 免責・Nunito `OFL-1.1`・Apache 帰属と `check_app_info_sync.py` (`© 2026 SectorSky`) を確認。 |
| ライセンス情報の画面表示 | **PASS** | Playwright E2E で `AboutAppModal` 上の `SectorSky`・`GPL-3.0-or-later`・Mojang 免責・Frontend/Backend タブ読込（console error 0 件）を確認。 |
| ライセンス一覧の生成・検証 | **PASS** | `node-licenses.json` / `python-licenses.json` / `validation-report.json` が `package-lock.json` および `requirements*.txt` と同期整合（`713` 件、エラー 0・警告 0）。 |
| 画像・アイコン・フォント等の第三者アセット | **WARN / NOT VERIFIED** | Google Font `Nunito` (`OFL-1.1`) は `NOTICE` 記載済。一次創作 SVG/PNG `41` 件＋スクショ `5` 件の実在確認。SVG 内第三者商標タグ（`XBOX`, `NEO`, `PURPUR` 等）の法務判断は未確認（`R-LEG-03`）。 |
| Minecraft 関連・言語ファイルの再配布条件 | **PASS / NOT VERIFIED** | Mojang 公式言語 JSON (`en_us.json`, `ja_jp.json`) は作業ツリー・ZIP から完全排除済。実行時 `vanilla_downloader.py` 取得・HTTP 配信および `vanilla_lang.py` 185 語彙は Gate 1 法務確認待ち（`R-LEG-02`, `R-LEG-03`）。 |
| 配布物内ファイルの権利関係 | **PASS** | `SectorTail-v0.0.1.zip` (`774` 件) は GPL-3.0-or-later の自社コード／文書と `LICENSE` / `NOTICE` / `data/license/*.json` のみで構成され Mojang 素材混入 0 件。 |

### 3.4 QA・CI/CD

| 検査領域 | 判定 | 本日 (`2026-12-06`) 再実行の実測結果 |
|---|---|---|
| Python テスト (`pytest` / API・DB・セキュリティ・更新等) | **PASS / WARN** | `.venv/bin/python -m pytest -W default backend/tests`: **`717 passed, 3 skipped, 99 warnings`**（`79.69s`）。スキップ 3 件は検証ホスト Anaconda Python 3.15 に `_lzma` がないための `test_import_execution.py`（`WARN`）。API・DB・Passkeys/SSO・Hangar/SpigotMC・Datapacks・UPnP/トンネル・Console/Events WS・セキュリティ・更新・ロールバックを網羅。 |
| フロントエンド lint | **PASS** | `(cd frontend && npm run lint)`: Exit `0`（※`eslint.config.mjs` で一部ルール緩和設定あり）。 |
| TypeScript 型チェック | **PASS** | `(cd frontend && npx tsc --noEmit)`: Exit `0`。 |
| 本番ビルド | **PASS** | `(cd frontend && npm run build)`: Exit `0`（Next.js 16 webpack `8.3s` + TS `3.8s` + Serwist `sw.js` + `37` App Router ページ生成）。 |
| デザイン lint (`check_design.py`) | **PASS** | Exit `0`（`All components strictly adhere to SectorTail design tokens`）。 |
| コメント・独自静的検査 | **PASS** | `ruff check backend scripts`、`check_comments.py --strict` (`792` 件)、`check_spdx.py` (`814` 件)、`check_config.py`、`check_app_info_sync.py` すべて Exit `0`。 |
| i18n キー・変数整合性 (`check_i18n.py`) | **PASS** | `en_US=6367 keys, ja_JP=6367 keys, fallbacks=1165 paired keys, 0 missing static code references`（Exit `0`）。 |
| 脆弱性監査 (`pip-audit`, `npm audit`) | **PASS** | `pip-audit`（`requirements.txt` & `requirements-termux.txt`）脆弱性 `0` 件、`npm audit --audit-level=high` High/Critical `0` 件（開発依存 `minimatch` Low 1 件）。 |
| ブラウザ E2E テスト (`playwright`) | **PASS** | `(cd frontend && npm run test:e2e)`: **`4 passed (18.2s)`**（未認証遷移＋Passkey ボタン、`AboutAppModal`、初期 PW 変更ゲート＋`/api/events/ws`＋`/security`＋`/admin/security`＋`/admin/network`＋Hangar/SpigotMC＋Datapacks タブ＋PC/モバイル溢れ 0）。 |
| OS 別実機・Docker 稼働テスト | **NOT VERIFIED** | Ubuntu `PASS`。Docker デーモン（ソケット未起動）、Windows 10/11 実機、Android Termux 実機は **`NOT VERIFIED`**。 |
| CI/CD ワークフロー | **PASS / NOT VERIFIED** | `ci.yml`・`lint.yml`・`design-lint.yml`・`release.yml`・`dependabot.yml` の定義存在・整合を確認済。GitHub Actions 実サーバーでの発火確認は **`NOT VERIFIED`**。 |

### 3.5 バージョン・配布物

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| `data/app-info.json` | **PASS** | 実在・妥当：`name="SectorTail"`, `version="0.0.1"`, `license.spdx="GPL-3.0-or-later"`, `SectorSky` `2026`。 |
| `frontend/package.json`・`pyproject.toml` | **PASS** | 双方とも `0.0.1` で実在一致。 |
| バージョン同期スクリプト (`sync-app-info.js`, `check_app_info_sync.py`) | **PASS / WARN** | Exit `0` で全 `10` 依存ターゲットを検証（CLI 出力文言の `"9 target files"` 表記のみ `WARN`）。 |
| README・ドキュメントのバージョン表記 | **PASS** | `README.{md,ja.md}`・`CHANGELOG.{md,ja.md}`・`SECURITY.{md,ja.md}`・各種ガイドが `0.0.1` に統一。 |
| リリース手順 | **PASS** | `.github/workflows/release.yml` および `docs/{en,ja}/updating-and-rollback.md` が整合。 |
| 配布物の内容 (`SectorTail-v0.0.1.zip`) | **PASS** | `/tmp` ドライランで `SectorTail-v0.0.1.zip`（`3,946,345` バイト、`820` ファイル、ルート `SectorTail-v0.0.1/`）生成と必須ファイル完備を確認。 |
| 不要ファイル・秘密情報の混入 | **PASS** | `.env`・DB・`sftp_host_key`・`data/tunnels/`・`servers/`・`backups/`・`.venv`・テスト・`docs/release/`・`docs/assets/screenshots/`・`AGENTS*.md`（サブディレクトリ含む全 6 件）・`DESIGN*.md`・`sw*.js*`・Mojang JSON の混入 **0 件**を確認。 |
| チェックサム | **PASS** | `SectorTail-v0.0.1.zip.sha256` (`66a81d3cbaf3ae748ba65053690c894d5d53fdc915ac583a55b968bccb422783`) および `SHA256SUMS.txt` が `sha256sum -c OK`。 |
| CycloneDX 1.6 SBOM | **PASS / WARN** | `node.sbom.cdx.json` (`690` コンポーネント)・`python.sbom.cdx.json` (`131` / `reqs`: `31`) とも有効な CycloneDX 1.6 JSON かつ `sha256sum -c OK`。（※`WARN`: ローカル `node_modules` 上の `cyclonedx-npm` で `ELSPROBLEMS` 警告あり、`--ignore-npm-errors` により生成完走） |
| 更新・ロールバック整合 | **PASS** | `update_archive.py`、`rollback.{sh,bat}`、`PROTECTED_REL_*`、`is_custom_lang_file` の整合を確認。 |

### 3.6 ドキュメント

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| `README.md` からの英語版導線 | **PASS** | 全 `docs/en/*`・ガバナンス文書・`FINAL_DOCUMENTATION_INDEX.md`・`FINAL_RELEASE_AUDIT.md` へ到達可能。 |
| `README.ja.md` からの日本語版導線 | **PASS** | 全 `docs/ja/*`・ガバナンス文書・`FINAL_DOCUMENTATION_INDEX.ja.md`・`FINAL_RELEASE_AUDIT.ja.md` へ到達可能。 |
| `AGENTS.md` / `AGENTS.ja.md` 導線 | **PASS** | `backend/`・`frontend/` サブガイド、必須 13 領域、`glossary`、監査報告書へ到達可能。 |
| 日英正式ドキュメント対応 | **PASS** | `check_docs_sync.py --strict --require-full-tree` にて **全 `39` ペア（`78` ファイル）不整合 0 件**。 |
| ソース一致・旧仕様残存なし・リンク切れ 0・非依存・可読性 | **PASS** | 全 **`77` 件の正式 `.md` ファイル** で **`BROKEN_LINKS=0`・`BROKEN_ANCHORS=0`**、6 件の `AGENTS*.md` で AI ベンダー/IDE 固有名 **0 件**を確認。 |

### 3.7 GitHub 公開準備

| 監査項目 | 判定 | 根拠・確認済み証拠 |
|---|---|---|
| ローカル準備物（`README*`, ロゴ・画像・リンク、`SECURITY`, `CODE_OF_CONDUCT`, `CONTRIBUTING`, `Issue Template`, `CHANGELOG`, `GitHub Actions` 定義） | **PASS** | すべて実在し整合確認済み（`.github/ISSUE_TEMPLATE/config.yml` と `bug_report.yml` も実リポジトリ URL を参照）。 |
| GitHub 上の描画（README・画像・リンク・初回リリースノート・未ログイン匿名閲覧） | **NOT VERIFIED** | 未承認 push/公開禁止方針により未実施。push 後、ログアウト状態（シークレットウィンドウ）での目視確認が必要。 |
| GitHub 設定（`Secret scanning`・`Push protection`・`Dependabot` 実稼働・`Private vulnerability reporting`・`main` ブランチ保護） | **NOT VERIFIED** | ローカル監査から GitHub Web 管理画面へ直接アクセスできないため `NOT VERIFIED`。リポジトリ **Settings** での有効化・確認が必須。 |

---

## 3. 再検証・QA 実測結果（`2026-12-06` 実施）

| 検証コマンド | 観測結果 |
|---|---|
| `ruff check backend scripts` | `All checks passed!`（Exit `0`） |
| `.venv/bin/python -m pytest -W default backend/tests` | **`717 passed, 3 skipped, 99 warnings`**（`79.69s`、`_lzma` 不在によるスキップ 3 件） |
| `(cd frontend && npx tsc --noEmit && npm run lint && npm run test:unit)` | `tsc` Exit `0`, `eslint src` Exit `0`, Vitest `10 ファイル / 26 テスト passed` (`2.31s`) |
| `(cd frontend && npm run build && npm run test:e2e)` | `next build` Exit `0`（`sw.js` 生成＋`27` 静的＋`10` 動的画面）, Playwright **`4 passed (18.2s)`** |
| `.venv/bin/pip-audit` & `npm audit --audit-level=high` | Python 2 ファイルとも脆弱性 `0` 件、Node High/Critical `0` 件（`minimatch` Low 1 件） |
| `(cd frontend && node scripts/validate-licenses.js)` | `713 パッケージ, 0 エラー, 0 警告` |
| 全 7 種静的検査スクリプト | すべて Exit `0`（文書同期 **`39` ペア `0` 不整合**・コメント `792` 件・SPDX `814` 件・i18n `6367/6367`） |
| リリース ZIP ドライラン・`docker compose config --quiet` | `SectorTail-v0.0.1.zip`（`820` 件、`3,946,345` B、`data/tunnels/` 含む機密/開発ファイル混入 `0`）・Compose 検証 Exit `0` |

---

## 4. 残課題および未確認事項

1. **`[公開ブロッカー / FAIL]` `dev` `.git` 履歴内 B-02 残存物（`110 MiB`）**: 過去コミット `6d188ecb`・`cbf55f01` の SFTP 秘密鍵（現運用鍵とは別個体）、`.venv/` `6,842` 件、および `e2a7ea6b` Mojang JSON。人間承認の clean `orphan` `main` コミット作成＋全オブジェクト再スキャンで解消が必要。
2. **`[WARN / 法務確認]` `R-LEG-02`・`R-LEG-03`**: `vanilla_downloader.py` の実行時取得・HTTP 配信、`vanilla_lang.py` 185 語彙、`server_properties_fields` 由来、SVG 内第三者商標表記、`BlueOak-1.0.0` / `caniuse-lite` (`CC-BY-4.0`) のメンテナ最終法務判断待ち。
3. **`[WARN]` 軽微な環境／コード観察事項**: ホスト Anaconda Python の `_lzma` 欠如（`3` 件スキップ）、Docker `.env` コピー時の仮 `SECRET_KEY` 優先順位、未強制 `IMPORT_MAX_SESSIONS` / `IMPORT_UPLOAD_RATE_LIMIT_BYTES`、`metrics_retention` の `AppSetting` 参照、`check_app_info_sync.py` 出力の `"9 target files"` 表記、ローカル `node_modules` での `cyclonedx-npm` `ELSPROBLEMS` 警告。
4. **`[未確認 / NOT VERIFIED]` 環境・外部連携・GitHub 本番確認**: Docker イメージビルド・コンテナ起動（ホストにソケット不在）、Windows 10/11 実機、Android Termux 実機、外部クラウド／NAS／Discord Bot／SMTP 実認証連携、および push 後の GitHub Web 設定・Actions・Release・匿名閲覧。

---

## 5. リリース前に必要なユーザー操作・GitHub 確認手順

AI エージェントは未承認の Git / GitHub 操作を一切実施していません。公開承認後に以下の手順で進めてください:

```bash
# 1. 完全な dev 開発履歴のローカルバックアップブランチを作成
git branch backup/dev-pre-release-v0.0.1 dev

# 2. dev 上の変更確認・コミット後、公開用クリーン orphan ブランチを作成
git checkout --orphan release-main
git rm -rf --cached . 2>/dev/null || true
# .gitignore に従い安全対象のみステージ (.env, data/*.db*, data/sftp_host_key, servers/, backups/, logs/, .venv/, node_modules/ 除外を確認)
git add -A
git status --short
git commit -m "chore: initial public release v0.0.1"

# 3. 公開用 main の 100% 全オブジェクト再スキャン（0 件であることを必ず確認）
git rev-list --objects --all | grep -E "sftp_host_key|\.env$|item_assets/lang/|\.venv/|node_modules/" || echo "CLEAN_HISTORY"
git branch -f main release-main
```

上記 `CLEAN_HISTORY`、Gate 1 法務確認、および対象 OS/Docker 実機確認が完了したら:
1. GitHub の **Settings -> Security & analysis** で **Secret scanning**・**Push protection**・**Dependabot alerts / security updates**・**Private vulnerability reporting** を有効化。
2. `main` ブランチ保護ルール（PR＋`ci.yml`/`design-lint.yml` 必須、force-push 禁止）を設定し、不要な開発リモートブランチ（`Develop`, `Pre-Release`, `feature/*`）を整理。
3. `git push origin main` および `git tag -a v0.0.1 -m "SectorTail v0.0.1" && git push origin v0.0.1` を実行し、`.github/workflows/release.yml` による Release・チェックサム・SBOM 公開を確認。
4. **未ログインのシークレットブラウザ** で GitHub リポジトリ画面を開き、`README.md`・`README.ja.md`・ロゴ・スクリーンショット 5 枚・Mermaid 図・全リンク・`SECURITY.md`・Release ダウンロードリンクを目視確認。

---

## 6. 作業ファイル整理および最終リポジトリ状態

一時キャッシュおよび空の旧サブディレクトリ（`backend/java_runtimes/`, `backend/servers/`, `frontend/tsconfig.tsbuildinfo`, `.pytest_cache/`, `.ruff_cache/`, `frontend/test-results/`, `/tmp/st_*`）を安全に削除し、ソースコード・正式テスト・正式文書 `38` ペア・`0600` 機密ファイルを 100% 保全しました。詳細は [最終クリーンアップ報告](FINAL_CLEANUP_REPORT.ja.md) をご覧ください。
