# SectorTail Backend Engineering Guide (`backend/AGENTS.md`)

> **Language / 言語**: **English** | [日本語](AGENTS.ja.md)

**Scope**: Files under `backend/`.  
**Precedence**: Repository root [AGENTS.md](../AGENTS.md) ([日本語](../AGENTS.ja.md)) always takes precedence if any rule here conflicts.

---

## 1. Framework, Auth & Persistence Rules

- **Stack**: Python 3.11+, FastAPI, Pydantic v2, async SQLAlchemy 2.x (`aiosqlite` + WAL mode + `PRAGMA foreign_keys=ON`).
- **Authentication & Cryptography**:
  - Use `joserfc` for JWT signing/verification and `argon2-cffi` for password hashing (`backend/core/security.py`). Never import or add `python-jose` or `passlib`.
  - Enforce `HttpOnly` access cookies + double-submit `X-CSRF-Token` validation (`backend/core/csrf.py`), forced first-boot password rotation (`must_change_password`), TOTP MFA + single-use recovery codes, Passkeys/WebAuthn (`webauthn_service.py`), isolated user OIDC SSO (`sso_service.py` with PKCE + `alg` allowlist + JIT default OFF), and `X-Reauth-Token` for high-privilege endpoints.
- **Database & Session Lifecycle**: Schema creation and idempotent column/index upgrades belong in `backend/database.py` (`_run_migrations`), matching all 45 models in `backend/models.py`. In background services, resolve `database.AsyncSessionLocal` dynamically (avoid stale import-only bindings that bypass test isolation), wrap auxiliary notification progress updates with exception guards so non-fatal failures never abort primary jobs, lazily run schema `init_db` before SQLite queries, and close synchronous `sqlite3.connect(...)` handles deterministically via `contextlib.closing(...)` to prevent `ResourceWarning` and Windows file locks. Pass the active request `db` session to `get_app_setting*` helpers whenever available, and never use Core `Table.update()` / `Table.delete()` on shared `expire_on_commit=False` sessions—always use ORM `update(Model)` / `delete(Model)` so SQLAlchemy synchronizes matching `identity_map` instances cleanly without expiring unrelated session objects such as `current_user`.

---

## 2. Logging, Audit & Process Isolation

- **Structured Loggers**: Always obtain loggers via `get_logger(...)` in [backend/core/logging.py](../backend/core/logging.py) (`app.*`, `tasks.automation`, `tasks.metrics`, `tasks.backup`). Raw `print()` calls in application code are forbidden.
- **Audit Trail**: Record administrative, security, and destructive operations via `audit_service.record(...)` (`audit.operations` logger -> `logs/audit/operations_YYYY-MM-DD.log` + `audit_logs` DB table).
- **Minecraft Output Separation**: Never route Minecraft server child process stdout/stderr into system loggers; stream only to `logs/instances/<server_id>.log` and WebSocket subscribers.
- **Secret Hygiene**: Never log raw passwords, JWTs, OAuth client secrets, recovery codes, or `Authorization` / `Cookie` headers. When logging caught exceptions without `exc_info=True`, format them with `str(exc)` rather than passing raw `exc` instances into `logger.*` arguments so `LogRecord.args` cannot retain `exc.__traceback__` frames and ORM object graphs.

---

## 3. Filesystem, Network & Subprocess Boundaries

- **Path Confinement**: Resolve every user-supplied file, backup, or import path using strict containment helpers (`resolve_within`), reject symlinks/hardlinks inside archives, enforce decompression byte/entry limits, and restrict local backup paths to `BACKUP_DIR` + `BACKUP_ALLOWED_LOCAL_ROOTS`.
- **SSRF, Networking & Process Safety**: Remote storage/webhook adapters always block loopback (`127.0.0.0/8`, `::1`), link-local metadata (`169.254.0.0/16`), and CGNAT (`100.64.0.0/10`) while gating RFC1918 LAN targets behind `BACKUP_ALLOW_PRIVATE_NETWORK`; Mod/Plugin/Datapack downloads (`mod_download_guard.py`, `datapack_service.py`) unconditionally enforce HTTPS, trusted CDN allowlists, fail-closed DNS/IP checks, and ZipSlip/symlink guards. Enforce `upnp_service.py` RFC 1918 LAN router boundaries + XML entity rejection, `tunnel_binary_service.py`/`tunnel_manager.py` `X-Reauth-Token` + SHA-256 verification + `0600` runtime isolation under `data/tunnels/`, `event_bus.py` per-channel RBAC/scope filtering + revocation close (`4001`), `FORBIDDEN_JVM_ARG_PREFIXES` / `@argfile` guards, admin-only protected launch files, and `data/config/executable_allowlist.default.json` permissions.
- **Cross-Platform I/O, Sockets & Python 3.11 Parity**: Guard Python 3.12+ stdlib parameters (e.g., `shutil.rmtree(..., onexc=...)`) behind `sys.version_info >= (3, 12)` with Python 3.11 `onerror=` fallbacks; always pass `encoding="utf-8"` explicitly to every text `open()`, `Path.read_text()`, and `Path.write_text()` call and reconfigure CLI `sys.stdout`/`sys.stderr` to UTF-8; sanitize Windows reserved device names (`CON`, `NUL`, etc.) and `:` during archive extraction (`archives.py` + `safety.py`); avoid persistent open `ZipFile` cache handles on Windows (`os.name == "nt"`) to prevent `[WinError 32]` delete locks; use `SO_EXCLUSIVEADDRUSE` + loopback probing in `is_port_in_use` and map TCP handshake failures to `ERR_CONNECTION_FAILED` separately from post-connect I/O `ERR_TIMEOUT` in `rcon_execute_sync`; compare dependency manifests using `compute_manifest_text_sha256` (CRLF-normalized); ensure asset/model resolvers behave accurately without pre-cached `./servers/` or vanilla JARs; and guard POSIX permission assertions (`0o600` / `0o755`) in `backend/tests/` with `if os.name != "nt":`.
- **Release Exclusions & Protection**: Keep `backend/tests/` excluded via `RELEASE_EXCLUDED_REL_PREFIXES` alongside `frontend/src/__tests__/`, `frontend/e2e/`, `docs/release/`, `docs/assets/screenshots/` and `RELEASE_EXCLUDED_REL_PATHS` (`AGENTS.{md,ja.md}`, `DESIGN.{md,ja.md}`, `frontend/public/sw.js*`) in [update_archive.py](../backend/services/update_archive.py), and protect runtime data (`data/tunnels/`, `data/java/`, `servers/`, `backups/`, etc.) and custom language packs via `PROTECTED_REL_*` and `BUILTIN_LANG_FILES`.

---

## 4. Verification Commands

Run from repository root:

```bash
ruff check backend scripts
.venv/bin/python -m pytest -W default backend/tests
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements.txt --progress-spinner=off
.venv/bin/pip-audit --cache-dir /tmp/pip-audit-cache --ignore-vuln CVE-2026-137940 -r backend/requirements-termux.txt --progress-spinner=off
python3 scripts/check_comments.py --strict
python3 scripts/check_spdx.py
python3 scripts/check_config.py
```
