# SectorTail バックエンド開発ガイド (`backend/AGENTS.ja.md`)

> **Language / 言語**: [English](AGENTS.md) | **日本語**

**適用範囲**: `backend/` 配下の全モジュール。  
**適用優先順位**: ルート直下の [AGENTS.ja.md](../AGENTS.ja.md)（[English](../AGENTS.md)）と矛盾が生じる場合は、常にルート側が最優先されます。

---

## 1. フレームワーク・認証・永続化ルール

- **技術スタック**: Python 3.11+、FastAPI、Pydantic v2、非同期 SQLAlchemy 2.x（`aiosqlite` + WAL モード + `PRAGMA foreign_keys=ON`）。
- **認証・暗号実装**:
  - JWT は `joserfc`、パスワードハッシュは `argon2-cffi` のみを使用します（`backend/core/security.py`）。`python-jose` や `passlib` の利用・追加は禁止です。
  - `HttpOnly` 認証 Cookie ＋ Double-Submit CSRF（`X-CSRF-Token`、[`backend/core/csrf.py`](../backend/core/csrf.py)）、初回管理者パスワード強制変更（`must_change_password`）、TOTP MFA＋ワンタイムリカバリーコード、Passkeys/WebAuthn（`webauthn_service.py`）、バックアップ用 OAuth と分離したユーザーログイン SSO（`sso_service.py`：PKCE・`alg` 許可リスト・JIT 既定 OFF）、高危険操作の再認証（`X-Reauth-Token`）を厳守します。
- **データベース・セッション管理**: `backend/models.py` の 46 モデルとの整合を保ち、冪等な起動時マイグレーションは `backend/database.py`（`_run_migrations`）へ実装します。バックグラウンドサービスでは `database.AsyncSessionLocal` を動的解決してテスト用セッション差し替えと常に同期させ、補助的な進捗通知更新は例外捕捉で保護して本処理（サーバー復元等）を中断させないでください。また同期 SQLite 利用時は問い合わせ前に必ず `init_db` を呼び出し、`contextlib.closing(sqlite3.connect(...))` で接続を確実に閉じて `ResourceWarning` と Windows ファイルロックを防止します。リクエストコンテキスト内で `get_app_setting*` を呼ぶ場合は極力アクティブな `db` セッションを引き渡し、`expire_on_commit=False` の共有セッション上では Core の `Table.update()` / `Table.delete()` を使わず必ず ORM `update(Model)` / `delete(Model)` を用いて、無関係な `current_user` 等を期限切れにせず `identity_map` を整合同期してください。

---

## 2. ロギング・監査・プロセス分離

- **ロガー名前空間**: 必ず [backend/core/logging.py](../backend/core/logging.py) の `get_logger(...)`（`app.*`, `tasks.automation`, `tasks.metrics`, `tasks.backup`）を使用します。本番コード内の生 `print()` は禁止です。
- **監査ログ**: 破壊的操作や権限・設定変更は必ず `audit_service.record(...)` 経由で同期記録します（`audit.operations` ロガー -> `logs/audit/operations_YYYY-MM-DD.log` および `audit_logs` DB テーブル）。
- **Minecraft プロセス分離**: Minecraft サーバープロセスの標準出力・標準エラー出力はシステムロガーに混ぜず、`logs/instances/<server_id>.log` および WebSocket へ分離出力します。
- **機密情報の非出力**: パスワード、JWT、OAuth シークレット、リカバリーコード、`Authorization` / `Cookie` ヘッダー等をログ引数に含めないでください。`exc_info=True` を使わずに捕捉済み例外を `logger.*` へ渡す際は、生の `exc` ではなく `str(exc)` を渡し、`LogRecord.args` が `exc.__traceback__` 経由で呼び出しフレームの ORM インスタンスを保持し続けないようにしてください。

---

## 3. ファイル・ネットワーク・プロセス安全境界

- **パス隔離**: ユーザー指定パス、バックアップ先、インポートパスは厳格な境界検証（`resolve_within`）を通し、アーカイブ内 Symlink / ハードリンクや過剰展開を拒否し、ローカルバックアップ先は `BACKUP_DIR` および `BACKUP_ALLOWED_LOCAL_ROOTS` に制限します。
- **SSRF・ネットワーク・プロセス安全境界**: 外部ストレージ／Webhook 先ではループバック（`127.0.0.0/8`, `::1`）・メタデータ（`169.254.0.0/16`）・CGNAT（`100.64.0.0/10`）を常時遮断し RFC1918 のみ `BACKUP_ALLOW_PRIVATE_NETWORK` で制御します。Mod・Plugin・Datapack 取得（`mod_download_guard.py`, `datapack_service.py`）は HTTPS・信頼済み CDN 許可リスト・フェイルクローズ DNS/IP 検査・ZipSlip/Symlink 遮断を強制します。さらに `upnp_service.py` の RFC 1918 LAN 限定＋XML 実体展開遮断、`tunnel_binary_service.py`／`tunnel_manager.py` の `X-Reauth-Token`＋SHA-256 検証＋`data/tunnels/` 配下 `0600` 隔離、`event_bus.py` のチャネル別 RBAC/スコープ強制と失効切断（`4001`）、`FORBIDDEN_JVM_ARG_PREFIXES`／`@argfile` 検査、管理者限定の保護起動ファイル制御、`data/config/executable_allowlist.default.json` 権限管理を維持します。
- **クロスプラットフォーム入出力・ソケット・Python 3.11 互換規約**: `shutil.rmtree(..., onexc=...)` など Python 3.12+ 専用引数は `sys.version_info >= (3, 12)` で分岐し Python 3.11 用 `onerror=` を維持します。すべてのテキスト `open()`・`Path.read_text()`・`Path.write_text()` への `encoding="utf-8"` 明示と CLI `sys.stdout`/`sys.stderr` UTF-8 再設定を徹底し、アーカイブ展開時（`archives.py`＋`safety.py`）に Windows 予約デバイス名（`CON`, `NUL` 等）・禁止文字（`:`）をサニタイズします。さらに Windows（`os.name == "nt"`）では `[WinError 32]` 削除ロック防止のため `ZipFile` ハンドルを開いたまま保持せず都度クローズし、`is_port_in_use` では `SO_EXCLUSIVEADDRUSE`＋ループバック検査、`rcon_execute_sync` では TCP 接続確立失敗（`ERR_CONNECTION_FAILED`）と接続後通信遅延（`ERR_TIMEOUT`）の分離、更新前後の依存マニフェスト比較では CRLF 正規化ハッシュ（`compute_manifest_text_sha256`）を使用し、`./servers/` や公式 JAR キャッシュ不在状態でもモデル推論が正しく動作することを保証します。`backend/tests/` 内の POSIX 権限ビット検査（`0o600` / `0o755`）は `if os.name != "nt":` で分岐してください。
- **リリース除外とデータ保護**: [update_archive.py](../backend/services/update_archive.py) の `RELEASE_EXCLUDED_REL_PREFIXES`（`backend/tests/`, `frontend/src/__tests__/`, `frontend/e2e/`, `docs/release/`, `docs/assets/screenshots/`）および `RELEASE_EXCLUDED_REL_PATHS`（`AGENTS.{md,ja.md}`, `DESIGN.{md,ja.md}`, `frontend/public/sw.js*`）に従いテスト等を除外し、`PROTECTED_REL_*`（`data/tunnels/`, `data/java/`, `servers/`, `backups/` 等）と `BUILTIN_LANG_FILES` で稼働データおよびカスタム言語パックを保護します。

---

## 4. 検証コマンド

リポジトリルートから実行してください:

```bash
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_config.py
```
