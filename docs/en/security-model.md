# Security Model & Hardening Checklist (`docs/en/security-model.md`)

> **Language / 言語**: **English** | [日本語](../ja/security-model.md)

SectorTail operates privileged local server runtimes, file archives, credentials, and network ports on self-hosted machines. This document summarizes its trust boundaries, enforced defense layers, and operator hardening steps.

---

## 1. Architecture Trust Boundaries

- **External Reverse Proxy -> Next.js (`3000`) / FastAPI (`11443`)**: Public traffic terminates TLS at Nginx/Caddy (`PROXY_TRUSTED_HOSTS`, `X-Forwarded-Proto`, `X-Forwarded-For`) and passes sanitized origins validated by `CORSMiddleware` and `is_allowed_origin`.
- **Browser -> Backend Auth Session**: Authenticated browser sessions use `HttpOnly` JWT cookies (`st_access_token`) plus `X-CSRF-Token` double-submit headers rather than storing session JWTs in `localStorage`.
- **Control Plane -> Minecraft & Subprocesses**: Managed game servers run inside confined instance folders (`SERVERS_DIR`) with JVM flag validation and isolated stdio logs (`logs/instances/<server_id>.log`).
- **Control Plane -> Remote Storage & Mod APIs**: Outbound HTTP/storage connectors enforce SSRF IP validation and TLS/OAuth state signatures.

---

## 2. Authentication, Session Lifecycle & Access Control

- **Password Hashing & Token Security**: Passwords hash with **Argon2id** (`argon2-cffi`); JWTs sign/verify using **`joserfc`** (`HS256`/`HS384`/`HS512`). Production mode refuses default, short, or low-entropy `SECRET_KEY` values (`validate_runtime_security`).
- **First-Boot Random Admin Password**: Fresh databases seed `admin` with a random password written with `0600` permissions to `data/initial_admin_password.txt`, and enforce password replacement via `/security` (`must_change_password=true`) before permitting general API or SFTP usage.
- **MFA & Recovery Codes**: Users may enroll TOTP authenticators (`/api/security/mfa/setup`) with step reuse prevention (`mfa_last_used_step`), single-use `mfa_pending` JWT tracking (`_CONSUMED_MFA_PENDING`), and one-time recovery codes; per-user MFA policies (`User.mfa_policy`: `required` / `optional` / `disabled`) can be configured by admins via `PUT /api/users/{user_id}/mfa/policy`.
- **DB-Backed Login Lockout (`LoginLockout`)**: Failed login/MFA attempts across HTTP `/api/auth/login`, SFTP passwords, and SFTP MFA trigger persistent DB lockout tracking (`(username, ip_address)`) resilient across restarts, while HTTP `/api/auth/mfa/verify` enforces `10/minute` rate limiting with audit and notification logging.
- **Session Tracking & Step-Up Re-Auth**: Active logins record sessions in `UserSession` allowing individual/bulk revocation (`/api/security/sessions`), while high-risk actions require short-lived `X-Reauth-Token` verification.
- **Scoped RBAC & Delegation**: Fine-grained `Permission` grants, `Role`, `Usergroup`, `RoleServerScope`, temporary `UserPermissionGrant` / `GroupPermissionGrant` expirations, and bounded `DelegationRule` permissions restrict users to authorized servers and actions, backed by synchronous `audit_logs` + `logs/audit/operations_YYYY-MM-DD.log`.

---

## 3. Filesystem, Archive, SSRF, JVM & SFTP Defenses

| Threat Surface | Enforced Defense Mechanism |
|---|---|
| **Path Traversal & Symlinks** | User file/backup/import/log paths validate containment through `resolve_within` (`Path.resolve()` + `relative_to()`), while `ensure_no_symlink_ancestors` and archive extractors reject symlinks cleanly. Local backup targets require `BACKUP_DIR` or `BACKUP_ALLOWED_LOCAL_ROOTS`. |
| **Archive Attacks (ZipSlip / Bombs)** | Both importer and file extractors inspect entries prior to extraction, rejecting `..`, drive prefixes, symlinks, hardlinks, excess entry counts (`200000`), compression-ratio bombs (`100x`), and byte caps (`IMPORT_MAX_EXTRACT_BYTES` / `2 GiB` updater cap). |
| **SSRF on Remote Backup / Modpacks / OAuth** | Remote storage/webhook checks resolve hostnames and block RFC1918 private IPs by default (`BACKUP_ALLOW_PRIVATE_NETWORK=false`), while loopback (`127.0.0.0/8`, `::1`), link-local metadata (`169.254.0.0/16`), and CGNAT (`100.64.0.0/10`) are always blocked. Mod/Modpack downloads (`mod_download_guard.py`) unconditionally enforce HTTPS, trusted CDN allowlists, and fail-closed DNS/IP checks. OAuth redirect state binds with HKDF-derived HMAC (`_sign_oauth_state`). |
| **Command & JVM Injection** | Custom startup options pass JVM flag blocklist validation (`FORBIDDEN_JVM_ARG_PREFIXES`, `@argfile` rejection) and admin-only protected launch-file checks; `data/config/executable_allowlist.default.json` governs import-time Unix `0755` executable permission grants; no user fields invoke unescaped shells. |
| **Embedded SFTP (`SFTP_ENABLED=false`)** | Disabled and localhost-bound (`127.0.0.1`) by default with an auto-generated `0600` `ssh-ed25519` host key (`data/sftp_host_key`); enforces `must_change_password`, DB lockout, user MFA/TOTP verification, and per-server RBAC file scopes (`build_sftp_server_scopes`). |
| **Web Content Security & Log Privacy** | Security headers (Next.js `nosniff`, `X-Frame-Options: DENY`, CSP, `Cache-Control: no-store, must-revalidate`; FastAPI conditional `HSTS` & `Permissions-Policy`), one-time 60s download / 30s WebSocket tickets, and regex log masking (`***MASKED***`). |

---

## 4. Operator Production Hardening Checklist

1. Generate a strong unique `SECRET_KEY` (>= 32 chars) and keep `APP_DEBUG=false`.
2. Rotate the bootstrap `admin` password immediately on `/security` and enable TOTP MFA.
3. Place SectorTail behind an HTTPS reverse proxy (Nginx/Caddy with WebSocket support), set `PROXY_TRUSTED_HOSTS` precisely, keep `COOKIE_SECURE_MODE=auto` (or `true`), and restrict `CORS_ORIGINS` to exact public URLs without `*`.
4. Leave `SFTP_ENABLED=false` and `BACKUP_ALLOW_PRIVATE_NETWORK=false` unless explicitly needed; keep `BACKUP_ALLOWED_LOCAL_ROOTS` minimal.
5. Regularly run offline DB `.backup` verification and inspect [SECURITY.md](../../SECURITY.md) for reporting channels.
