# SectorTail バックエンド開発ガイド (`backend/AGENTS.ja.md`)

> **Language / 言語**: [English](AGENTS.md) | **日本語**

**適用範囲**: `backend/` 配下の全モジュール。  
**適用優先順位**: ルート直下の [AGENTS.ja.md](../AGENTS.ja.md)（[English](../AGENTS.md)）と矛盾が生じる場合は、常にルート側が最優先されます。

---

## 1. フレームワーク・認証・永続化ルール

- **技術スタック**: Python 3.11+、FastAPI、Pydantic v2、非同期 SQLAlchemy 2.x（`aiosqlite` + WAL モード + `PRAGMA foreign_keys=ON`）。
- **認証・暗号実装**:
  - JWT は `joserfc`、パスワードハッシュは `argon2-cffi` のみを使用します（`backend/core/security.py`）。`python-jose` や `passlib` の利用・追加は禁止です。
  - `HttpOnly` 認証 Cookie ＋ Double-Submit CSRF（`X-CSRF-Token`、[`backend/core/csrf.py`](../backend/core/csrf.py)）、初回管理者パスワード強制変更（`must_change_password`）、TOTP MFA＋ワンタイムリカバリーコード、高危険操作の再認証（`X-Reauth-Token`）を厳守します。
- **データベース・セッション管理**: `backend/models.py` の 38 モデルとの整合を保ち、冪等な起動時マイグレーションは `backend/database.py`（`_run_migrations`）へ実装します。バックグラウンドサービスでは `database.AsyncSessionLocal` を動的解決してテスト用セッション差し替えと常に同期させ、補助的な進捗通知更新は例外捕捉で保護して本処理（サーバー復元等）を中断させないでください。また同期 SQLite 利用時は問い合わせ前に必ず `init_db` を呼び出し、`contextlib.closing(sqlite3.connect(...))` で接続を確実に閉じて `ResourceWarning` と Windows ファイルロックを防止します。

---

## 2. ロギング・監査・プロセス分離

- **ロガー名前空間**: 必ず [backend/core/logging.py](../backend/core/logging.py) の `get_logger(...)`（`app.*`, `tasks.scheduler`, `tasks.metrics`, `tasks.backup`）を使用します。本番コード内の生 `print()` は禁止です。
- **監査ログ**: 破壊的操作や権限・設定変更は必ず `audit_service.record(...)` 経由で同期記録します（`audit.operations` ロガー -> `logs/audit/operations_YYYY-MM-DD.log` および `audit_logs` DB テーブル）。
- **Minecraft プロセス分離**: Minecraft サーバープロセスの標準出力・標準エラー出力はシステムロガーに混ぜず、`logs/instances/<server_id>.log` および WebSocket へ分離出力します。
- **機密情報の非出力**: パスワード、JWT、OAuth シークレット、リカバリーコード、`Authorization` / `Cookie` ヘッダー等をログ引数に含めないでください。

---

## 3. ファイル・ネットワーク・プロセス安全境界

- **パス隔離**: ユーザー指定パス、バックアップ先、インポートパスは厳格な境界検証（`resolve_within`）を通し、アーカイブ内 Symlink / ハードリンクや過剰展開を拒否し、ローカルバックアップ先は `BACKUP_DIR` および `BACKUP_ALLOWED_LOCAL_ROOTS` に制限します。
- **SSRF・コマンド安全性**: 外部ストレージ／Webhook 先ではループバック（`127.0.0.0/8`, `::1`）・メタデータ（`169.254.0.0/16`）・CGNAT（`100.64.0.0/10`）を常時遮断し RFC1918 のみ `BACKUP_ALLOW_PRIVATE_NETWORK` で制御します。Mod/Modpack 取得（`mod_download_guard.py`）は設定を問わず HTTPS・信頼済み CDN 許可リスト・フェイルクローズ DNS/IP 検査を強制します。また `FORBIDDEN_JVM_ARG_PREFIXES`／`@argfile` 検査、管理者限定の保護起動ファイル制御、`data/config/executable_allowlist.default.json` 権限管理を維持します。
- **クロスプラットフォーム入出力と Windows テスト規約**: すべてのテキスト `open()`・`Path.read_text()`・`Path.write_text()` には明示的に `encoding="utf-8"` を指定し、CLI スクリプトの stdout/stderr は UTF-8 再設定を行います。またアーカイブ展開時（`archives.py`＋`safety.py`）に Windows 予約デバイス名（`CON`, `NUL` 等）や禁止文字（`:`）をサニタイズし、`backend/tests/` 内の POSIX 権限ビット検査（`0o600` / `0o755`）は `if os.name != "nt":` で分岐しつつ Windows では `os.chmod` 呼び出し等による等価検証を実施してください。
- **リリース除外とデータ保護**: [update_archive.py](../backend/services/update_archive.py) の `RELEASE_EXCLUDED_REL_PREFIXES`（`backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/`, `docs/release/`, `docs/assets/screenshots/`）および `RELEASE_EXCLUDED_REL_PATHS`（`AGENTS.{md,ja.md}`, `DESIGN.{md,ja.md}`, `frontend/public/sw.js*`）に従いテスト等を除外し、`PROTECTED_REL_*` と `BUILTIN_LANG_FILES` で稼働データおよびカスタム言語パックを保護します。

---

## 4. 検証コマンド

リポジトリルートから実行してください:

```bash
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache -r backend/requirements-termux.txt --progress-spinner=off
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_config.py
```
